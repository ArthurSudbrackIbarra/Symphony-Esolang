import mido
import math

PITCH_NAMES = ['c', 'c#', 'd', 'd#', 'e', 'f', 'f#', 'g', 'g#', 'a', 'a#', 'b']


class Symphony_Midi_Converter:
    def __init__(self, midi_path: str):
        self.mid = mido.MidiFile(midi_path)
        # 24 lines per original MIDI beat
        self.resolution = 24

    def convert(self, output_path: str):
        ticks_per_beat = self.mid.ticks_per_beat
        ticks_per_line = ticks_per_beat / self.resolution

        active_notes = {}
        final_notes = []
        tempo_changes = []  # Stores (line_idx, new_high_precision_bpm)

        # Default starting state
        current_orig_bpm = 120

        # Pass 1: Extract Notes and Tempo Changes
        for track in self.mid.tracks:
            abs_tick = 0
            for msg in track:
                abs_tick += msg.time

                # Track Tempo Changes
                if msg.type == 'set_tempo':
                    current_orig_bpm = mido.tempo2bpm(msg.tempo)
                    new_high_bpm = math.floor(
                        current_orig_bpm * self.resolution)
                    line_idx = round(abs_tick / ticks_per_line)
                    tempo_changes.append((line_idx, new_high_bpm))

                # Track Note Starts
                if msg.type == 'note_on' and msg.velocity > 0:
                    active_notes[(msg.note, msg.channel)] = (
                        abs_tick, msg.velocity, current_orig_bpm)

                # Track Note Ends
                elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                    key = (msg.note, msg.channel)
                    if key in active_notes:
                        start_tick, velocity, start_bpm = active_notes.pop(key)
                        duration_ticks = abs_tick - start_tick

                        # Use the BPM active at the start of the note for duration calculation
                        duration_ms = round(
                            (duration_ticks * 60000) / (start_bpm * ticks_per_beat))

                        final_notes.append({
                            'start_tick': start_tick,
                            'note': msg.note,
                            'velocity': velocity,
                            'duration': max(duration_ms, 1)
                        })

        # Pass 2: Map to the symphony line matrix
        beat_map = {}
        max_line = 0

        # Place notes in the map
        for n in final_notes:
            line_idx = round(n['start_tick'] / ticks_per_line)
            max_line = max(max_line, line_idx)

            pitch = PITCH_NAMES[n['note'] % 12]
            octave = (n['note'] // 12) - 1
            note_str = f"_{pitch}{octave} v{n['velocity']} d{n['duration']}"

            if line_idx not in beat_map:
                beat_map[line_idx] = []
            if note_str not in beat_map[line_idx]:
                beat_map[line_idx].append(note_str)

        # Place tempo changes in the map
        for line_idx, new_bpm in tempo_changes:
            max_line = max(max_line, line_idx)
            tempo_str = f"[set-bpm {new_bpm}]"

            if line_idx not in beat_map:
                beat_map[line_idx] = []
            # We want tempo changes to be at the start of the line's instructions
            beat_map[line_idx].insert(0, tempo_str)

        # Pass 3: Construct the string
        symphony_lines = ["[start]"]

        # If no tempo was found at tick 0, provide a default
        if not any(tc[0] == 0 for tc in tempo_changes):
            symphony_lines.append(f"[set-bpm {120 * self.resolution}]")

        for i in range(max_line + 1):
            if i in beat_map:
                symphony_lines.append("; ".join(beat_map[i]))
            else:
                symphony_lines.append("")

        symphony_lines.append("[end]")

        with open(output_path, 'w') as f:
            f.write("\n".join(symphony_lines))

        print(
            f"CONVERSION COMPLETE: Processed {len(tempo_changes)} tempo changes.")
