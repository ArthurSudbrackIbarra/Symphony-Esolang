import mido
import math
import pygame.midi
import time
from typing import Union, Callable
from engine.constants import PITCH_NAMES


class Symphony_Midi_Manager:
    def __init__(self):
        # Configuration.
        self.resolution = 24  # 24 lines per beat
        self.bpm = 120

        # Live listener state.
        self.active_notes = {}
        self.last_event_time = 0

    # --- Common Utility Methods ---

    def _format_note_string(
        self, note_num: int, velocity: int, duration_ms: int, ignore_instructions=True
    ) -> str:
        """Standardizes the symphony note string format used by both modes."""
        pitch = PITCH_NAMES[note_num % 12]
        octave = (note_num // 12) - 1
        prefix = "_" if ignore_instructions else ""
        return f"{prefix}{pitch}{octave} v{velocity} d{max(round(duration_ms), 1)}"

    # --- Method 1: MIDI File Conversion (Logic Preserved) ---

    def convert_file(self, midi_path: str, output_path: str):
        """Converts an existing MIDI file to a Symphony text file."""
        mid = mido.MidiFile(midi_path)
        ticks_per_beat = mid.ticks_per_beat
        ticks_per_line = ticks_per_beat / self.resolution

        active_notes = {}
        final_notes = []
        tempo_changes = []
        current_orig_bpm = 120

        # Pass 1: extract notes and tempo changes.
        for track in mid.tracks:
            abs_tick = 0
            for msg in track:
                abs_tick += msg.time
                if msg.type == "set_tempo":
                    current_orig_bpm = mido.tempo2bpm(msg.tempo)
                    new_high_bpm = math.floor(
                        current_orig_bpm * self.resolution)
                    line_idx = round(abs_tick / ticks_per_line)
                    tempo_changes.append((line_idx, new_high_bpm))

                if msg.type == "note_on" and msg.velocity > 0:
                    active_notes[(msg.note, msg.channel)] = (
                        abs_tick,
                        msg.velocity,
                        current_orig_bpm,
                    )

                elif msg.type == "note_off" or (
                    msg.type == "note_on" and msg.velocity == 0
                ):
                    key = (msg.note, msg.channel)
                    if key in active_notes:
                        start_tick, velocity, start_bpm = active_notes.pop(key)
                        duration_ticks = abs_tick - start_tick
                        duration_ms = (duration_ticks * 60000) / (
                            start_bpm * ticks_per_beat
                        )

                        final_notes.append(
                            {
                                "start_tick": start_tick,
                                "note": msg.note,
                                "velocity": velocity,
                                "duration": duration_ms,
                            }
                        )

        # Pass 2: Map to the symphony line matrix.
        beat_map = {}
        for n in final_notes:
            line_idx = round(n["start_tick"] / ticks_per_line)
            note_str = self._format_note_string(
                n["note"], n["velocity"], n["duration"])

            if line_idx not in beat_map:
                beat_map[line_idx] = []
            if note_str not in beat_map[line_idx]:
                beat_map[line_idx].append(note_str)

        for line_idx, new_bpm in tempo_changes:
            tempo_str = f"[set-bpm {new_bpm}]"
            if line_idx not in beat_map:
                beat_map[line_idx] = []
            beat_map[line_idx].insert(0, tempo_str)

        # Pass 3: construct sparse matrix using [wait-beat].
        symphony_lines = ["[start]"]
        if not any(tc[0] == 0 for tc in tempo_changes):
            symphony_lines.append(f"[set-bpm {120 * self.resolution}]")

        sorted_lines = sorted(beat_map.keys())
        for i in range(len(sorted_lines)):
            current_idx = sorted_lines[i]
            instructions = beat_map[current_idx]

            if i < len(sorted_lines) - 1:
                next_idx = sorted_lines[i + 1]
                gap = next_idx - current_idx - 1
                if gap > 0:
                    instructions.append(f"[wait-beat {gap}]")

            symphony_lines.append("; ".join(instructions))

        symphony_lines.append("[end]\n")

        with open(output_path, "w") as f:
            f.write("\n".join(symphony_lines))

        print(f"Conversion complete! Saved to: {output_path}")

    # --- Method 2: Live MIDI Input ---

    def listen(
        self, on_instruction: Callable[[str], None], on_interrupt: Callable[[], None], device_id: Union[int, None] = None
    ):
        """Polls the MIDI device and triggers the callback with Symphony instructions."""
        pygame.midi.init()

        # Print available devices.
        print("Available MIDI Input Devices:")
        for i in range(pygame.midi.get_count()):
            info = pygame.midi.get_device_info(i)
            interf, name, is_input, is_output, opened = info
            if is_input:
                print(f"ID {i}: {name.decode()} (Interface: {interf.decode()})")

        device_id = (
            device_id if device_id is not None else pygame.midi.get_default_input_id()
        )
        if device_id == -1:
            raise IOError("No MIDI input devices found.")

        input_device = pygame.midi.Input(device_id)
        self.last_event_time = time.perf_counter()

        print(
            f"Listening to MIDI Device: {pygame.midi.get_device_info(device_id)}")

        try:
            while True:
                if input_device.poll():
                    midi_events = input_device.read(10)

                    for event in midi_events:
                        data, timestamp = event
                        status, note, velocity, _ = data  # type: ignore
                        current_time = time.perf_counter()

                        # Note on.
                        if status == 144 and velocity > 0:
                            delta = current_time - self.last_event_time
                            beats_to_wait = round(
                                delta * (self.bpm / 60) * self.resolution
                            )

                            if beats_to_wait > 0:
                                on_instruction(f"[wait-beat {beats_to_wait}]")

                            self.active_notes[note] = (current_time, velocity)
                            self.last_event_time = current_time

                        # Note off.
                        elif status == 128 or (status == 144 and velocity == 0):
                            if note in self.active_notes:
                                start_time, on_velocity = self.active_notes.pop(
                                    note)
                                duration_ms = (
                                    current_time - start_time) * 1000

                                instruction = self._format_note_string(
                                    note, on_velocity, duration_ms
                                )
                                on_instruction(instruction)

                # Small sleep to prevent CPU overload.
                time.sleep(0.001)
        except KeyboardInterrupt:
            print("\nListener stopped.")
        finally:
            input_device.close()
            pygame.midi.quit()
            on_interrupt()
