import mido
import math

PITCH_NAMES = ["c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b"]


class Symphony_Midi_Converter:
    def __init__(self, midi_path: str):
        self.mid = mido.MidiFile(midi_path)
        # 24 lines per original MIDI beat.
        self.resolution = 24

    def convert(self, output_path: str):
        ticks_per_beat = self.mid.ticks_per_beat
        ticks_per_line = ticks_per_beat / self.resolution

        active_notes = {}
        final_notes = []
        tempo_changes = []

        # Default starting state.
        current_orig_bpm = 120

        # Pass 1: extract notes and tempo changes.
        for track in self.mid.tracks:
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
                        duration_ms = round(
                            (duration_ticks * 60000) /
                            (start_bpm * ticks_per_beat)
                        )
                        final_notes.append(
                            {
                                "start_tick": start_tick,
                                "note": msg.note,
                                "velocity": velocity,
                                "duration": max(duration_ms, 1),
                            }
                        )

        # Pass 2: Map to the symphony line matrix.
        beat_map = {}
        for n in final_notes:
            line_idx = round(n["start_tick"] / ticks_per_line)
            pitch = PITCH_NAMES[n["note"] % 12]
            octave = (n["note"] // 12) - 1
            note_str = f"_{pitch}{octave} v{n['velocity']} d{n['duration']}"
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

        # Initial BPM setup.
        if not any(tc[0] == 0 for tc in tempo_changes):
            symphony_lines.append(f"[set-bpm {120 * self.resolution}]")

        sorted_lines = sorted(beat_map.keys())

        for i in range(len(sorted_lines)):
            current_idx = sorted_lines[i]
            instructions = beat_map[current_idx]

            # Check for a gap until the next instruction line.
            if i < len(sorted_lines) - 1:
                next_idx = sorted_lines[i + 1]
                gap = next_idx - current_idx - 1
                if gap > 0:
                    # Add the wait instruction to the current line.
                    instructions.append(f"[wait-beat {gap}]")

            symphony_lines.append("; ".join(instructions))

        symphony_lines.append("[end]")
        symphony_lines.append("")

        with open(output_path, "w") as f:
            f.write("\n".join(symphony_lines))

        print(
            f"Conversion complete! Symphony file saved to: {output_path}\nNote that manual adjustments may be needed for optimal results."
        )
