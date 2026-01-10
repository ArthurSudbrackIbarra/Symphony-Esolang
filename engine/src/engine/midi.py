import os
import tempfile
import mido
import math
import pygame.midi
from typing import Union, Callable, List, Tuple
from engine.constants import PITCH_NAMES

# ! Requires pygame.midi.init() to be called beforehand.


class Symphony_Midi_Manager:
    def __init__(self):
        # 24 is a standard high-res PPQ (Pulse Per Quarter note) for text conversion.
        # It allows for triplets (24/3=8) and 16th notes (24/4=6) perfectly.
        self.resolution = 24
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
    ) -> str:
        """Formats a note into Symphony text format."""
        # Safety check for pitch names.
        pitch_idx = note_num % 12
        if pitch_idx >= len(PITCH_NAMES):
            # Or handle error appropriately.
            return ""

        pitch = PITCH_NAMES[pitch_idx]
        octave = (note_num // 12) - 1
        prefix = ""
        if ignore_instructions:
            prefix += "_"
        if mute:
            prefix += "!"

        # Ensure minimum duration of 1ms to avoid 0.
        safe_duration = max(round(duration_ms), 1)
        return f"{prefix}{pitch}{octave} v{velocity} d{safe_duration} i{instrument_id}"

    # --- Method 1: Improved MIDI File Conversion ---

    def convert_file(self, midi_path: str, output_path: str):
        """
        Converts MIDI to Symphony using a Linear Delta approach.
        This ensures perfect synchronization across tracks and tempo changes.
        """
        mid = mido.MidiFile(midi_path)
        ticks_per_beat = mid.ticks_per_beat

        # 1. Merge all tracks into one sorted stream of messages.
        # This fixes the issue where tempo maps (Track 0) and notes (Track 1) desync.
        merged_events = mido.merge_tracks(mid.tracks)

        symphony_lines = [
            "// Auto-generated Symphony file.",
            "[start]",
            f"[set-resolution {self.resolution}]",
            # Initial default BPM in case the MIDI doesn't start with one.
            f"[set-bpm {120 * self.resolution}]",
        ]

        current_time_ticks = 0
        last_event_ticks = 0

        # Buffer to hold notes that happen at the exact same tick.
        current_line_notes = []

        # State tracking
        current_bpm = 120

        # Key: (note, channel) -> Value: (start_tick, velocity).
        active_notes_start = {}

        for msg in merged_events:
            # Advance time accumulator.
            current_time_ticks += msg.time

            # --- 1. Handle Time Gaps (Wait Logic) ---
            delta_ticks = current_time_ticks - last_event_ticks

            # If time has passed and we have pending notes from the previous timestep,
            # we must flush them to the file before waiting.
            if delta_ticks > 0 and current_line_notes:
                symphony_lines.append("; ".join(current_line_notes))
                current_line_notes = []

            # If there is a significant gap, insert a wait-beat.
            if delta_ticks > 0:
                # Calculate how many "lines" (resolution steps) to wait
                # Formula: (Delta / TicksPerBeat) * Resolution.
                wait_lines = (delta_ticks / ticks_per_beat) * self.resolution

                # We round to nearest integer.
                # Since we process deltas relatively, rounding errors don't accumulate globally.
                wait_lines_int = round(wait_lines)

                if wait_lines_int > 0:
                    symphony_lines.append(f"[wait-beat {wait_lines_int}]")

                # Reset last event tracker to now.
                last_event_ticks = current_time_ticks

            # --- 2. Process Events ---

            # A. Tempo Changes
            if msg.type == "set_tempo":
                # If we have pending notes on this exact line, flush them first
                # so the tempo change applies to subsequent lines.
                if current_line_notes:
                    symphony_lines.append("; ".join(current_line_notes))
                    current_line_notes = []

                new_bpm = mido.tempo2bpm(msg.tempo)
                current_bpm = new_bpm

                # Calculate the "Symphony BPM" (Real BPM * Resolution).
                symphony_bpm = math.floor(new_bpm * self.resolution)
                symphony_lines.append(f"[set-bpm {symphony_bpm}]")

            # B. Note On
            elif msg.type == "note_on" and msg.velocity > 0:
                active_notes_start[(msg.note, msg.channel)] = (
                    current_time_ticks,
                    msg.velocity,
                )

            # C. Note Off (or Note On w/ vel=0).
            elif msg.type == "note_off" or (
                msg.type == "note_on" and msg.velocity == 0
            ):
                key = (msg.note, msg.channel)
                if key in active_notes_start:
                    start_tick, velocity = active_notes_start.pop(key)

                    # Calculate duration in MS using the CURRENT tempo logic is tricky
                    # if tempo changed mid-note. For simplicity in conversion,
                    # we estimate using current BPM or a simplified conversion.
                    # For strict accuracy, we'd need a tempo map lookup, but this suffices for most.
                    note_len_ticks = current_time_ticks - start_tick
                    duration_ms = (
                        mido.tick2second(
                            note_len_ticks, ticks_per_beat, mido.bpm2tempo(current_bpm)
                        )
                        * 1000
                    )

                    # Create the note string.
                    note_str = self._format_note_string(
                        msg.note, velocity, duration_ms, 0,True, False
                    )

                    # Add to the buffer (it will be written when time advances)
                    # Note: We add it at the 'note_off' time?
                    # NO: notes are declared at their START.
                    # This logic requires a slight shift: We can't write the line
                    # until we know the duration (Note Off).
                    # But Symphony plays notes sequentially.

                    # CORRECTION: The standard way for text music players is usually
                    # "Event triggers sound". But we have durations.
                    # If we wait for Note Off to write Note On, the note will play late.
                    # WE MUST write Note On immediately. But we don't know duration yet.

                    # HACK FOR STREAMING CONVERSION:
                    # In a file converter, we can look ahead. But `mido` is event based.
                    # To fix this, we need to pre-process or change how we store 'current_line_notes'.

        # --- RE-STRATEGY for Duration Handling ---
        # Because we need the Duration at the moment of 'Note On', but we only know it at 'Note Off',
        # we cannot purely stream 1-pass without buffering.
        # We need to collect all notes first (Pass 1), then write them (Pass 2).

        # Let's re-run a simplified extraction first using the merged stream.
        final_note_events = []  # list of {start_tick, note, vel, duration_ms}

        # We need a tempo map to calculate MS duration accurately.
        tempo_changes = []  # (tick, tempo)

        # Re-iterator for the robust 2-pass approach.
        merged_events = mido.merge_tracks(mid.tracks)

        active_starts = {}
        abs_ticks = 0

        # Default MIDI tempo (120bpm).
        current_tempo = 500000

        # Dictionary to track the instrument for each channel (0-15).
        channel_instruments = {i: 0 for i in range(16)}

        for msg in merged_events:
            abs_ticks += msg.time

            # Capture program changes (instrument updates).
            if msg.type == "program_change":
                channel_instruments[msg.channel] = msg.program

            if msg.type == "set_tempo":
                tempo_changes.append((abs_ticks, msg.tempo))
                current_tempo = msg.tempo

            elif msg.type == "note_on" and msg.velocity > 0:
                active_starts[(msg.note, msg.channel)] = (
                    abs_ticks,
                    msg.velocity,
                    current_tempo,
                    channel_instruments[msg.channel],
                )

            elif msg.type == "note_off" or (
                msg.type == "note_on" and msg.velocity == 0
            ):
                key = (msg.note, msg.channel)
                if key in active_starts:
                    s_tick, vel, s_tempo, inst_id = active_starts.pop(key)

                    # Simple duration calc (using start tempo).
                    dur_sec = mido.tick2second(
                        abs_ticks - s_tick, ticks_per_beat, s_tempo
                    )

                    final_note_events.append(
                        {
                            "tick": s_tick,
                            "note": msg.note,
                            "vel": vel,
                            "dur": dur_sec * 1000,
                            "inst": inst_id
                        }
                    )

        # Sort notes by start tick to ensure order.
        final_note_events.sort(key=lambda x: x["tick"])

        # --- Final Construction Pass ---

        # Now we rebuild the Symphony file using the "Delta" logic on the PROCESSED notes.

        symphony_lines = [
            "// Auto-generated Symphony file.",
            f"[start]",
            f"[set-resolution {self.resolution}]",
        ]

        # We also need to inject tempo changes into this sorted list of events.
        # Let's create a unified event list: (tick, type, data).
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
        symphony_lines.append(f"[set-bpm {120 * self.resolution}]")

        for event in all_events:
            event_tick = event["tick"]

            # Calculate delta from current head.
            diff = event_tick - current_tick

            # If we moved forward in time.
            if diff > 0:
                # 1. Flush any notes occurring at the PREVIOUS timestamp.
                if line_buffer:
                    symphony_lines.append("; ".join(line_buffer))
                    line_buffer = []

                # 2. Add Wait
                # Logic: Convert ticks to lines.
                wait_lines = round((diff / ticks_per_beat) * self.resolution)
                if wait_lines > 0:
                    symphony_lines.append(f"[wait-beat {wait_lines}]")

                current_tick = event_tick

            # Process Event
            if event["type"] == "tempo":
                # If notes are pending on this exact line, flush them before changing tempo.
                if line_buffer:
                    symphony_lines.append("; ".join(line_buffer))
                    line_buffer = []

                new_bpm = mido.tempo2bpm(event["val"])
                sy_bpm = math.floor(new_bpm * self.resolution)
                symphony_lines.append(f"[set-bpm {sy_bpm}]")

            elif event["type"] == "note":
                n = event["data"]
                note_str = self._format_note_string(
                    n["note"], n["vel"], n["dur"], n["inst"], True, False
                )
                line_buffer.append(note_str)

        # Flush final buffer.
        if line_buffer:
            symphony_lines.append("; ".join(line_buffer))

        symphony_lines.append("[end]\n")

        with open(output_path, "w") as f:
            f.write("\n".join(symphony_lines))

        print(f"Conversion complete! Saved to: {output_path}")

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
                        status, note, velocity, _ = data  # type: ignore

                        time_diff_midi = timestamp - last_midi_event_timestamp  # type: ignore
                        ticks = ms_to_ticks(time_diff_midi)

                        is_note_on = status == 144 and velocity > 0
                        is_note_off = status == 128 or (status == 144 and velocity == 0)

                        if is_note_on:
                            self.active_notes[note] = (timestamp, velocity)
                            track.append(
                                mido.Message(
                                    "note_on", note=note, velocity=velocity, time=ticks
                                )
                            )
                            last_midi_event_timestamp = timestamp
                        elif is_note_off:
                            if note in self.active_notes:
                                start_time, on_velocity = self.active_notes.pop(note)
                                duration_ms = timestamp - start_time
                                instruction = self._format_note_string(
                                    note, on_velocity, duration_ms, 0, False, True
                                )
                                on_instruction(instruction)
                                track.append(
                                    mido.Message(
                                        "note_off", note=note, velocity=0, time=ticks
                                    )
                                )
                                last_midi_event_timestamp = timestamp
        except KeyboardInterrupt:
            pass
        finally:
            input_device.close()

            # --- Post-Processing: MIDI to Symphony ---
            if save_path:
                choice = input("\nSave recording? (y/n): ").strip().lower()
                if choice != "y":
                    print("Recording discarded.")
                    return

                # 1. Create a temporary MIDI file.
                with tempfile.NamedTemporaryFile(
                    suffix=".mid", delete=False
                ) as tmp_midi:
                    temp_midi_path = tmp_midi.name
                    mid.save(temp_midi_path)

                try:
                    # 2. Use our existing converter to create the .symphony file.
                    # This applies the resolution, wait-beats, and formatting logic automatically.
                    print(f"Converting recording to Symphony format...")
                    self.convert_file(temp_midi_path, save_path)
                finally:
                    # 3. Clean up the temp MIDI file.
                    if os.path.exists(temp_midi_path):
                        os.remove(temp_midi_path)

            on_interrupt()
