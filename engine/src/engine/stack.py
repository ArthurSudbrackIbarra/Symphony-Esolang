import time
import sys
from typing import List, Dict
from engine.token import (
    Base_Token, Start_Token, End_Token, Wait_Token, Wait_Beat_Token, Label_Token,
    Set_BPM_Token, Base_Note_Token, C_Note_Token, B_Note_Token, Set_Instrument_Token, Velocity,
    D_Note_Token, E_Note_Token, F_Note_Token, G_Note_Token, A_Note_Token,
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
                if isinstance(token, Label_Token):
                    self.labels[token.label_name] = row_idx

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

        # A. Process all instructions in the row sequentially (no delay between them).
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
                print(f"BPM Set To: {self.bpm}")

            elif isinstance(token, Set_Instrument_Token):
                self.audio_player.set_instrument(token.instrument_id)

            elif isinstance(token, Wait_Token):
                total_wait_duration_ms += token.duration_ms

            elif isinstance(token, Wait_Beat_Token):
                total_wait_duration_ms += token.beat_count * (60000 / self.bpm)

            elif isinstance(token, Base_Note_Token):
                if not token.ignore_instruction:
                    self._process_note_instruction(token)

        # B. Trigger all audio in the row simultaneously.
        notes_to_play = [t for t in row if isinstance(
            t, Base_Note_Token) and not t.mute]
        if notes_to_play:
            self.audio_player.play(notes_to_play)

        # C. Wait one beat (plus any additional wait time) before proceeding to the next line.
        time.sleep(total_wait_duration_ms / 1000.0)

    def _process_note_instruction(self, token: Base_Note_Token) -> None:
        """Logic for notes C through B based on Pitch and Velocity."""
        v = token.velocity

        # --- C: PUSH ---
        if isinstance(token, C_Note_Token):
            if v == Velocity.PIANISSIMO:
                self.push(0)
            elif v == Velocity.PIANO:
                self.push(1)
            elif v == Velocity.MEZZO:
                self.push(10)
            elif v == Velocity.FORTE:
                self.push(100)

        # --- D: ADDITION / MULTIPLICATION ---
        elif isinstance(token, D_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Increment
                self._data_stack[-1] += 1
            elif v == Velocity.PIANO:
                # Decrement
                self._data_stack[-1] -= 1
            elif v == Velocity.MEZZO:
                # Add
                b, a = self.pop(), self.pop()
                self.push(a + b)
            elif v == Velocity.FORTE:
                # Multiply
                b, a = self.pop(), self.pop()
                self.push(a * b)

        # --- E: SUBTRACTION / DIVISION ---
        elif isinstance(token, E_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Sign Flip
                self._data_stack[-1] *= -1
            elif v == Velocity.PIANO:
                # Absolute
                self._data_stack[-1] = abs(self._data_stack[-1])
            elif v == Velocity.MEZZO:
                # Subtract
                b, a = self.pop(), self.pop()
                self.push(a - b)
            elif v == Velocity.FORTE:
                # Divide
                b, a = self.pop(), self.pop()
                self.push(a // b if b != 0 else 0)

        # --- F: I/O ---
        elif isinstance(token, F_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Input Int
                self.push(int(input("Input Int: ")))
            elif v == Velocity.PIANO:
                # Input Char
                char = sys.stdin.read(1)
                self.push(ord(char))
            elif v == Velocity.MEZZO:
                # Output Int
                print(self.pop(), end=" ")
            elif v == Velocity.FORTE:
                # Output Char
                print(chr(self.pop()), end="")

        # --- G: STACK MANIPULATION ---
        elif isinstance(token, G_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Pop
                self.pop()
            elif v == Velocity.PIANO:
                # Clear
                self._data_stack.clear()
            elif v == Velocity.MEZZO:
                # Duplicate
                val = self._data_stack[-1]
                self.push(val)
            elif v == Velocity.FORTE:
                # Swap
                self._data_stack[-1], self._data_stack[-2] = self._data_stack[-2], self._data_stack[-1]

        # --- A: JUMPS ---
        elif isinstance(token, A_Note_Token):
            target = token.target_label
            if target not in self.labels:
                raise NameError(f"Symphony Error: Label '{target}' not found!")

            should_jump = False
            if v == Velocity.PIANISSIMO:
                # Jump if Zero
                if self.pop() == 0:
                    should_jump = True
            elif v == Velocity.PIANO:
                # Jump if Neg
                if self.pop() < 0:
                    should_jump = True
            elif v == Velocity.MEZZO:
                # Jump Not Zero
                if self.pop() != 0:
                    should_jump = True
            elif v == Velocity.FORTE:
                # Unconditional
                should_jump = True

            if should_jump:
                # -1 because the loop increments it immediately after execution.
                self.instruction_pointer = self.labels[target] - 1

        # --- B: LABEL (Handled during pre-scan). ---
        elif isinstance(token, B_Note_Token):
            pass

    def shutdown(self) -> None:
        print("--- Finalizing Audio ---")
        time.sleep(1.0)
        self.audio_player.close()
        print("--- Concert Ended ---")
