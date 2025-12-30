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
        # 1. Map labels.
        for row_idx, row in enumerate(matrix):
            for token in row:
                if isinstance(token, B_Note_Token):
                    self.labels[token.label_name] = row_idx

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

    def execute_line(self, row: List[Any]) -> None:
        """Processes a full line of tokens then waits for the beat."""

        # A. Trigger all audio in the row simultaneously.
        notes_to_play = [t for t in row if isinstance(t, Base_Note_Token)]
        if notes_to_play:
            self.audio_player.play(notes_to_play)

        # B. Process all instructions in the row sequentially (no delay between them).
        has_wait_token = False
        wait_duration = 0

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
            elif isinstance(token, Wait_Token):
                has_wait_token = True
                # Use specified duration or calculate from BPM if -1.
                wait_duration = (
                    60000 / self.bpm) if token.duration_ms == -1 else token.duration_ms
            elif isinstance(token, Base_Note_Token):
                if not token.ignore_instruction:
                    self._process_note_instruction(token)

        # C. Timing logic:
        # If the line had a Wait_Token (blank line), use that duration.
        # Otherwise, wait exactly 1 beat before allowing the next line to start.
        if has_wait_token:
            time.sleep(wait_duration / 1000.0)
        else:
            beat_duration = 60000 / self.bpm
            time.sleep(beat_duration / 1000.0)

    def _process_note_instruction(self, token: Base_Note_Token) -> None:
        """Handles the stack logic for a note."""
        if isinstance(token, C_Note_Token):
            val = token.get_push_value()
            self._data_stack.append(val)
        # Placeholder for D, E, F, G, A logic...

    def shutdown(self) -> None:
        print("--- Finalizing Audio ---")
        time.sleep(1.0)  # Reduced from 5.0 to 1.0 for snappier exit
        self.audio_player.close()
        print("--- Concert Ended ---")
