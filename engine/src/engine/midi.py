import mido
import math


PITCH_NAMES = ['c', 'c#', 'd', 'd#',
               'e', 'f', 'f#', 'g', 'g#', 'a', 'a#', 'b']


class Symphony_Midi_Converter:
    def __init__(self, midi_path: str):
        self.mid = mido.MidiFile(midi_path)

        # RESOLUTION defines how many Symphony lines represent ONE original MIDI beat.
        # 24 is a great number because it's divisible by 2, 3, 4, 6, and 8 (handles triplets and 16th notes).
        self.resolution = 24

    def _get_v_label(self, vel: int) -> str:
        if vel < 40:
            return "v1"
        if vel < 80:
            return "v2"
        if vel < 110:
            return "v3"
        return "v4"

    def _get_bpm(self) -> int:
        for track in self.mid.tracks:
            for msg in track:
                if msg.type == 'set_tempo':
                    return math.floor(mido.tempo2bpm(msg.tempo))
        return 120

    def convert(self, output_path: str):
        # Calculate the high-precision BPM for the Symphony engine.
        orig_bpm = self._get_bpm()
        high_precision_bpm = orig_bpm * self.resolution

        ticks_per_beat = self.mid.ticks_per_beat
        # How many MIDI ticks represent one line in our new high-speed file.
        ticks_per_line = ticks_per_beat / self.resolution

        beat_map = {}
        max_line = 0

        # Pass 1: Map every note to a specific "High Precision Line".
        for track in self.mid.tracks:
            abs_tick = 0
            for msg in track:
                abs_tick += msg.time

                if msg.type == 'note_on' and msg.velocity > 0:
                    # Determine the exact line index based on the tick position.
                    line_idx = round(abs_tick / ticks_per_line)
                    max_line = max(max_line, line_idx)

                    pitch = PITCH_NAMES[msg.note % 12]
                    octave = (msg.note // 12) - 1
                    vel = self._get_v_label(msg.velocity)
                    note_str = f"_{pitch}{octave} {vel}"

                    if line_idx not in beat_map:
                        beat_map[line_idx] = []

                    # Store the note, allowing for chords if they fall on the same exact "frame".
                    if note_str not in beat_map[line_idx]:
                        beat_map[line_idx].append(note_str)

        # Pass 2: Build the Symphony file with the fast BPM.
        symphony_lines = [
            "[start]",
            "[set-default-duration 500]",
            f"[set-bpm {high_precision_bpm}]",
            "// High Precision Mode: Each line is 1/24th of a beat."
        ]

        for i in range(max_line + 1):
            if i in beat_map:
                symphony_lines.append(" ; ".join(beat_map[i]))
            else:
                # An empty line now represents a very tiny slice of time.
                symphony_lines.append("")

        symphony_lines.append("[end]")

        # Save result.
        with open(output_path, 'w') as f:
            f.write("\n".join(symphony_lines))

        print(f"High-Precision conversion complete!")
        print(
            f"Original BPM: {orig_bpm} -> Symphony BPM: {high_precision_bpm}")
        print(f"Resolution: {self.resolution} lines per beat.")
