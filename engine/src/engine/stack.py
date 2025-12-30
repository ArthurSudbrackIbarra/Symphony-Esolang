import time
from typing import List, Any, Dict
from engine.token import (
    Start_Token, End_Token, Wait_Token, Set_BPM_Token,
    Base_Note_Token, C_Note_Token, B_Note_Token
)
from engine.audio import Symphony_Audio


class Symphony_Stack:
    def __init__(self):
        self._data_stack: List[int] = []
        self.instruction_pointer: int = 0
        self.labels: Dict[str, int] = {}
        self.bpm = 120
        self.audio_player = Symphony_Audio()

    def run(self, matrix: List[List[Any]]) -> None:
        # 1. Map labels
        for row_idx, row in enumerate(matrix):
            for token in row:
                if isinstance(token, B_Note_Token):
                    self.labels[token.label_name] = row_idx

        # 2. Performance loop
        try:
            while self.instruction_pointer < len(matrix):
                row = matrix[self.instruction_pointer]
                for token in row:
                    self.execute(token)
                self.instruction_pointer += 1
        except KeyboardInterrupt:
            print("\n--- Performance Interrupted ---")
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        """Gracefully close the concert."""
        print("--- Finalizing Audio ---")
        time.sleep(5.0)  # Short wait for final notes to ring out.
        self.audio_player.close()
        print("--- Concert Ended ---")

    def execute(self, token: Any) -> None:
        # --- Handle Macros ---
        if isinstance(token, Start_Token):
            print("--- Concert Started ---")

        elif isinstance(token, End_Token):
            self.instruction_pointer = 999999  # Jump to end.

        elif isinstance(token, Wait_Token):
            wait_time = token.duration_ms
            # If duration is -1, calculate beat length based on BPM.
            if wait_time == -1:
                wait_time = 60000 / self.bpm

            time.sleep(wait_time / 1000.0)

        elif isinstance(token, Set_BPM_Token):
            self.bpm = token.bpm
            print(f"BPM set to: {self.bpm}")

        # --- Handle Notes ---
        elif isinstance(token, Base_Note_Token):
            # 1. Always play the audio.
            self.audio_player.play(token)

            # 2. Execute instruction ONLY if not ignored.
            if not token.ignore_instruction:
                if isinstance(token, C_Note_Token):
                    val = token.get_push_value()
                    self._data_stack.append(val)
                    print(f"Pushed {val}")
                # Add D, E, F, G, A logic here...
