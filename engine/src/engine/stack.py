import time
from typing import List, Dict
from engine.token import (
    Base_Token, Start_Token, End_Token, Wait_Token, Wait_Beat_Token,
    Set_BPM_Token, Base_Note_Token, C_Note_Token, B_Note_Token, Empty_Token
)
from engine.audio import Symphony_Audio


class Symphony_Stack:
    def __init__(self):
        self._data_stack: List[int] = []
        self.instruction_pointer: int = 0
        self.labels: Dict[str, int] = {}
        self.bpm = 120
        self.audio_player = Symphony_Audio()

    def push(self, value):
        self._data_stack.append(value)

    def pop(self):
        if not self.is_empty():
            return self._data_stack.pop()
        raise IndexError("Symphony Error: The stack is empty!")

    def is_empty(self):
        return len(self._data_stack) == 0

    def run(self, matrix: List[List[Base_Token]]) -> None:
        # 1. Map labels.
        for row_idx, row in enumerate(matrix):
            for token in row:
                if isinstance(token, B_Note_Token):
                    self.labels[token.label] = row_idx

        print(f"Labels Mapped: {self.labels}")

        # 2. Performance loop.
        try:
            while self.instruction_pointer < len(matrix):
                row = matrix[self.instruction_pointer]
                self.execute_line(row)
                self.instruction_pointer += 1
        except KeyboardInterrupt:
            print("\n--- Performance Interrupted ---")
        finally:
            self.shutdown()

    def execute_line(self, row: List[Base_Token]) -> None:
        """Processes a full line of tokens then waits for the beat."""

        # A. Trigger all audio in the row simultaneously.
        notes_to_play = [t for t in row if isinstance(t, Base_Note_Token)]
        if notes_to_play:
            self.audio_player.play(notes_to_play)

        # B. Process all instructions in the row sequentially (no delay between them).
        beat_duration_ms = 60000 / self.bpm
        total_wait_duration_ms = beat_duration_ms

        for token in row:
            print(f"Processing Token: {token}")

            # Handle instructions.
            if isinstance(token, Start_Token):
                print("--- Concert Started ---")

            elif isinstance(token, End_Token):
                self.instruction_pointer = 999999

            elif isinstance(token, Set_BPM_Token):
                self.bpm = token.bpm
                print(f"BPM set to: {self.bpm}")

            elif isinstance(token, Empty_Token):
                # Do nothing for empty tokens.
                pass

            elif isinstance(token, Wait_Token):
                total_wait_duration_ms += token.duration_ms

            elif isinstance(token, Wait_Beat_Token):
                total_wait_duration_ms += token.beat_count * beat_duration_ms

            elif isinstance(token, Base_Note_Token):
                if not token.ignore_instruction:
                    self._process_note_instruction(token)

        # C. Wait one beat (plus any additional wait time) before proceeding to the next line.
        time.sleep(total_wait_duration_ms / 1000.0)

    def _process_note_instruction(self, token: Base_Note_Token) -> None:
        """Handles the stack logic for a note."""
        if isinstance(token, C_Note_Token):
            val = token.get_push_value()
            self._data_stack.append(val)
        # Placeholder for D, E, F, G, A logic...

    def shutdown(self) -> None:
        print("--- Finalizing Audio ---")
        time.sleep(1.0)
        self.audio_player.close()
        print("--- Concert Ended ---")
