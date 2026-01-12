import re
from typing import List, Union
from engine.constants import NOTE_CLASSES_BY_PITCH
from engine.tokens import (
    Start_Token,
    End_Token,
    Wait_Token,
    Wait_Beat_Token,
    Set_BPM_Token,
    Set_Default_Octave_Token,
    Set_Default_Duration_Token,
    Set_Default_Velocity_Token,
    Set_Default_Instrument_Token,
    Set_Resolution_Token,
    Empty_Token,
    Label_Token,
    Base_Token,
    Base_Note_Token_Config,
    Pitch,
    Force_Duration_Token,
    Force_Velocity_Token,
    Force_Instrument_Token,
    Add_Velocity_Token,
    Add_Octave_Token,
    Add_Duration_Token,
    A_Note_Token,
    A_Sharp_Note_Token,
    Percussion_Token_Config,
    Percussion_Token,
    Force_Octave_Token,
)


class Symphony_Parser:
    """Parses Symphony source files into a matrix of tokens."""

    def __init__(self):
        pass

    def parse_file(self, file_path: str) -> List[List[Base_Token]]:
        """Reads a file and parses it into a matrix of tokens line by line."""
        with open(file_path, "r") as f:
            lines = f.readlines()

        matrix = []
        for line in lines:
            tokens = self.parse_line(line)
            if tokens:
                matrix.append(tokens)

        return matrix

    def parse_line(self, line: str) -> List[Base_Token]:
        """Parses a single line of text into a list of Base_Tokens."""
        # Handle the logic of empty lines (timing beats).
        clean_line = line.split("//")[0].strip()
        if not clean_line:
            # Empty lines translate to empty tokens.
            # No instructions, but affects timing, since each row is one beat.
            return [Empty_Token()]

        # Label line.
        if clean_line.startswith(":") and clean_line.endswith(":"):
            label_name = clean_line.strip(":")
            return [Label_Token(label_name)]

        # This regex finds all [macro instructions] OR notes/segments separated by semicolons.
        segments = re.findall(r"\[[^\]]+\]|[^;]+", clean_line)

        line_tokens = []
        for segment in segments:
            token = self.parse_single_instruction(segment)
            if token is not None:
                line_tokens.append(token)

        return line_tokens

    def parse_single_instruction(self, text: str) -> Union[Base_Token, None]:
        """Parses a single block, distinguishing between [macros], notes, and drums."""
        text = text.strip()
        if not text:
            return None

        # --- 1. Handle Macros (Surrounded By []) ---
        if text.startswith("[") and text.endswith("]"):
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
            if head == "set-default-octave":
                return Set_Default_Octave_Token(int(parts[1]))
            if head == "set-default-duration":
                return Set_Default_Duration_Token(int(parts[1]))
            if head == "set-default-velocity":
                return Set_Default_Velocity_Token(int(parts[1]))
            if head == "set-default-instrument":
                return Set_Default_Instrument_Token(int(parts[1]))
            if head == "set-resolution":
                return Set_Resolution_Token(int(parts[1]))

            if head == "force-octave":
                enable = parts[1].lower() == "on"
                octave = int(parts[2]) if enable else None
                return Force_Octave_Token(enable, octave)
            if head == "force-duration":
                enable = parts[1].lower() == "on"
                duration_ms = int(parts[2]) if enable else None
                return Force_Duration_Token(enable, duration_ms)
            if head == "force-velocity":
                enable = parts[1].lower() == "on"
                velocity = int(parts[2]) if enable else None
                return Force_Velocity_Token(enable, velocity)
            if head == "force-instrument":
                enable = parts[1].lower() == "on"
                instrument_id = int(parts[2]) if enable else None
                return Force_Instrument_Token(enable, instrument_id)

            if head == "add-octave":
                return Add_Octave_Token(int(parts[1]))
            if head == "add-duration":
                return Add_Duration_Token(int(parts[1]))
            if head == "add-velocity":
                return Add_Velocity_Token(int(parts[1]))

            raise ValueError(f"Unknown macro instruction: {head}")

        # --- 2. Handle Notes and Drums ---
        parts = text.split()
        if not parts:
            return None

        head = parts[0].lower()
        mute = "!" in head
        ignore = "_" in head
        note_core = head.replace("!", "").replace("_", "")

        # Common parameter extraction (vX, dX, iX, :target:).
        velocity = None
        duration = None
        instrument_id = None
        target_label = None

        for p in parts[1:]:
            p_lower = p.lower()
            if p_lower.startswith("v"):
                velocity = int(p_lower[1:])
            elif p_lower.startswith("d"):
                duration = int(p_lower[1:])
            elif p_lower.startswith("i"):
                instrument_id = int(p_lower[1:])
            elif p_lower.startswith(":") and p_lower.endswith(":"):
                target_label = p.strip(":")

        # --- Handle Percussion Notes ---
        
        if note_core.startswith("p"):
            # Extract number from "p36".
            note_num_str = note_core.replace("p", "")
            if not note_num_str.isdigit():
                raise ValueError(f"Invalid percussion note number: '{note_core}'")

            note_number = int(note_num_str)
            config = Percussion_Token_Config(
                note_number=note_number,
                velocity=velocity,
                duration_ms=duration,
                ignore_instruction=ignore,
                mute=mute,
            )
            return Percussion_Token(config)

        # --- Handle Melodic Notes ---
        
        note_match = re.match(r"([a-g])([#b])?(\d)?", note_core)

        if not note_match:
            raise ValueError(f"Invalid syntax: '{text}'")

        note_letter = note_match.group(1).upper()
        accidental = note_match.group(2)
        octave = int(note_match.group(3)) if note_match.group(3) else None

        if accidental == "#":
            pitch_str = f"{note_letter}S"
        elif accidental == "b":
            pitch_str = f"{note_letter}F"
        else:
            pitch_str = note_letter

        pitch = Pitch[pitch_str]
        config = Base_Note_Token_Config(
            octave=octave,
            velocity=velocity,
            duration_ms=duration,
            instrument_id=instrument_id,
            ignore_instruction=ignore,
            mute=mute,
        )

        if pitch == Pitch.A:
            return A_Note_Token(config, target_label)
        if pitch == Pitch.AS:
            return A_Sharp_Note_Token(config, target_label)

        return NOTE_CLASSES_BY_PITCH[pitch](config)
