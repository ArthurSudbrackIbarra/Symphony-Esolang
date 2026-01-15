import re
from typing import List, Union, Dict, Any, Tuple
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
        """
        Reads a file and parses it into a matrix of tokens.

        Process Flow:
        1. Read raw lines.
        2. Preprocess [empty-lines]: Expand macros into actual empty lines.
        3. Preprocess Sections: Extract and remove section definitions.
        4. Preprocess Overlays: Apply [overlay] instructions by merging section text into lines.
        5. Tokenize: Convert the final processed lines into executable tokens.
        """
        with open(file_path, "r") as f:
            lines = f.readlines()

        # --- PRE-PROCESS STEP 1: EXPAND EMPTY-LINES MACROS ---
        # This macro wipes the rest of the line and inserts N empty lines below it.
        lines = self._expand_empty_lines_macro(lines)

        # --- PRE-PROCESS STEP 2: EXTRACT SECTIONS ---
        # Extract section blocks into a dictionary and remove them from the main flow.
        lines, sections = self._extract_sections(lines)

        # --- PRE-PROCESS STEP 3: RESOLVE CALLS ---
        # This resolves [call section_name] by inserting the raw section lines
        # directly into the main line list at that position.
        lines = self._resolve_section_calls(lines, sections)

        # --- PRE-PROCESS STEP 4: APPLY OVERLAYS ([overlay]) ---
        # Apply the logic of [overlay] commands, merging section content into the main track.
        lines = self._apply_overlays(lines, sections)

        # Note: [overlay] and [empty-lines] macros are fully processed and removed at this point.
        # They are non-executable instructions that affect line structure only.
        # They are not tokenized into the final token stream and are not interpreted at runtime.

        # Clean up lines after preprocessing to remove redundant semicolons and extra whitespace.
        # For example, after macro expansion or overlay merging, lines like "note;; note" may appear.
        # This step ensures that only meaningful instructions remain, resulting in "note; note".
        sanitized_lines = []
        for line in lines:
            parts = [part.strip() for part in line.split(";") if part.strip()]
            sanitized_line = "; ".join(parts)
            sanitized_lines.append(sanitized_line)

        # ! Remove later...
        for idx, line in enumerate(sanitized_lines):
            print(f"{idx:03}: {line}")
        print("\n--- SECTIONS DEFINED ---")
        for name, content in sections.items():
            print(f"Section '{name}':")
            for cidx, cline in enumerate(content):
                print(f"  {cidx:03}: {cline}")

        # --- FINAL STEP: TOKENIZATION ---
        # Parse the "flattened" text into actual tokens.
        matrix: List[List[Base_Token]] = []
        for line in sanitized_lines:
            tokens = self.parse_line(line)
            # Add the row to the matrix if it contains tokens (even Empty_Token counts as a beat).
            if tokens:
                matrix.append(tokens)

        return matrix

    # =========================================================================
    # PRE-PROCESSING HELPERS
    # =========================================================================

    def _expand_empty_lines_macro(self, lines: List[str]) -> List[str]:
        """
        Scans for [empty-lines N]. If found (and not commented out), it effectively
        replaces that line (and subsequent virtual lines) with N empty strings.
        """
        new_lines = []
        for line in lines:
            # Separate content from comments to safely check for the macro.
            parts = line.split("//", 1)
            content = parts[0]

            # Regex to capture: [empty-lines 5]
            match = re.search(r"\[empty-lines\s+(\d+)\]", content, re.IGNORECASE)

            if match:
                count = int(match.group(1))
                # Generate N empty lines.
                for _ in range(count):
                    new_lines.append("")
            else:
                new_lines.append(line)

        return new_lines

    def _extract_sections(
        self, lines: List[str]
    ) -> Tuple[List[str], Dict[str, List[str]]]:
        """
        Extracts 'section name { ... }' blocks.
        Returns the modified lines (without sections) and a dictionary of section content.
        Empty lines inside sections are PRESERVED as they are crucial for timing.
        """
        cleaned_lines = []
        sections: Dict[str, List[str]] = {}

        recording_section_name = None
        current_section_buffer = []

        for line in lines:
            # We strip whitespace for logic checks but need to be careful with empty lines.
            clean_line = line.split("//")[0].strip()

            # 1. Check for Section Start: "section name {".
            start_match = re.match(r"section\s+(\w+)\s*\{", clean_line)

            if start_match:
                recording_section_name = start_match.group(1)
                current_section_buffer = []

                # Check if it's a one-liner: "section name { content }" (though usually multi-line).
                if clean_line.endswith("}") and "{" in clean_line:
                    # Capture content between { and }.
                    content_part = clean_line.split("{", 1)[1].rsplit("}", 1)[0].strip()
                    if content_part:
                        current_section_buffer.append(content_part)

                    # Store and reset.
                    sections[recording_section_name] = current_section_buffer
                    recording_section_name = None
                    current_section_buffer = []
                continue

            # 2. Check for Section End: "}"
            if clean_line == "}" and recording_section_name is not None:
                sections[recording_section_name] = current_section_buffer
                recording_section_name = None
                current_section_buffer = []
                continue

            # 3. Capture content or keep line
            if recording_section_name is not None:
                # We are inside a section.
                # We must preserve empty lines (timing) but we can strip strictly empty whitespace strings
                # to normalized empty strings for easier processing later.
                if not clean_line:
                    # It's a timing beat (empty line). We store an empty string.
                    current_section_buffer.append("")
                else:
                    # Store the instruction line.
                    current_section_buffer.append(clean_line)
            else:
                # We are in the main track. Keep this line.
                cleaned_lines.append(line)

        return cleaned_lines, sections

    def _resolve_section_calls(
        self, lines: List[str], sections: Dict[str, List[str]]
    ) -> List[str]:
        """
        Scans for [call section_name]. Replaces the line containing the macro
        with the full contents of that section.
        """
        final_lines = []
        for line in lines:
            # Separate content from comments to ensure we don't include commented macros.
            parts = line.split("//", 1)
            content = parts[0]

            # Match [call name]
            match = re.search(r"\[call\s+(\w+)\]", content, re.IGNORECASE)

            if match:
                section_name = match.group(1)
                if section_name in sections:
                    # Replace this line with all lines from the section.
                    for section_line in sections[section_name]:
                        final_lines.append(section_line)
                else:
                    raise ValueError(
                        f"Section '{section_name}' not defined for [call]."
                    )
            else:
                final_lines.append(line)

        return final_lines

    def _apply_overlays(
        self, lines: List[str], sections: Dict[str, List[str]]
    ) -> List[str]:
        """
        Iterates through the main lines. Handles [overlay] instructions to update active overlays.
        Merges section content into the main lines based on active overlays.
        """
        final_lines = []

        # State: List of dicts {'name': str, 'row_idx': int, 'mode': str, 'remaining': int}.
        active_merges = []

        for line in lines:
            # Separate content from comments so we don't parse commented instructions.
            line_parts = line.split("//", 1)
            content_part = line_parts[0]
            comment_part = line_parts[1] if len(line_parts) > 1 else ""

            # --- 1. Detect and Process [overlay] Instructions ---
            # Finds all [overlay ...] tags in the executable content part.
            overlay_matches = re.findall(
                r"\[overlay\s+([\w\d]+)(?:\s+([\w\d]+))?\]", content_part, re.IGNORECASE
            )

            processed_content = content_part
            pending_merges_updates = []

            for section_name, mode_arg in overlay_matches:
                # Determine mode.
                mode = "count"
                count = 1

                if not mode_arg:
                    pass
                elif mode_arg.lower() == "on":
                    mode = "on"
                    count = 0
                elif mode_arg.lower() == "off":
                    mode = "off"
                    count = 0
                elif mode_arg.isdigit():
                    mode = "count"
                    count = int(mode_arg)

                pending_merges_updates.append(
                    {"name": section_name, "mode": mode, "count": count}
                )

                # Remove the tag AND any immediately following semicolon.
                # Pattern: [overlay name arg] followed optionally by whitespace then optionally a semicolon.
                pattern_str = (
                    re.escape(f"[overlay {section_name}")
                    + r"(?:\s+"
                    + re.escape(mode_arg or "")
                    + r")?\]\s*;?"
                )
                processed_content = re.sub(
                    pattern_str, "", processed_content, count=1, flags=re.IGNORECASE
                )

            # --- 2. Apply Currently Active Overlays to this Line ---
            # We skip overlay logic only if it's a label definition.
            is_label = processed_content.strip().startswith(
                ":"
            ) and processed_content.strip().endswith(":")

            current_beat_additions = []

            if not is_label:
                for merge in active_merges[:]:
                    name = merge["name"]
                    idx = merge["row_idx"]

                    if name in sections and idx < len(sections[name]):
                        section_line = sections[name][idx]

                        # Only add if the section line actually has instructions.
                        # If it's empty, it just consumes a beat (which happens implicitly by moving to next row).
                        if section_line.strip():
                            current_beat_additions.append(section_line)

                        # Advance index.
                        merge["row_idx"] += 1

                        # Handle Looping / Expiry.
                        if merge["row_idx"] >= len(sections[name]):
                            if merge["mode"] == "on":
                                merge["row_idx"] = 0
                            elif merge["mode"] == "count":
                                merge["remaining"] -= 1
                                if merge["remaining"] > 0:
                                    merge["row_idx"] = 0
                                else:
                                    active_merges.remove(merge)

            # --- 3. Construct Final Line ---
            # Combine: Processed Main Content + Overlay Additions + Original Comments.

            final_content = processed_content.strip()

            if current_beat_additions:
                separator = "; " if final_content else ""
                final_content = (
                    final_content + separator + "; ".join(current_beat_additions)
                )

            # Reattach comment if it existed.
            if comment_part:
                final_line = f"{final_content} // {comment_part}"
            else:
                final_line = final_content

            final_lines.append(final_line)

            # --- 4. Update Active Merges for NEXT Line ---
            for update in pending_merges_updates:
                name = update["name"]
                mode = update["mode"]
                count = update["count"]

                if mode == "off":
                    active_merges = [m for m in active_merges if m["name"] != name]
                else:
                    # Remove existing (restart) and add new.
                    active_merges = [m for m in active_merges if m["name"] != name]
                    active_merges.append(
                        {"name": name, "row_idx": 0, "mode": mode, "remaining": count}
                    )

        # --- POST-PROCESSING DRAIN ---
        # If the main file ends, continue generating lines for remaining 'count' overlays.
        active_merges = [m for m in active_merges if m["mode"] == "count"]

        while active_merges:
            virtual_line_parts = []

            for merge in active_merges[:]:
                name = merge["name"]
                idx = merge["row_idx"]

                if name in sections and idx < len(sections[name]):
                    section_line = sections[name][idx]
                    if section_line.strip():
                        virtual_line_parts.append(section_line)

                    merge["row_idx"] += 1
                    if merge["row_idx"] >= len(sections[name]):
                        merge["remaining"] -= 1
                        if merge["remaining"] > 0:
                            merge["row_idx"] = 0
                        else:
                            active_merges.remove(merge)

            # We always add a line here (representing a beat), even if empty.
            final_lines.append("; ".join(virtual_line_parts))

        return final_lines

    # =========================================================================
    # TOKENIZATION (Runtime Parsing)
    # =========================================================================

    def parse_line(self, line: str) -> List[Base_Token]:
        """Parses a single line of text into a list of Base_Tokens."""
        clean_line = line.split("//")[0].strip()

        # Empty lines translate to empty tokens (Rest).
        if not clean_line:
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
        """Parses a single block."""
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

            # Note: 'overlay' and 'empty-lines' are handled in pre-processing and removed.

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
