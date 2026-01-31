import re
import os
from typing import List, Union, Dict, Tuple, Set
from engine.constants import (
    SYMPHONY_LIB_NAMES,
    SYMPHONY_LIBS_DIR,
    SYMPHONY_FILE_EXTENSION,
    SYMPHONY_FILE_EXTENSION_SHORT,
    NOTE_CLASSES_BY_PITCH,
    INTERPRETER_MAIN_SECTION_NAME,
)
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
    Call_Token,
    Exit_Token,
)


class Symphony_Parser:
    """Parses Symphony source files into a matrix of tokens."""

    def __init__(self):
        pass

    def parse_file(
        self, file_path: str
    ) -> Tuple[List[List[Base_Token]], Dict[str, List[List[Base_Token]]]]:
        """
        Entry point. Resolves the entire file structure (including imports)
        recursively, then tokenizes the final result.

        Returns:
            - score_matrix: List of lines, each line is a list of Base_Tokens.
            - sections_tokens: Dict mapping section names to their token matrices.
        """
        # We use a set to track visited paths for cyclic dependency detection.
        # We resolve the absolute path to ensure uniqueness.
        abs_path = os.path.abspath(file_path)

        # --- STEP 1: RECURSIVE STRUCTURE PARSING ---
        # This returns the raw main lines of the entry file, and a dictionary
        # of all sections (local + imported) that are fully "baked" (strings processed).
        main_lines, all_baked_sections = self._parse_source_structure(abs_path, set())

        # --- STEP 2: RESOLVE MAIN TRACK ---
        # Now we apply the library to the main track of the entry file.

        # Inject sections into main track.
        main_lines = self._resolve_section_injections(
            main_lines, all_baked_sections, abs_path
        )

        # Apply overlays to main track.
        main_lines = self._apply_overlays(main_lines, all_baked_sections, abs_path)

        # --- STEP 3: SANITIZATION  ---
        sanitized_lines = []
        for line in main_lines:
            parts = [part.strip() for part in line.split(";") if part.strip()]
            if parts:
                sanitized_line = "; ".join(parts)
                sanitized_lines.append(sanitized_line)
            elif not line.strip():
                sanitized_lines.append("")

        # --- STEP 4: SCORE TOKENIZATION ---
        score_matrix: List[List[Base_Token]] = []
        main_labels = set()

        for line in sanitized_lines:
            tokens = self.parse_line(line)
            if tokens:
                for t in tokens:
                    if isinstance(t, Label_Token):
                        if t.label_name in main_labels:
                            self._raise_error(
                                f"Duplicate label: ':{t.label_name}:' redefined in main score.",
                            )
                        main_labels.add(t.label_name)
                score_matrix.append(tokens)

        # Ensure at least one [start] macro exists in the main score.
        if not any(isinstance(t, Start_Token) for line in score_matrix for t in line):
            self._raise_error("No [start] macro found in main score.")

        # --- STEP 5: SECTION TOKENIZATION ---
        final_sections_tokens: Dict[str, List[List[Base_Token]]] = {}

        for section_name, section_lines in all_baked_sections.items():
            section_token_matrix: List[List[Base_Token]] = []
            section_labels = set()

            for line in section_lines:
                tokens = self.parse_line(line, section_name)
                if tokens:
                    for t in tokens:
                        if isinstance(t, Label_Token):
                            if t.label_name in section_labels:
                                self._raise_error(
                                    f"Duplicate label: ':{t.label_name}:'.",
                                    section_name,
                                )
                            section_labels.add(t.label_name)
                    section_token_matrix.append(tokens)
            final_sections_tokens[section_name] = section_token_matrix

        # --- STEP 6: SEPARATE CALL TOKENS ---
        score_matrix = self._separate_call_tokens(score_matrix)
        for section_name in final_sections_tokens.keys():
            final_sections_tokens[section_name] = self._separate_call_tokens(
                final_sections_tokens[section_name]
            )

        return score_matrix, final_sections_tokens

    def _parse_source_structure(
        self, file_path: str, visited_paths: Set[str]
    ) -> Tuple[List[str], Dict[str, List[str]]]:
        """
        Recursively reads files, resolves imports, and builds the section library.
        """
        abs_path = os.path.abspath(file_path)

        # Check for cyclic dependencies.
        if abs_path in visited_paths:
            self._raise_error(
                f"Cyclic dependency detected. '{file_path}' is already being processed."
            )

        visited_paths.add(abs_path)

        if not os.path.exists(abs_path):
            self._raise_error(f"File not found: '{file_path}'")

        with open(abs_path, "r") as f:
            lines = f.readlines()

        # Handle imports and retrieve sections from external files.
        # This removes import lines from the list and returns the dictionary of sections.
        remaining_lines, imported_sections = self._handle_imports(
            lines, abs_path, visited_paths
        )

        # Expand empty lines macros on the local content.
        expanded_lines = self._expand_empty_lines_macro(remaining_lines, abs_path)

        # Extract local sections from the main track.
        main_track_lines, local_sections = self._extract_sections(
            expanded_lines, abs_path
        )

        # Merge local sections into the imported sections.
        # We allow local sections to override imported ones with the same name.
        combined_sections = imported_sections.copy()
        combined_sections.update(local_sections)

        # Validate that the reserved main section name is not used.
        if INTERPRETER_MAIN_SECTION_NAME in combined_sections:
            self._raise_error(
                f"Section name '{INTERPRETER_MAIN_SECTION_NAME}' is reserved and cannot be used, in file '{file_path}'."
            )

        # Bake the sections to resolve injections and overlays.
        final_baked_sections = {}
        for section_name in list(combined_sections.keys()):
            raw_content = combined_sections[section_name]
            baked_content = self._resolve_section_injections(
                raw_content, combined_sections, abs_path
            )
            baked_content = self._apply_overlays(
                baked_content, combined_sections, abs_path
            )
            final_baked_sections[section_name] = baked_content

        visited_paths.remove(abs_path)

        return main_track_lines, final_baked_sections

    def _resolve_import_path(
        self, base_dir: str, rel_path: str, requester_path: str
    ) -> str:
        """
        Resolves the absolute path of an import relative to the base directory.
        Checks for exact matches first, then tries default Symphony extensions.

        Points to internal libs if a reserved name is used.
        """

        # Check for reserved library names.
        if rel_path in SYMPHONY_LIB_NAMES:
            candidate_lib_path = os.path.join(
                SYMPHONY_LIBS_DIR, f"{rel_path}{SYMPHONY_FILE_EXTENSION}"
            )
            if os.path.exists(candidate_lib_path) and os.path.isfile(
                candidate_lib_path
            ):
                return candidate_lib_path
            else:
                self._raise_error(
                    f"Import Error: Library '{rel_path}' not found in internal libs (referenced by '{requester_path}')."
                )

        resolved_path = None
        candidate_exact = os.path.join(base_dir, rel_path)

        # Check if the exact path provided exists.
        if os.path.exists(candidate_exact) and os.path.isfile(candidate_exact):
            resolved_path = candidate_exact

        # If not found and no extension was provided, try the default extensions.
        elif not os.path.splitext(rel_path)[1]:
            for ext in [SYMPHONY_FILE_EXTENSION, SYMPHONY_FILE_EXTENSION_SHORT]:
                candidate = os.path.join(base_dir, f"{rel_path}{ext}")
                if os.path.exists(candidate) and os.path.isfile(candidate):
                    resolved_path = candidate
                    break

        # If we couldn't find the file at all, raise the existence error.
        if not resolved_path:
            self._raise_error(
                f"Import Error: File '{rel_path}' not found (referenced by '{requester_path}')."
            )

        # Validate that the resolved file has a permitted extension.
        _, ext = os.path.splitext(resolved_path)
        if ext not in [SYMPHONY_FILE_EXTENSION, SYMPHONY_FILE_EXTENSION_SHORT]:
            self._raise_error(
                f"Import Error: File '{os.path.basename(resolved_path)}' has an invalid extension '{ext}'. "
                f"Only {SYMPHONY_FILE_EXTENSION} and {SYMPHONY_FILE_EXTENSION_SHORT} are supported (referenced by '{requester_path}')."
            )

        return resolved_path

    def _handle_imports(
        self, lines: List[str], current_file_path: str, visited_paths: Set[str]
    ) -> Tuple[List[str], Dict[str, List[str]]]:
        """
        Parses import statements at the beginning of the file.
        Supports multi-line imports and specific section filtering.
        """
        imported_sections_total: Dict[str, List[str]] = {}
        cleaned_lines = []
        base_dir = os.path.dirname(current_file_path)

        # State tracking for multi-line parsing.
        imports_finished = False
        import_buffer = ""
        in_import_block = False

        for line in lines:
            clean_line = line.split("//", 1)[0].strip()

            # Skip strictly empty lines (or lines that are just comments).
            if not clean_line:
                # If we are inside an import block, we ignore the empty line.
                # If we are done with imports, we preserve the line for the main parser.
                if imports_finished and not in_import_block:
                    cleaned_lines.append(line)
                continue

            # Check if we are starting or continuing an import.
            is_start_of_import = clean_line.startswith("import")

            if is_start_of_import or in_import_block:
                if imports_finished:
                    self._raise_error(
                        f"Imports must be defined at the top of the file, but an import was found after code had already started in '{current_file_path}'."
                    )

                # Accumulate the line into the buffer.
                import_buffer += " " + clean_line

                # Check for the start of a block.
                if "{" in clean_line:
                    in_import_block = True

                # Check for the end of a block.
                if "}" in clean_line:
                    in_import_block = False

                # If we are still inside a block, continue to the next line.
                if in_import_block:
                    continue

                # Parse the complete import statement from the buffer.
                # Regex matches: import "path" OR import "path" { content }
                match = re.search(
                    r'import\s+"([^"]+)"(?:\s*\{\s*([^}]+)\s*\})?', import_buffer
                )

                if not match:
                    self._raise_error(
                        f"Invalid import syntax detected in '{current_file_path}'. Verify the path is quoted and braces are balanced."
                    )

                rel_path = match.group(1)
                specific_sections_str = match.group(2)

                target_path = self._resolve_import_path(
                    base_dir, rel_path, current_file_path
                )

                # Recursively parse the target file.
                _, sections_from_target = self._parse_source_structure(
                    target_path, visited_paths
                )

                # Filter specific sections or import all.
                if specific_sections_str:
                    requested_names = [
                        s.strip() for s in specific_sections_str.split(",") if s.strip()
                    ]
                    for name in requested_names:
                        if name not in sections_from_target:
                            self._raise_error(
                                f"Import Error: Section '{name}' not found in '{rel_path}' (referenced by '{current_file_path}')."
                            )
                        imported_sections_total[name] = sections_from_target[name]
                else:
                    imported_sections_total.update(sections_from_target)

                # Reset buffer for the next import.
                import_buffer = ""
                continue

            # Found the first non-import line.
            imports_finished = True
            cleaned_lines.append(line)

        # Ensure we didn't end the file inside an open import block.
        if in_import_block:
            self._raise_error(
                f"An import block was left open (missing '}}') at the end of '{current_file_path}'."
            )

        return cleaned_lines, imported_sections_total

    # =========================================================================
    # ERROR HANDLING HELPERS
    # =========================================================================

    def _raise_error(
        self,
        message: str,
        section_name: Union[str, None] = None,
        line_idx: Union[int, None] = None,
        file_path: Union[str, None] = None,
    ):
        """
        Constructs and raises a SyntaxError with detailed contextual information.
        The error message includes the file path, section, and line number where available.
        """
        context_parts = []

        if file_path:
            context_parts.append(f"File '{file_path}'")
        if section_name:
            context_parts.append(f"Section '{section_name}'")
        if line_idx is not None:
            context_parts.append(f"Line {line_idx + 1}")

        if context_parts:
            prefix = ", ".join(context_parts) + ": "
        else:
            prefix = ""

        raise SyntaxError(f"{prefix}{message}")

    def _validate_positive_integer(
        self,
        value: str,
        instruction_name: str,
        section_name: Union[str, None] = None,
        line_idx: Union[int, None] = None,
        file_path: Union[str, None] = None,
    ):
        """Helper to validate if a string is a positive integer."""
        if not value.isdigit() or int(value) <= 0:
            self._raise_error(
                f"{instruction_name} expects a positive integer, got '{value}'.",
                section_name,
                line_idx,
                file_path,
            )

    def _validate_non_negative_integer(
        self,
        value: str,
        instruction_name: str,
        section_name: Union[str, None] = None,
        line_idx: Union[int, None] = None,
        file_path: Union[str, None] = None,
    ):
        """Helper to validate if a string is a non-negative integer."""
        if not value.isdigit() or int(value) < 0:
            self._raise_error(
                f"{instruction_name} expects a non-negative integer, got '{value}'.",
                section_name,
                line_idx,
                file_path,
            )

    def _validate_range_integer(
        self,
        value: str,
        min_value: int,
        max_value: int,
        instruction_name: str,
        section_name: Union[str, None] = None,
        line_idx: Union[int, None] = None,
        file_path: Union[str, None] = None,
    ):
        """Helper to validate if a string is an integer within a specific range."""
        if not value.isdigit() or (int(value) < min_value or int(value) > max_value):
            self._raise_error(
                f"{instruction_name} expects an integer between {min_value} and {max_value}, got '{value}'.",
                section_name,
                line_idx,
                file_path,
            )

    # =========================================================================
    # PRE-PROCESSING HELPERS
    # =========================================================================

    def _expand_empty_lines_macro(self, lines: List[str], file_path: str) -> List[str]:
        """
        Scans for (empty-lines N). If found (and not commented out), it effectively
        replaces that line (and subsequent virtual lines) with N empty strings.
        """
        new_lines = []

        for line in lines:
            # Remove comments.
            content = line.split("//", 1)[0].strip()

            # Skip truly empty lines.
            if not content:
                new_lines.append(line)
                continue

            # If empty-lines appears anywhere, it must be valid and alone.
            if "empty-lines" in content.lower():
                match = re.fullmatch(
                    r"\(empty-lines\s+([^)]+)\);*", content, re.IGNORECASE
                )
                if not match:
                    self._raise_error(
                        f"'(empty-lines N)' macro must be the only instruction on the line.",
                        file_path=file_path,
                    )

                arg = match.group(1).strip()

                # Validate integer.
                if not arg.isdigit() or int(arg) <= 0:
                    self._raise_error(
                        f"(empty-lines) argument must be a positive integer, got '{arg}'.",
                        file_path=file_path,
                    )

                count = int(arg)
                new_lines.extend([""] * count)
                continue

            # Normal line.
            new_lines.append(line)

        return new_lines

    def _extract_sections(
        self, lines: List[str], file_path: str
    ) -> Tuple[List[str], Dict[str, List[str]]]:
        """
        Extracts 'section name { ... }' blocks.
        Returns the modified lines (without sections) and a dictionary of section content.
        Empty lines inside sections are PRESERVED as they are crucial for timing.

        Raises error for nested sections or unclosed sections.
        """
        cleaned_lines = []
        sections: Dict[str, List[str]] = {}

        recording_section_name = None
        current_section_buffer = []

        for line in lines:
            # We strip whitespace for logic checks but need to be careful with empty lines.
            clean_line = line.split("//", 1)[0].strip()

            # 1. Check for Section Start: "section name {".
            start_match = re.match(r"section\s+(\w+)\s*\{", clean_line)

            if start_match:
                # Error if we are already inside a section.
                if recording_section_name is not None:
                    self._raise_error(
                        f"Found nested section '{start_match.group(1)}' inside '{recording_section_name}'. "
                        f"Nesting is not supported.",
                        file_path=file_path,
                    )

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

        # If the loop ends and we are still recording, the user forgot a '}'.
        if recording_section_name is not None:
            self._raise_error(
                f"Section '{recording_section_name}' was never closed, missing '}}'.",
                file_path=file_path,
            )

        return cleaned_lines, sections

    def _resolve_section_injections(
        self, lines: List[str], sections: Dict[str, List[str]], file_path: str
    ) -> List[str]:
        """
        Scans for (inject section_name count). Replaces the line containing the macro
        with the full contents of that section, optionally repeated *count* times.
        Defaults to 1 if count is not provided.
        """
        final_lines = []
        for line in lines:
            # Remove comments.
            content = line.split("//", 1)[0].strip()

            # Skip truly empty lines.
            if not content:
                final_lines.append(line)
                continue

            # If inject appears anywhere, it must be valid and alone.
            if "inject" in content.lower():
                # Regex captures: 1 = SectionName, 2 = (Optional) Count.
                match = re.fullmatch(
                    r"\(inject\s+([^\s()]+)(?:\s+([^\s()]+))?\);*",
                    content,
                    re.IGNORECASE,
                )
                if not match:
                    self._raise_error(
                        "(inject) macros must be placed alone on their own line.",
                        file_path=file_path,
                    )

                section_name = match.group(1)
                count_arg = match.group(2)

                # Validate Section Existence
                if section_name not in sections:
                    self._raise_error(
                        f"Section '{section_name}' not defined for (inject).",
                        file_path=file_path,
                    )

                # Determine Repetition Count
                repeat_count = 1
                if count_arg:
                    self._validate_positive_integer(
                        count_arg,
                        "(inject) count",
                        file_path=file_path,
                    )
                    repeat_count = int(count_arg)

                # Inject section contents repeated N times.
                injected_content = sections[section_name] * repeat_count
                final_lines.extend(injected_content)
                continue

            # Normal line.
            final_lines.append(line)

        return final_lines

    def _apply_overlays(
        self, lines: List[str], sections: Dict[str, List[str]], file_path: str
    ) -> List[str]:
        """
        Iterates through the main lines. Handles (overlay) instructions to update active overlays.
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

            # --- 1. Detect and Process (overlay) Instructions ---
            # Finds all (overlay ...) tags in the executable content part.
            # Captures: group(1)=name, group(2)=arg (optional).
            overlay_matches = re.findall(
                r"\(overlay\s+([^\s()]+)(?:\s+([^\s()]+))?\)",
                content_part,
                re.IGNORECASE,
            )

            processed_content = content_part
            pending_merges_updates = []

            for section_name, mode_arg in overlay_matches:
                # Check if section exists.
                if section_name not in sections:
                    self._raise_error(
                        f"Cannot overlay section '{section_name}': Section not defined.",
                        file_path=file_path,
                    )

                # Determine mode and count.
                mode = "count"
                count = 1

                if not mode_arg:
                    # Default: (overlay name) -> play once.
                    pass
                elif mode_arg.lower() == "on":
                    mode = "on"
                    count = 0
                elif mode_arg.lower() == "off":
                    mode = "off"
                    count = 0
                elif mode_arg.isdigit():
                    # Must be a positive integer if not 'on'/'off'.
                    self._validate_positive_integer(
                        mode_arg,
                        "(overlay) count",
                        file_path=file_path,
                    )
                    mode = "count"
                    count = int(mode_arg)
                else:
                    self._raise_error(
                        f"Invalid (overlay) argument '{mode_arg}'. Must be 'on', 'off', or a positive integer.",
                        file_path=file_path,
                    )

                pending_merges_updates.append(
                    {"name": section_name, "mode": mode, "count": count}
                )

                # Remove the tag AND any immediately following semicolon.
                # Pattern: (overlay name arg) followed optionally by whitespace then optionally a semicolon.
                pattern_str = (
                    re.escape(f"(overlay {section_name}")
                    + r"(?:\s+"
                    + re.escape(mode_arg or "")
                    + r")?\)\s*;?"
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

                    # Safety check, though validation above ensures name exists in sections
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

            # --- 4. Update Active Merges for Next Line ---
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

    def _separate_call_tokens(
        self, tokens: List[List[Base_Token]]
    ) -> List[List[Base_Token]]:
        """
        Separates each Call_Token into its own line for easier runtime processing.

        Given a matrix of tokens (where each inner list represents a line of tokens),
        this method ensures that every Call_Token appears on its own line. All other
        tokens are grouped together in lines as they originally appeared, except that
        any Call_Token is split out into a separate line.

        Example:
            Input:  [[Note, Note, Call_Token, Note, Call_Token]]
            Output: [[Note, Note], [Call_Token], [Note], [Call_Token]]

        This allows users to write multiple calls on the same line in source code,
        but internally, calls are separated for consistent and predictable execution.
        """
        separated_tokens: List[List[Base_Token]] = []

        for line in tokens:
            current_line: List[Base_Token] = []
            for token in line:
                if isinstance(token, Call_Token):
                    if current_line:
                        separated_tokens.append(current_line)
                        current_line = []
                    separated_tokens.append([token])
                else:
                    current_line.append(token)
            if current_line:
                separated_tokens.append(current_line)

        return separated_tokens

    # =========================================================================
    # TOKENIZATION (Runtime Parsing)
    # =========================================================================

    def parse_line(
        self,
        line: str,
        section_name: Union[str, None] = None,
        line_idx: Union[int, None] = None,
        file_path: Union[str, None] = None,
    ) -> List[Base_Token]:
        """Parses a single line of text into a list of Base_Tokens."""
        clean_line = line.split("//", 1)[0].strip()

        # Empty lines translate to empty tokens (Rest).
        if not clean_line:
            return [Empty_Token()]

        # Label line.
        if clean_line.startswith(":") and clean_line.endswith(":"):
            label_name = clean_line.strip(":")
            if not label_name.isidentifier():
                self._raise_error(
                    f"Invalid label name: ':{label_name}:'. Must be a valid identifier (alphanumeric and underscores, not starting with a digit).",
                    section_name,
                    line_idx,
                )
            return [Label_Token(label_name)]

        # This regex finds all [macro instructions] OR notes/segments separated by semicolons.
        segments = re.findall(r"\[[^\]]+\]|[^;]+", clean_line)

        line_tokens = []
        for segment in segments:
            token = self.parse_single_instruction(
                segment, section_name, line_idx, file_path
            )
            if token is not None:
                line_tokens.append(token)

        return line_tokens

    def parse_single_instruction(
        self,
        text: str,
        section_name: Union[str, None] = None,
        line_idx: Union[int, None] = None,
        file_path: Union[str, None] = None,
    ) -> Union[Base_Token, None]:
        """Parses a single block."""
        text = text.strip()
        if not text:
            return None

        # --- 1. Handle Macros (Surrounded By []) ---
        if text.startswith("[") and text.endswith("]"):
            content = text[1:-1].strip()
            parts = content.split(" ")
            if not parts:
                return None

            head = parts[0].lower()

            # Note: 'overlay' and 'empty-lines' are handled in pre-processing and removed.

            if head == "start":
                if len(parts) > 1:
                    self._raise_error(
                        "[start] macro does not take any arguments.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                return Start_Token()
            if head == "end":
                if len(parts) > 1:
                    self._raise_error(
                        "[end] macro does not take any arguments.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                return End_Token()
            if head == "wait":
                self._validate_positive_integer(
                    parts[1], "[wait]", section_name, line_idx, file_path
                )
                return Wait_Token(int(parts[1]))
            if head == "set-bpm":
                if parts[1].lower() == "off":
                    bpm = None
                elif parts[1].isdigit() and int(parts[1]) > 0:
                    bpm = int(parts[1])
                else:
                    self._raise_error(
                        "[set-bpm] expects a positive integer or 'off'.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                return Set_BPM_Token(bpm)
            if head == "wait-beat":
                self._validate_positive_integer(
                    parts[1], "[wait-beat]", section_name, line_idx, file_path
                )
                return Wait_Beat_Token(int(parts[1]))
            if head == "set-default-octave":
                self._validate_range_integer(
                    parts[1],
                    -1,
                    9,
                    "[set-default-octave]",
                    section_name,
                    line_idx,
                    file_path,
                )
                return Set_Default_Octave_Token(int(parts[1]))
            if head == "set-default-duration":
                self._validate_non_negative_integer(
                    parts[1],
                    "[set-default-duration]",
                    section_name,
                    line_idx,
                    file_path,
                )
                return Set_Default_Duration_Token(int(parts[1]))
            if head == "set-default-velocity":
                self._validate_range_integer(
                    parts[1],
                    0,
                    127,
                    "[set-default-velocity]",
                    section_name,
                    line_idx,
                    file_path,
                )
                return Set_Default_Velocity_Token(int(parts[1]))
            if head == "set-default-instrument":
                self._validate_range_integer(
                    parts[1],
                    0,
                    127,
                    "[set-default-instrument]",
                    section_name,
                    line_idx,
                    file_path,
                )
                return Set_Default_Instrument_Token(int(parts[1]))
            if head == "set-resolution":
                self._validate_positive_integer(
                    parts[1], "[set-resolution]", section_name, line_idx, file_path
                )
                return Set_Resolution_Token(int(parts[1]))

            if head == "force-octave":
                if parts[1].lower() == "off":
                    enable = False
                    octave = None
                else:
                    enable = True
                    if parts[1].isdigit() and -1 <= int(parts[1]) <= 9:
                        octave = int(parts[1])
                    else:
                        self._raise_error(
                            "[force-octave] expects an integer between -1 and 9 or 'off'.",
                            section_name,
                            line_idx,
                            file_path,
                        )
                return Force_Octave_Token(enable, octave)

            if head == "force-duration":
                if parts[1].lower() == "off":
                    enable = False
                    duration_ms = None
                else:
                    enable = True
                    if parts[1].isdigit() and int(parts[1]) >= 0:
                        duration_ms = int(parts[1])
                    else:
                        self._raise_error(
                            "[force-duration] expects a non-negative integer or 'off'.",
                            section_name,
                            line_idx,
                            file_path,
                        )
                return Force_Duration_Token(enable, duration_ms)

            if head == "force-velocity":
                if parts[1].lower() == "off":
                    enable = False
                    velocity = None
                else:
                    enable = True
                    if parts[1].isdigit() and 0 <= int(parts[1]) <= 127:
                        velocity = int(parts[1])
                    else:
                        self._raise_error(
                            "[force-velocity] expects an integer between 0 and 127 or 'off'.",
                            section_name,
                            line_idx,
                            file_path,
                        )
                return Force_Velocity_Token(enable, velocity)

            if head == "force-instrument":
                if parts[1].lower() == "off":
                    enable = False
                    instrument_id = None
                else:
                    enable = True
                    if parts[1].isdigit() and 0 <= int(parts[1]) <= 127:
                        instrument_id = int(parts[1])
                    else:
                        self._raise_error(
                            "[force-instrument] expects an integer between 0 and 127 or 'off'.",
                            section_name,
                            line_idx,
                            file_path,
                        )
                return Force_Instrument_Token(enable, instrument_id)

            if head == "add-octave":
                self._validate_range_integer(
                    parts[1], -10, 10, "[add-octave]", section_name, line_idx, file_path
                )
                return Add_Octave_Token(int(parts[1]))
            if head == "add-duration":
                if not parts[1].lstrip("-").isdigit():
                    self._raise_error(
                        "[add-duration] expects an integer value.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                return Add_Duration_Token(int(parts[1]))
            if head == "add-velocity":
                self._validate_range_integer(
                    parts[1],
                    -127,
                    127,
                    "[add-velocity]",
                    section_name,
                    line_idx,
                    file_path,
                )
                return Add_Velocity_Token(int(parts[1]))

            if head == "call":
                section_name = parts[1]
                if not section_name:
                    self._raise_error(
                        "[call] expects a section name to call.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                repeat_count = 1
                if len(parts) > 2:
                    if parts[2].isdigit() and int(parts[2]) > 0:
                        repeat_count = int(parts[2])
                    else:
                        self._raise_error(
                            "[call] repeat count must be a positive integer.",
                            section_name,
                            line_idx,
                            file_path,
                        )
                return Call_Token(section_name, repeat_count)

            if head == "exit":
                if len(parts) > 1:
                    self._raise_error(
                        "[exit] macro does not take any arguments.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                return Exit_Token()

            self._raise_error(
                f"Unknown macro instruction '[{head}]'.",
                section_name,
                line_idx,
                file_path,
            )

        # --- 2. Handle Notes and Drums ---
        parts = text.split(" ")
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
                if not p_lower[1:].isdigit() or not (0 <= int(p_lower[1:]) <= 127):
                    self._raise_error(
                        f"Velocity must be between 0 and 127, got '{p_lower[1:]}'.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                velocity = int(p_lower[1:])
            elif p_lower.startswith("d"):
                if not p_lower[1:].isdigit() or int(p_lower[1:]) < 0:
                    self._raise_error(
                        f"Duration must be a non-negative integer, got '{p_lower[1:]}'.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                duration = int(p_lower[1:])
            elif p_lower.startswith("i"):
                if not p_lower[1:].isdigit() or not (0 <= int(p_lower[1:]) <= 127):
                    self._raise_error(
                        f"Instrument ID must be between 0 and 127, got '{p_lower[1:]}'.",
                        section_name,
                        line_idx,
                        file_path,
                    )
                instrument_id = int(p_lower[1:])
            elif p_lower.startswith(":") and p_lower.endswith(":"):
                target_label = p.strip(":")
                if not target_label.isidentifier():
                    self._raise_error(
                        f"Invalid target label name. Must be a valid identifier (alphanumeric and underscores, not starting with a digit).",
                        section_name,
                        line_idx,
                        file_path,
                    )

        # --- Handle Percussion Notes ---
        if note_core.startswith("p"):
            note_num_str = note_core.replace("p", "")
            if not note_num_str.isdigit() or not (35 <= int(note_num_str) <= 81):
                self._raise_error(
                    f"Percussion note number must be between 35 and 81, got '{note_num_str}'.",
                    section_name,
                    line_idx,
                    file_path,
                )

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

        # If not a macro/percussion/note by now, it's invalid.
        if not note_match:
            self._raise_error(
                f"Unrecognized instruction or invalid format: '{text}', please check your syntax.",
                section_name,
                line_idx,
                file_path,
            )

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

        # Handle A and A#/Bb notes that require a target label unless ignored.
        if pitch in (Pitch.A, Pitch.AS):
            if not target_label and not ignore:
                note_name = "A" if pitch == Pitch.A else "A#/Bb"
                self._raise_error(
                    f"{note_name} notes must have a target label specified with :label:.",
                    section_name,
                    line_idx,
                    file_path,
                )
            token_cls = A_Note_Token if pitch == Pitch.A else A_Sharp_Note_Token
            return token_cls(config, target_label)

        return NOTE_CLASSES_BY_PITCH[pitch](config)
