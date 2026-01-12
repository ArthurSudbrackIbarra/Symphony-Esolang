import copy
from typing import List, Tuple
from engine.tokens import (
    Base_Token,
    Base_Note_Token,
    Percussion_Token,
    Label_Token,
    Empty_Token,
    Set_Default_Duration_Token,
    Set_Default_Velocity_Token,
    Force_Duration_Token,
    Force_Velocity_Token,
    A_Note_Token,
    A_Sharp_Note_Token,
)
from engine.constants import SHARP_FALLBACK_MAP

# List of macros that should be copied from logic to music
# because they affect how instructions are interpreted.
ALLOWED_MACROS = (
    Set_Default_Duration_Token,
    Set_Default_Velocity_Token,
    Force_Duration_Token,
    Force_Velocity_Token,
)


class Symphony_Merger:
    """
    Merges a Logic Score into a Musical Score.
    The Logic Score dictates the algorithmic instructions.
    The Musical Score dictates the timing and available note slots.
    """

    def merge(
        self, music_matrix: List[List[Base_Token]], logic_matrix: List[List[Base_Token]]
    ) -> List[List[Base_Token]]:
        # Preprocess: mark all music tokens to ignore instructions.
        # We only want to apply logic where explicitly matched.
        for row in music_matrix:
            for token in row:
                if hasattr(token, "ignore_instruction"):
                    token.ignore_instruction = True  # type: ignore

        # 1. Prepare the Output Matrix (Start with a deep copy of the music).
        output_matrix = copy.deepcopy(music_matrix)

        # 2. Flatten Logic Matrix into a Queue for sequential processing.
        logic_queue = []
        for row in logic_matrix:
            for token in row:
                if isinstance(token, Empty_Token):
                    continue
                # Filter: Logic notes marked as 'ignore' are skipped.
                if hasattr(token, "ignore_instruction") and token.ignore_instruction:  # type: ignore
                    continue
                logic_queue.append(token)

        # 3. Initialize Cursor [Row, Col] for the Output Matrix.
        cursor_row = 0
        cursor_col = 0

        # 4. Process Logic Tokens.
        for logic_token in logic_queue:

            # --- CASE 1: MACROS ---
            if logic_token.is_macro:
                if isinstance(logic_token, ALLOWED_MACROS):
                    # Insert macro at current cursor position.
                    self._insert_token(
                        output_matrix, logic_token, cursor_row, cursor_col
                    )
                    # Advance past inserted token.
                    cursor_col += 1
                continue

            # --- CASE 2: LABELS ---
            if isinstance(logic_token, Label_Token):
                # Labels must be on their own line.
                # We split the current line at the cursor.
                cursor_row, cursor_col = self._insert_label_split(
                    output_matrix, logic_token, cursor_row, cursor_col
                )
                continue

            # --- CASE 3: NOTES (Melodic & Percussion) ---
            if isinstance(logic_token, (Base_Note_Token, Percussion_Token)):
                match_found = False
                search_row = cursor_row
                search_col = cursor_col

                # Search forward in the matrix for a matching note slot.
                while search_row < len(output_matrix):
                    row_data = output_matrix[search_row]

                    # If we moved to a new row, start searching from index 0.
                    start_col = search_col if search_row == cursor_row else 0

                    for i in range(start_col, len(row_data)):
                        candidate = row_data[i]

                        if self._is_match(logic_token, candidate):
                            # Found a matching note slot.
                            # Replace data in the existing music token to carry the logic.
                            self._apply_logic_to_music_token(logic_token, candidate)

                            # Update cursor to immediately after this match.
                            cursor_row = search_row
                            cursor_col = i + 1
                            match_found = True
                            break

                    if match_found:
                        break

                    search_row += 1

                if not match_found:
                    # FALLBACK: No matching note found in the rest of the song.
                    # Insert the logic note at the current cursor, but MUTED.
                    # It will execute logic but make no sound.
                    muted_token = copy.deepcopy(logic_token)
                    muted_token.mute = True

                    self._insert_token(
                        output_matrix, muted_token, cursor_row, cursor_col
                    )
                    cursor_col += 1

        return output_matrix

    def _is_match(self, logic: Base_Token, candidate: Base_Token) -> bool:
        """
        Determines if the candidate music token can host the logic token.
        """
        # Percussion match.
        if isinstance(logic, Percussion_Token) and isinstance(
            candidate, Percussion_Token
        ):
            return logic.note_number == candidate.note_number

        # 2. Melodic match.
        if isinstance(logic, Base_Note_Token) and isinstance(
            candidate, Base_Note_Token
        ):
            # Exact pitch match.
            if logic.pitch == candidate.pitch:
                return True

            # Fallback: Check sharp equivalents.
            if logic.pitch in SHARP_FALLBACK_MAP:
                sharp_equiv = SHARP_FALLBACK_MAP[logic.pitch]
                if candidate.pitch == sharp_equiv:
                    return True

        return False

    def _apply_logic_to_music_token(self, logic: Base_Token, music: Base_Token):
        """
        Merge Logic into Music.
        We keep the MUSIC'S sound (Octave, Instrument).
        We take the LOGIC'S code (Velocity, Duration).
        """
        # Type assertions (should be guaranteed by caller).
        assert isinstance(logic, (Base_Note_Token, Percussion_Token))
        assert isinstance(music, (Base_Note_Token, Percussion_Token))

        # Apply logic note properties.
        music.velocity = logic.velocity
        music.duration_ms = logic.duration_ms
        music.ignore_instruction = False

        # If logic note has a label, apply it.
        if hasattr(logic, "target_label"):
            music.target_label = logic.target_label  # type: ignore

    def _insert_token(self, matrix: List[List], token: Base_Token, row: int, col: int):
        """Safely inserts a token into the matrix."""
        # Ensure row exists.
        while len(matrix) <= row:
            matrix.append([])

        matrix[row].insert(col, token)

    def _insert_label_split(
        self, matrix: List[List], label: Label_Token, row: int, col: int
    ) -> Tuple[int, int]:
        """
        Inserts a label on a new line.
        Splits the current row: [A, B, C] -> [A] \n [Label] \n [B, C]
        Returns new (row, col).
        """
        # Ensure row exists.
        while len(matrix) <= row:
            matrix.append([])

        current_line = matrix[row]

        # Part 1: Before Cursor.
        before = current_line[:col]

        # Part 2: After Cursor.
        after = current_line[col:]

        # Modify current line to only contain 'before'.
        matrix[row] = before

        # Insert Label Line
        matrix.insert(row + 1, [label])

        # Insert 'After' Line (if it has content, otherwise we might leave it or merge).
        # To maintain flow, we usually just push the rest to the next line.
        matrix.insert(row + 2, after)

        # Return new cursor position: Start of the "After" line.
        return row + 2, 0
