import mido
import math

PITCH_NAMES = ['c', 'c#', 'd', 'd#', 'e', 'f', 'f#', 'g', 'g#', 'a', 'a#', 'b']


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
        orig_bpm = self._get_bpm()
        high_precision_bpm = orig_bpm * self.resolution
        ticks_per_beat = self.mid.ticks_per_beat
        ticks_per_line = ticks_per_beat / self.resolution

        # Maps (note, channel) -> start_tick.
        active_notes = {}
        # Stores the final note data for processing.
        final_notes = []

        # Pass 1: Extract Notes and calculate their durations.
        for track in self.mid.tracks:
            abs_tick = 0
            for msg in track:
                abs_tick += msg.time

                # Check for Note On (Start).
                if msg.type == 'note_on' and msg.velocity > 0:
                    active_notes[(msg.note, msg.channel)] = (
                        abs_tick, msg.velocity)

                # Check for Note Off (End)
                elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                    key = (msg.note, msg.channel)
                    if key in active_notes:
                        start_tick, velocity = active_notes.pop(key)
                        duration_ticks = abs_tick - start_tick

                        # Convert ticks to milliseconds.
                        # Formula: (ticks * 60,000) / (BPM * ticks_per_beat).
                        duration_ms = round(
                            (duration_ticks * 60000) / (orig_bpm * ticks_per_beat))

                        final_notes.append({
                            'start_tick': start_tick,
                            'note': msg.note,
                            'velocity': velocity,
                            # Ensure at least 1ms
                            'duration': max(duration_ms, 1)
                        })

        # Pass 2: Map to the symphony line matrix.
        beat_map = {}
        max_line = 0

        for n in final_notes:
            line_idx = round(n['start_tick'] / ticks_per_line)
            max_line = max(max_line, line_idx)

            pitch = PITCH_NAMES[n['note'] % 12]
            octave = (n['note'] // 12) - 1
            vel = self._get_v_label(n['velocity'])
            dur = n['duration']

            # Format: _c3 v2 d500.
            note_str = f"_{pitch}{octave} {vel} d{dur}"

            if line_idx not in beat_map:
                beat_map[line_idx] = []

            if note_str not in beat_map[line_idx]:
                beat_map[line_idx].append(note_str)

        # Pass 3: Construct the string.
        symphony_lines = [
            "[start]",
            f"[set-bpm {high_precision_bpm}]",
            ""
        ]

        for i in range(max_line + 1):
            if i in beat_map:
                symphony_lines.append("; ".join(beat_map[i]))
            else:
                symphony_lines.append("")

        symphony_lines.append("[end]")

        with open(output_path, 'w') as f:
            f.write("\n".join(symphony_lines))

        print("-" * 50)
        print("CONVERSION COMPLETE")
        print(f"Original BPM: {orig_bpm} | Symphony BPM: {high_precision_bpm}")
        print("NOTE: This conversion is not perfect. MIDI timing can be complex.")
        print("Feel free to manually update the file, change the resolution, or tweak the BPM.")
        print("-" * 50)
