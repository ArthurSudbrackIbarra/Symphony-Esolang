import re
import copy
from typing import List, Union, Dict, Any, Optional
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
    With_Token,
)


class Symphony_Parser:
    """Parses Symphony source files into a matrix of tokens."""

    def __init__(self):
        pass

    def parse_file(self, file_path: str) -> List[List[Base_Token]]:
        """Reads a file and parses it into a matrix of tokens line by line."""
        with open(file_path, "r") as f:
            lines = f.readlines()

        matrix: List[List[Base_Token]] = []

        # Stores defined sections: name -> list of list of tokens (rows).
        sections: Dict[str, List[List[Base_Token]]] = {}

        # State management for sections and merging.
        # we track if we are currently recording a section.
        recording_section_name: Optional[str] = None
        current_section_buffer: List[List[Base_Token]] = []

        # We track active merges that need to be applied to subsequent lines.
        # structure: {'name': str, 'row_idx': int, 'mode': str, 'remaining_loops': int}.
        active_merges: List[Dict[str, Any]] = []

        for line in lines:
            clean_line = line.split("//")[0].strip()

            # Handle empty sections like "section my-section {}".
            if re.match(r"section\s+\w+\s+\{\s*\}", clean_line):
                section_name = clean_line.split()[1]
                # Add an empty section.
                sections[section_name] = []
                continue

            # Check for Section Definition Start: "section name {".
            if clean_line.startswith("section ") and clean_line.endswith("{"):
                parts = clean_line.split()
                if len(parts) >= 2:
                    recording_section_name = parts[1]
                    current_section_buffer = []
                    continue

            # Check for Section Definition End: "}".
            # This is sufficient because only section definitions use "}" on a line by itself, and nested sections are not supported.
            if clean_line == "}" and recording_section_name is not None:
                sections[recording_section_name] = current_section_buffer
                recording_section_name = None
                current_section_buffer = []
                continue

            # Parse the line into tokens.
            tokens = self.parse_line(line)

            # If we are recording a section, we save the tokens and skip adding to main matrix.
            if recording_section_name is not None:
                # Even empty tokens are important for timing in sections.
                if tokens:
                    current_section_buffer.append(tokens)
                continue

            # If the line was purely whitespace/comments and we are not in a section,
            # parse_line returns [Empty_Token]. We keep it for the main matrix.
            if not tokens:
                continue

            # Apply Active Merges (Merging sections into the current line).
            # We iterate backwards to safely remove finished merges if needed,
            # though active_merges modifications usually happen after this block.
            # Actually, we just append section tokens to the current line's token list.
            tokens_to_add = []

            # Copy list to allow safe removal if needed.
            for merge in active_merges[:]:
                name = merge["name"]
                idx = merge["row_idx"]

                if name in sections and idx < len(sections[name]):
                    # Get the row from the section.
                    section_row = sections[name][idx]

                    # Deep copy tokens to avoid reference issues.
                    # We ignore empty tokens from sections to avoid clutter,
                    # unless the section line is ONLY empty (timing).
                    for t in section_row:
                        # Clone the token.
                        tokens_to_add.append(copy.deepcopy(t))

                    # Advance index.
                    merge["row_idx"] += 1

                    # Handle Loop / Completion.
                    if merge["row_idx"] >= len(sections[name]):
                        if merge["mode"] == "on":
                            # Loop forever.
                            merge["row_idx"] = 0
                        elif merge["mode"] == "count":
                            merge["remaining_loops"] -= 1
                            if merge["remaining_loops"] > 0:
                                # Loop again.
                                merge["row_idx"] = 0
                            else:
                                # Done.
                                active_merges.remove(merge)

            # Combine original tokens and merged tokens.
            tokens.extend(tokens_to_add)

            # Final filtering for empty tokens.
            # We identify if there is any token that represents actual content.
            # If so, we strip all Empty_Tokens from the line.
            has_real_content = any(not isinstance(t, Empty_Token) for t in tokens)
            if has_real_content:
                tokens = [t for t in tokens if not isinstance(t, Empty_Token)]

            # Scan for [with] instructions in the current line.
            # these instructions affect the NEXT lines, so we process them now
            # and remove them from the final matrix so the interpreter doesn't see them.
            final_tokens_for_row = []
            for token in tokens:
                if isinstance(token, With_Token):
                    # Handle "off" command.
                    if token.mode == "off":
                        # Remove any active merge with this name.
                        active_merges = [
                            m for m in active_merges if m["name"] != token.section_name
                        ]
                    else:
                        # Remove existing merge for this section if any (restart it).
                        active_merges = [
                            m for m in active_merges if m["name"] != token.section_name
                        ]

                        # Add new merge state.
                        new_merge = {
                            "name": token.section_name,
                            "row_idx": 0,
                            "mode": token.mode,
                            "remaining_loops": token.count,
                        }
                        active_merges.append(new_merge)
                else:
                    final_tokens_for_row.append(token)

            if final_tokens_for_row:
                matrix.append(final_tokens_for_row)

        # --- POST-PERFORMANCE DRAIN ---
        # Only keep merges that have a specific count. 'on' mode stops with the file.
        active_merges = [m for m in active_merges if m["mode"] == "count"]

        while active_merges:
            # We create a virtual row starting with an Empty_Token (the "main track" rest).
            virtual_row = [Empty_Token()]
            tokens_to_add = []

            for merge in active_merges[:]:
                name = merge["name"]
                idx = merge["row_idx"]

                if name in sections and idx < len(sections[name]):
                    section_row = sections[name][idx]
                    for t in section_row:
                        tokens_to_add.append(copy.deepcopy(t))
                    
                    merge["row_idx"] += 1

                    # Handle loop completion for the drain.
                    if merge["row_idx"] >= len(sections[name]):
                        merge["remaining_loops"] -= 1
                        if merge["remaining_loops"] > 0:
                            merge["row_idx"] = 0
                        else:
                            active_merges.remove(merge)

            virtual_row.extend(tokens_to_add)
            
            # Clean up the virtual row (remove Empty_Token if we added actual notes).
            has_real_content = any(not isinstance(t, Empty_Token) for t in virtual_row)
            if has_real_content:
                virtual_row = [t for t in virtual_row if not isinstance(t, Empty_Token)]
            
            matrix.append(virtual_row)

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

            # --- With Macro (Merge) ---

            if head == "with":
                # Syntax: [with name], [with name 5], [with name on], [with name off].
                if len(parts) < 2:
                    raise ValueError("'with' macro requires a section name.")

                section_name = parts[1]
                # Default mode is count with a value of 1.
                mode = "count"
                count = 1

                if len(parts) > 2:
                    arg = parts[2].lower()
                    if arg == "on":
                        mode = "on"
                        count = 0
                    elif arg == "off":
                        mode = "off"
                        count = 0
                    elif arg.isdigit():
                        mode = "count"
                        count = int(arg)
                    else:
                        raise ValueError(f"Unknown with mode: {arg}")

                return With_Token(section_name, mode, count)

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
                if parts[1].lower() == "off":
                    enable = False
                    octave = None
                else:
                    enable = True
                    if parts[1].isdigit():
                        octave = int(parts[1])
                    else:
                        raise ValueError("force-octave requires a number or 'off'")
                return Force_Octave_Token(enable, octave)

            if head == "force-duration":
                if parts[1].lower() == "off":
                    enable = False
                    duration_ms = None
                else:
                    enable = True
                    if parts[1].isdigit():
                        duration_ms = int(parts[1])
                    else:
                        raise ValueError("force-duration requires a number or 'off'")
                return Force_Duration_Token(enable, duration_ms)

            if head == "force-velocity":
                if parts[1].lower() == "off":
                    enable = False
                    velocity = None
                else:
                    enable = True
                    if parts[1].isdigit():
                        velocity = int(parts[1])
                    else:
                        raise ValueError("force-velocity requires a number or 'off'")
                return Force_Velocity_Token(enable, velocity)

            if head == "force-instrument":
                if parts[1].lower() == "off":
                    enable = False
                    instrument_id = None
                else:
                    enable = True
                    if parts[1].isdigit():
                        instrument_id = int(parts[1])
                    else:
                        raise ValueError("force-instrument requires a number or 'off'")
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
