import re
from typing import List, Union
from engine.tokens import (
    Start_Token, End_Token, Wait_Token, Wait_Beat_Token, Set_BPM_Token, Set_Default_Octave_Token,
    Set_Default_Duration_Token, Set_Default_Velocity_Token, Empty_Token, Label_Token,
    Base_Token, Base_Note_Token_Config, Set_Instrument_Token, Pitch, Force_Duration_Token,
    C_Note_Token, D_Note_Token, E_Note_Token, F_Note_Token, Force_Velocity_Token,
    G_Note_Token, A_Note_Token, B_Note_Token, C_Sharp_Note_Token, Force_Octave_Token,
    D_Sharp_Note_Token, F_Sharp_Note_Token,
    G_Sharp_Note_Token, A_Sharp_Note_Token,
)


NOTE_CLASSES = {
    # Flats.
    Pitch.CF: B_Note_Token, Pitch.DF: C_Sharp_Note_Token, Pitch.EF: D_Sharp_Note_Token,
    Pitch.FF: E_Note_Token, Pitch.GF: F_Sharp_Note_Token, Pitch.AF: G_Sharp_Note_Token,
    Pitch.BF: A_Sharp_Note_Token,

    # Naturals.
    Pitch.C: C_Note_Token, Pitch.D: D_Note_Token, Pitch.E: E_Note_Token,
    Pitch.F: F_Note_Token, Pitch.G: G_Note_Token, Pitch.A: A_Note_Token,
    Pitch.B: B_Note_Token,

    # Sharps.
    Pitch.CS: C_Sharp_Note_Token, Pitch.DS: D_Sharp_Note_Token,
    Pitch.ES: F_Note_Token, Pitch.FS: F_Sharp_Note_Token,
    Pitch.GS: G_Sharp_Note_Token, Pitch.AS: A_Sharp_Note_Token,
    Pitch.BS: C_Note_Token
}


class Symphony_Parser:
    """Parses Symphony source files into a matrix of tokens."""

    def __init__(self):
        self.default_octave = 3
        self.default_duration = 500
        self.default_velocity = 100
        self.force_octave = None
        self.force_duration = None
        self.force_velocity = None

    def parse_file(self, file_path: str) -> List[List[Base_Token]]:
        with open(file_path, 'r') as f:
            lines = f.readlines()

        matrix = []
        for line in lines:
            raw_strip = line.strip()
            if raw_strip.startswith('//'):
                # Skip full-line comments.
                continue

            clean_line = line.split('//')[0].strip()
            if not clean_line:
                # Empty lines translate to empty tokens.
                # No instructions, but affects timing, since each row is one beat.
                matrix.append([Empty_Token()])
                continue

            # Label line.
            if clean_line.startswith(':') and clean_line.endswith(':'):
                label_name = clean_line.strip(':')
                matrix.append([Label_Token(label_name)])
                continue

            # This regex finds all [macro instructions] OR notes/segments separated by semicolons.
            # It captures anything inside [] OR anything between start/semicolon/end.
            segments = re.findall(r'\[[^\]]+\]|[^;]+', clean_line)
            print(f"Parsing line: {clean_line}, Segments: {segments}")

            line_tokens = []
            for segment in segments:
                seg_strip = segment.strip()
                if not seg_strip:
                    continue
                token = self._parse_single_instruction(seg_strip)
                if token is not None:
                    line_tokens.append(token)

            if line_tokens:
                matrix.append(line_tokens)

        return matrix

    def _parse_single_instruction(self, text: str) -> Union[Base_Token, None]:
        """Parses a single block, distinguishing between [macros] and notes."""
        text = text.strip()

        # --- 1. Handle Macros (Surrounded By []) ---
        if text.startswith('[') and text.endswith(']'):
            # Extract content inside brackets.
            content = text[1:-1].strip()
            parts = content.split()
            if not parts:
                return None

            head = parts[0].lower()

            if head == "start":
                return Start_Token()
            if head == "end":
                return End_Token()
            if head == "wait":
                return Wait_Token(int(parts[1]))
            if head == "set-bpm":
                return Set_BPM_Token(int(parts[1]))
            if head == "wait-beat":
                return Wait_Beat_Token(int(parts[1]))
            if head == "set-instrument":
                return Set_Instrument_Token(int(parts[1]))

            if head == "set-default-octave":
                self.default_octave = int(parts[1])
                return Set_Default_Octave_Token(self.default_octave)
            if head == "set-default-duration":
                self.default_duration = int(parts[1])
                return Set_Default_Duration_Token(self.default_duration)
            if head == "set-default-velocity":
                self.default_velocity = int(parts[1])
                return Set_Default_Velocity_Token(self.default_velocity)

            if head == "force-octave":
                enable = parts[1].lower() == 'on'
                if enable:
                    self.force_octave = int(parts[2])
                else:
                    self.force_octave = None
                return Force_Octave_Token(enable, self.force_octave)
            if head == "force-duration":
                enable = parts[1].lower() == 'on'
                if enable:
                    self.force_duration = int(parts[2])
                else:
                    self.force_duration = None
                return Force_Duration_Token(enable, self.force_duration)
            if head == "force-velocity":
                enable = parts[1].lower() == 'on'
                if enable:
                    self.force_velocity = int(parts[2])
                else:
                    self.force_velocity = None
                return Force_Velocity_Token(enable, self.force_velocity)

            raise ValueError(f"Unknown macro instruction: {head}")

        # --- 2. Handle Notes (No Brackets) ---
        parts = text.split()
        if not parts:
            return None

        head = parts[0].lower()
        mute = '!' in head
        ignore = '_' in head
        note_core = head.replace('!', '').replace('_', '')

        note_match = re.match(r"([a-g]#?)(\d)?", note_core)
        if not note_match:
            raise ValueError(
                f"Invalid syntax: '{text}'. Notes must follow pitch format or Macros must be in [].")

        pitch_str = note_match.group(1).upper().replace("#", "S")
        pitch = Pitch[pitch_str]
        octave = int(note_match.group(2)) if note_match.group(
            2) else self.default_octave

        # Note parameters (vX, dX, :target:).
        velocity = self.default_velocity
        duration = self.default_duration
        target_label = "default"

        for p in parts[1:]:
            p_lower = p.lower()
            if p_lower.startswith('v'):
                velocity = int(p_lower[1:])
            elif p_lower.startswith('d'):
                duration = int(p_lower[1:])
            elif p_lower.startswith(':') and p_lower.endswith(':'):
                target_label = p.strip(':')

        if self.force_octave is not None:
            octave = self.force_octave
        if self.force_duration is not None:
            duration = self.force_duration
        if self.force_velocity is not None:
            velocity = self.force_velocity

        config = Base_Note_Token_Config(
            octave, duration, velocity, ignore, mute)

        # Special case for A note to handle target label.
        # (A is the jump instruction).
        if pitch == Pitch.A:
            return A_Note_Token(config, target_label)

        return NOTE_CLASSES[pitch](config)
