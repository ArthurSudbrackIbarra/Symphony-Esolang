import time
from typing import List, Any, Dict
from engine.token import (
    Start_Token, End_Token, Wait_Token, Set_BPM_Token,
    Base_Note_Token, C_Note_Token, B_Note_Token
)


class Symphony_Stack:
    def __init__(self):
        self._data_stack: List[int] = []
        self.instruction_pointer: int = 0
        self.labels: Dict[str, int] = {}
        self.bpm = 120

    def run(self, matrix: List[List[Any]]) -> None:
        # 1. Map labels (scan all notes in the matrix).
        for row_idx, row in enumerate(matrix):
            for token in row:
                if isinstance(token, B_Note_Token):
                    self.labels[token.label_name] = row_idx

        # 2. Performance loop.
        while self.instruction_pointer < len(matrix):
            row = matrix[self.instruction_pointer]

            for token in row:
                self.execute(token)

            self.instruction_pointer += 1

    def execute(self, token: Any) -> None:
        # --- Handle Macros ---
        if isinstance(token, Start_Token):
            print("--- Concert Started ---")
        elif isinstance(token, End_Token):
            print("--- Concert Ended ---")
        elif isinstance(token, Wait_Token):
            time.sleep(token.duration_ms / 1000.0)
        elif isinstance(token, Set_BPM_Token):
            self.bpm = token.bpm

        # --- Handle Notes ---
        elif isinstance(token, Base_Note_Token):
            # 1. Always play the audio.
            token.play_audio()

            # 2. Execute instruction ONLY if not ignored.
            if not token.ignore_instruction:
                if isinstance(token, C_Note_Token):
                    val = token.get_push_value()
                    self._data_stack.append(val)
                    print(f"Pushed {val}")
                # Add D, E, F, G, A logic here...
