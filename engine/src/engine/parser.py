import re
from typing import List
from engine.token import (
    Start_Token, End_Token, Wait_Token, Wait_Beat_Token, Set_BPM_Token,
    Set_Default_Duration_Token, Set_Default_Velocity_Token, Empty_Token,
    Base_Token, Base_Note_Token_Config, Set_Instrument_Token, Velocity, Pitch,
    C_Note_Token, D_Note_Token, E_Note_Token, F_Note_Token,
    G_Note_Token, A_Note_Token, B_Note_Token, C_Sharp_Note_Token,
    D_Sharp_Note_Token, F_Sharp_Note_Token,
    G_Sharp_Note_Token, A_Sharp_Note_Token,
)


class Symphony_Parser:
    def __init__(self):
        self.default_duration = 500
        self.default_velocity = Velocity.MEZZO
        self.token_pattern = re.compile(r'\((.*?)\)|<(.*?)>')

    def parse_file(self, file_path: str) -> List[List[Base_Token]]:
        with open(file_path, 'r') as f:
            lines = f.readlines()

        matrix = []
        for line in lines:
            # Skip comment lines.
            if line.strip().startswith('//'):
                continue

            clean_line = line.split('//')[0].strip()

            # Empty lines count as empty tokens.
            # They affect timing but have no instructions.
            if not clean_line:
                matrix.append([Empty_Token()])
                continue

            line_tokens = []
            matches = self.token_pattern.finditer(clean_line)

            for match in matches:
                content_parenthesis = match.group(1)
                content_angle = match.group(2)

                if content_parenthesis:
                    token = self._parse_single_token(
                        content_parenthesis, ignore=False)
                    line_tokens.append(token)
                elif content_angle:
                    token = self._parse_single_token(
                        content_angle, ignore=True)
                    line_tokens.append(token)

            if line_tokens:
                matrix.append(line_tokens)

        return matrix

    def _parse_single_token(self, text: str, ignore: bool) -> Base_Token:
        parts = text.lower().split()
        cmd = parts[0]

        # 1. Handle macros.
        if cmd == "start":
            return Start_Token()

        if cmd == "end":
            return End_Token()

        if cmd == "wait":
            return Wait_Token(int(parts[1]))

        if cmd == "wait-beat":
            return Wait_Beat_Token(int(parts[1]))

        if cmd == "set-bpm":
            return Set_BPM_Token(int(parts[1]))

        if cmd == "set-instrument":
            return Set_Instrument_Token(int(parts[1]))

        if cmd == "set-default-duration":
            self.default_duration = int(parts[1])
            return Set_Default_Duration_Token(self.default_duration)

        if cmd == "set-default-velocity":
            vel_str = parts[1].upper()
            velocity = Velocity[vel_str if vel_str != 'PIANO' else 'PIANO']
            self.default_velocity = velocity
            return Set_Default_Velocity_Token(self.default_velocity)

        # 2. Handle notes (e.g., c4, f#2).
        # Regex to split note name (C, C#) and octave (4).
        note_match = re.match(r"([a-g]#?)(\d)?", cmd)
        if note_match:
            pitch_str = note_match.group(1).upper().replace("#", "S")
            pitch = Pitch[pitch_str]
            octave = int(note_match.group(2)) if note_match.group(2) else 3

            # Parse parameters (duration=200 velocity=forte).
            params = {p.split('=')[0]: p.split('=')[1]
                      for p in parts[1:] if '=' in p}

            duration = int(params.get('duration', self.default_duration))
            mute = params.get('mute', 'false').lower() == 'true'

            # Note: velocity enum mapping usually needs manual check if names differ.
            vel_str = params.get('velocity', 'mezzo').upper()
            velocity = Velocity[vel_str if vel_str != 'PIANO' else 'PIANO']

            config = Base_Note_Token_Config(
                octave, duration, velocity, ignore, mute
            )

            # Class mapping based on pitch.
            note_classes = {
                Pitch.C: C_Note_Token, Pitch.D: D_Note_Token, Pitch.E: E_Note_Token,
                Pitch.F: F_Note_Token, Pitch.G: G_Note_Token, Pitch.A: A_Note_Token,
                Pitch.B: B_Note_Token, Pitch. CS: C_Sharp_Note_Token, Pitch.DS: D_Sharp_Note_Token,
                Pitch.FS: F_Sharp_Note_Token, Pitch.GS: G_Sharp_Note_Token, Pitch.AS: A_Sharp_Note_Token
            }

            # Handle jumps and labels specifically.
            if pitch == Pitch.A:
                target_label = params.get('label', 'default')
                return A_Note_Token(config, target_label)
            if pitch == Pitch.B:
                label = params.get('label', 'default')
                return B_Note_Token(config, label)

            return note_classes[pitch](config)

        raise ValueError(f"Invalid token: {text}")
