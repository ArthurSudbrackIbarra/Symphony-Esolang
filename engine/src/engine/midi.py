import os
import tempfile
import mido
import math
import functools
import pygame.midi
from typing import Union, Callable, List, Tuple
from engine.constants import NOTE_NAMES, MIDI_PERCUSSION_CHANNEL

# ! Requires pygame.midi.init() to be called beforehand.


class Symphony_Midi_Manager:
    def __init__(self):
        self.bpm = 120

        # Live listener state.
        self.active_notes = {}
        self.last_event_time = 0

    # --- Common Utility Methods ---

    def _format_note_string(
        self,
        note_num: int,
        velocity: int,
        duration_ms: int,
        instrument_id: int,
        ignore_instructions: bool,
        mute: bool,
        is_percussion: bool,
    ) -> str:
        """Formats a note into Symphony text format."""

        prefix = ""
        if ignore_instructions:
            prefix += "_"
        if mute:
            prefix += "!"

        # Ensure minimum duration of 1ms to avoid 0.
        safe_duration = max(round(duration_ms), 1)

        # --- PERCUSSION SYNTAX HANDLER ---

        if is_percussion:
            # We use the raw MIDI note number (e.g., 36 for Kick).
            # Syntax: p{note} v{vel} d{dur}.
            # Duration is often less relevant for percussion, but we include it.
            return f"{prefix}p{note_num} v{velocity} d{safe_duration}"

        # --- STANDARD INSTRUMENT SYNTAX ---

        # Safety check for pitch names.
        pitch_idx = note_num % 12
        if pitch_idx >= len(NOTE_NAMES):
            return ""

        pitch = NOTE_NAMES[pitch_idx]
        octave = (note_num // 12) - 1

        # Syntax: {pitch}{octave} v{vel} d{dur} i{id}.
        return f"{prefix}{pitch}{octave} v{velocity} d{safe_duration} i{instrument_id}"

    def _calculate_smart_resolution(self, mid: mido.MidiFile) -> int:
        """
        Scans the MIDI file to find the optimal resolution (PPQ) that preserves
        all note timings without rounding errors.
        """
        # 1. Gather all time deltas (gaps between events).
        all_deltas = set()

        # We must look at tracks individually because mido.merge_tracks converts.
        # delta-time to absolute-time, which hides the small gaps we need to measure.
        for track in mid.tracks:
            for msg in track:
                if msg.time > 0:
                    all_deltas.add(msg.time)

        if not all_deltas:
            # No gaps found, default to standard resolution.
            # 24 is a standard high-res PPQ (Pulse Per Quarter note) for text conversion.
            # It allows for triplets (24/3=8) and 16th notes (24/4=6) perfectly.
            return 24

        # 2. Find the Greatest Common Divisor (GCD) of all gaps.
        # This tells us the size of the "smallest building block" of time in the song.
        # e.g., if gaps are 60, 120, and 240, the GCD is 60.
        gcd_delta = functools.reduce(math.gcd, all_deltas)

        # 3. Calculate Resolution
        # If the file is 480 ticks per beat, and our smallest block is 60 ticks:
        # We need 480 / 60 = 8 lines per beat to represent it perfectly.
        # If the smallest block is 1 tick (unquantized human playing), we use full resolution.

        smart_res = int(mid.ticks_per_beat / gcd_delta)

        # 4. Sanity Check / Clamping
        MAX_RES = 960
        if smart_res > MAX_RES:
            return MAX_RES

        return smart_res

    # --- Method 1: Improved MIDI File Conversion ---

    def convert_file(self, midi_path: str, output_path: str):
        """
        Converts MIDI to Symphony using a Linear Delta approach.
        This ensures perfect synchronization across tracks and tempo changes.
        """
        mid = mido.MidiFile(midi_path)
        ticks_per_beat = mid.ticks_per_beat

        # 1. Merge all tracks into one sorted stream of messages.
        merged_events = mido.merge_tracks(mid.tracks)

        # List of {tick, note, vel, dur, inst, channel}.
        final_note_events = []

        # List of (tick, tempo).
        tempo_changes = []

        active_starts = {}
        abs_ticks = 0

        # Calculate optimal resolution for this file.
        file_resolution = self._calculate_smart_resolution(mid)

        # Default MIDI tempo (120bpm).
        current_tempo = 500000

        # Dictionary to track the instrument for each channel (0-15).
        channel_instruments = {i: 0 for i in range(16)}

        # Track volume per channel (Default to max standard 100 or 127).
        channel_volume = {i: 127 for i in range(16)}

        # Track sustain pedal state per channel (False = Up, True = Down).
        sustain_active = {i: False for i in range(16)}

        # We need to buffer "stopped" notes that are being held by the pedal.
        # format: { channel: [ {note_data...}, ... ] }.
        sustained_notes_buffer = {i: [] for i in range(16)}

        for msg in merged_events:
            abs_ticks += msg.time

            # Handle control changes messages.
            if msg.type == "control_change":

                # CC 7: Volume.
                if msg.control == 7:
                    channel_volume[msg.channel] = msg.value

                # CC 64: Sustain Pedal.
                elif msg.control == 64:
                    is_pedal_down = msg.value >= 64

                    # State Change: Pedal Released (Down -> Up).
                    if sustain_active[msg.channel] and not is_pedal_down:
                        # Finish all notes that were waiting for pedal release.
                        for buffered_note in sustained_notes_buffer[msg.channel]:
                            # Calculate duration from Start -> NOW (Pedal Release)
                            # We might want to cap this so 30-second pedals don't break logic.
                            final_dur = mido.tick2second(
                                abs_ticks - buffered_note["tick"],
                                ticks_per_beat,
                                buffered_note["tempo"],
                            )
                            final_note_events.append(
                                {
                                    **buffered_note,
                                    "dur": final_dur * 1000,
                                    # Apply Volume Scaling here or during note_on?
                                    # Better to apply volume scaling at the note start time,
                                    # but usually volume doesn't change drastically mid-note for piano.
                                }
                            )

                        # Clear buffer.
                        sustained_notes_buffer[msg.channel] = []

                    sustain_active[msg.channel] = is_pedal_down

            # Capture program changes (instrument updates).
            if msg.type == "program_change":
                channel_instruments[msg.channel] = msg.program

            if msg.type == "set_tempo":
                tempo_changes.append((abs_ticks, msg.tempo))
                current_tempo = msg.tempo

            elif msg.type == "note_on" and msg.velocity > 0:
                # Store the instrument ID.
                inst_id = channel_instruments[msg.channel]

                # We store the channel so we can check if it's percussion later.
                active_starts[(msg.note, msg.channel)] = (
                    abs_ticks,
                    msg.velocity,
                    current_tempo,
                    inst_id,
                )

            elif msg.type == "note_off" or (
                msg.type == "note_on" and msg.velocity == 0
            ):
                key = (msg.note, msg.channel)
                if key in active_starts:
                    s_tick, vel, s_tempo, inst_id = active_starts.pop(key)

                    # Scale the note velocity by the channel volume.
                    vol_factor = channel_volume[msg.channel] / 127.0
                    scaled_velocity = int(vel * vol_factor)

                    # Sustain pedal logic.
                    if sustain_active[msg.channel]:
                        # Don't finish the note yet! Save it for when pedal lifts.
                        sustained_notes_buffer[msg.channel].append(
                            {
                                "tick": s_tick,
                                "note": msg.note,
                                "vel": scaled_velocity,
                                "tempo": s_tempo,
                                "inst": inst_id,
                                "channel": msg.channel,
                            }
                        )
                    else:
                        # Normal behavior (Pedal is up).
                        dur_sec = mido.tick2second(
                            abs_ticks - s_tick, ticks_per_beat, s_tempo
                        )
                        final_note_events.append(
                            {
                                "tick": s_tick,
                                "note": msg.note,
                                "vel": scaled_velocity,
                                "dur": dur_sec * 1000,
                                "inst": inst_id,
                                "channel": msg.channel,
                            }
                        )

        # Flush any notes still held by the pedal at the very end of the song.
        for channel in range(16):
            for buffered_note in sustained_notes_buffer[channel]:
                # Calculate duration until the very end of the file.
                final_dur = mido.tick2second(
                    abs_ticks - buffered_note["tick"],
                    ticks_per_beat,
                    buffered_note["tempo"],
                )
                final_note_events.append({**buffered_note, "dur": final_dur * 1000})

        # Sort notes by start tick.
        final_note_events.sort(key=lambda x: x["tick"])

        # --- Final Construction Pass ---

        symphony_lines = [
            "// Auto-generated Symphony file.",
            f"[start]",
            f"[set-resolution {file_resolution}]",
        ]

        all_events = []

        for t in tempo_changes:
            all_events.append({"tick": t[0], "type": "tempo", "val": t[1]})

        for n in final_note_events:
            all_events.append({"tick": n["tick"], "type": "note", "data": n})

        # Sort all events by tick.
        all_events.sort(key=lambda x: x["tick"])

        current_tick = 0
        line_buffer = []

        # Initialize default tempo.
        symphony_lines.append(f"[set-bpm {120 * file_resolution}]")

        for event in all_events:
            event_tick = event["tick"]
            diff = event_tick - current_tick

            # If we moved forward in time.
            if diff > 0:
                if line_buffer:
                    symphony_lines.append("; ".join(line_buffer))
                    line_buffer = []

                # Because we calculated resolution based on the GCD,
                # this division is now mathematically guaranteed to be an integer (or very close).
                wait_lines = round((diff / ticks_per_beat) * file_resolution)
                if wait_lines > 0:
                    symphony_lines.append(f"[wait-beat {wait_lines}]")

                current_tick = event_tick

            # Process Event.
            if event["type"] == "tempo":
                if line_buffer:
                    symphony_lines.append("; ".join(line_buffer))
                    line_buffer = []

                new_bpm = mido.tempo2bpm(event["val"])
                sy_bpm = math.floor(new_bpm * file_resolution)
                symphony_lines.append(f"[set-bpm {sy_bpm}]")

            elif event["type"] == "note":
                n = event["data"]

                # Check if this is the percussion channel.
                is_percussion = n["channel"] == MIDI_PERCUSSION_CHANNEL

                note_str = self._format_note_string(
                    n["note"], n["vel"], n["dur"], n["inst"], True, False, is_percussion
                )

                line_buffer.append(note_str)

        if line_buffer:
            symphony_lines.append("; ".join(line_buffer))

        symphony_lines.append("[end]\n")

        with open(output_path, "w") as f:
            f.write("\n".join(symphony_lines))

        print(f"  Conversion complete! Saved to: {output_path}")

    # --- Method 2: Live MIDI Input ---
    def list_midi_inputs(self) -> List[Tuple[int, str]]:
        device_count = pygame.midi.get_count()
        inputs = []
        for i in range(device_count):
            info = pygame.midi.get_device_info(i)
            interf, name, is_input, is_output, opened = info
            if is_input:
                inputs.append((i, name.decode()))
        return inputs

    def listen(
        self,
        device_id: Union[int, None],
        on_instruction: Callable[[str], None],
        on_interrupt: Callable[[], None] = lambda: None,
        save_path: Union[str, None] = None,
    ):
        # --- MIDI Recording Initialization ---
        mid = mido.MidiFile()
        track = mido.MidiTrack()
        mid.tracks.append(track)
        tpb = mid.ticks_per_beat
        tempo = mido.bpm2tempo(self.bpm)
        track.append(mido.MetaMessage("set_tempo", tempo=tempo))
        last_midi_event_timestamp = pygame.midi.time()

        # State tracking for the live pedal logic.
        sustain_active = {i: False for i in range(16)}
        sustained_notes_buffer = {i: [] for i in range(16)}

        def ms_to_ticks(ms):
            return round(mido.second2tick(ms / 1000, tpb, tempo))

        device_id = (
            device_id if device_id is not None else pygame.midi.get_default_input_id()
        )
        if device_id == -1:
            raise IOError("No MIDI input devices found.")
        input_device = pygame.midi.Input(device_id)

        try:
            while True:
                if input_device.poll():
                    midi_events = input_device.read(50)
                    for event in midi_events:
                        data, timestamp = event

                        # Unpack generally first.
                        status, data1, data2, _ = data  # type: ignore

                        time_diff_midi = timestamp - last_midi_event_timestamp  # type: ignore
                        ticks = ms_to_ticks(time_diff_midi)
                        last_midi_event_timestamp = timestamp

                        # Parse Message Type
                        msg_type = status & 0xF0
                        channel = status & 0x0F

                        # --- 1. Handle Control Changes (Pedal) ---
                        if msg_type == 0xB0:  # Control Change
                            cc_num = data1
                            cc_val = data2

                            # Record the CC event to the MIDI track so the saved file is correct
                            track.append(
                                mido.Message(
                                    "control_change",
                                    channel=channel,
                                    control=cc_num,
                                    value=cc_val,
                                    time=ticks,
                                )
                            )

                            if cc_num == 64:  # Sustain Pedal
                                is_pedal_down = cc_val >= 64

                                # Pedal Released (Down -> Up)
                                if sustain_active[channel] and not is_pedal_down:
                                    # Process all buffered notes for this channel
                                    for buf_note in sustained_notes_buffer[channel]:
                                        start_ts = buf_note["start_ts"]
                                        note_num = buf_note["note"]
                                        vel = buf_note["vel"]

                                        # Duration is calculated from Note Start -> Pedal Release (Now)
                                        duration_ms = timestamp - start_ts
                                        is_percussion = (
                                            channel == MIDI_PERCUSSION_CHANNEL
                                        )

                                        instruction = self._format_note_string(
                                            note_num,
                                            vel,
                                            duration_ms,
                                            0,
                                            False,
                                            True,  # Muted (pedal release doesn't re-trigger sound, usually)
                                            is_percussion,
                                        )
                                        # Note: In a live coding context, firing the instruction on pedal
                                        # lift might feel delayed, but it is accurate to the code duration.
                                        # We un-mute it if you want the visual feedback to imply a new "code block"
                                        # was finalized.

                                        # Actually, for the Symphony engine, we likely want to execute the instruction
                                        # now that we finally know its duration.

                                        # Let's regenerate the instruction string without mute if desired,
                                        # but usually Symphony plays on execution.
                                        # To prevent double playing sound (since the note stopped physically),
                                        # we might want mute=True, OR we accept that the code runs now.
                                        # For now, let's behave like normal note_off:
                                        instruction = self._format_note_string(
                                            note_num,
                                            vel,
                                            duration_ms,
                                            0,
                                            False,
                                            True,
                                            is_percussion,
                                        )
                                        on_instruction(instruction)

                                    sustained_notes_buffer[channel] = []

                                sustain_active[channel] = is_pedal_down

                        # --- 2. Handle Note Events ---
                        elif msg_type == 0x90 and data2 > 0:  # Note On
                            note = data1
                            velocity = data2

                            self.active_notes[note] = (timestamp, velocity)
                            track.append(
                                mido.Message(
                                    "note_on",
                                    channel=channel,
                                    note=note,
                                    velocity=velocity,
                                    time=ticks,
                                )
                            )

                        elif msg_type == 0x80 or (
                            msg_type == 0x90 and data2 == 0
                        ):  # Note Off
                            note = data1
                            velocity = data2  # Usually 0

                            # Always record the Note Off to the MIDI track (raw recording)
                            # convert_file will handle the complex duration logic for the file later.
                            track.append(
                                mido.Message(
                                    "note_off",
                                    channel=channel,
                                    note=note,
                                    velocity=0,
                                    time=ticks,
                                )
                            )

                            if note in self.active_notes:
                                start_time, on_velocity = self.active_notes.pop(note)

                                # Logic for Live Feedback (on_instruction)
                                if sustain_active[channel]:
                                    # Buffer it! Don't execute yet.
                                    sustained_notes_buffer[channel].append(
                                        {
                                            "note": note,
                                            "vel": on_velocity,
                                            "start_ts": start_time,
                                        }
                                    )
                                else:
                                    # Standard behavior
                                    duration_ms = timestamp - start_time
                                    is_percussion = channel == MIDI_PERCUSSION_CHANNEL

                                    instruction = self._format_note_string(
                                        note,
                                        on_velocity,
                                        duration_ms,
                                        0,
                                        False,
                                        True,
                                        is_percussion,
                                    )
                                    on_instruction(instruction)

        except KeyboardInterrupt:
            pass
        finally:
            input_device.close()

            # --- Post-Processing: MIDI to Symphony ---
            if save_path:
                choice = input("\n  Save recording? (y/n): ").strip().lower()
                if choice != "y":
                    print("  Recording discarded.")
                    return

                with tempfile.NamedTemporaryFile(
                    suffix=".mid", delete=False
                ) as tmp_midi:
                    temp_midi_path = tmp_midi.name
                    mid.save(temp_midi_path)

                try:
                    print(f"  Converting recording to Symphony format...")
                    self.convert_file(temp_midi_path, save_path)
                finally:
                    if os.path.exists(temp_midi_path):
                        os.remove(temp_midi_path)

            on_interrupt()
