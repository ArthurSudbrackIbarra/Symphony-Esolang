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
    """Implements the stack-based execution engine for Symphony."""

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
        """Logic for notes C through B based on Pitch, Velocity, and Duration."""
        v = token.velocity

        # Threshold for "Tenuto" vs "Staccato".
        is_long = token.duration_ms >= 1000

        # Note C handles pushing constant values onto the stack.
        if isinstance(token, C_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Push zero or negative one.
                self.push(0 if not is_long else -1)
            elif v == Velocity.PIANO:
                # Push one or two.
                self.push(1 if not is_long else 2)
            elif v == Velocity.MEZZO:
                # Push ten or sixteen.
                self.push(10 if not is_long else 16)
            elif v == Velocity.FORTE:
                # Push one hundred or two hundred fifty six.
                self.push(100 if not is_long else 256)

        # Note D handles addition, multiplication, and power operations.
        elif isinstance(token, D_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Increment by one or two.
                self.push(self.pop() + (1 if not is_long else 2))
            elif v == Velocity.PIANO:
                # Decrement by one or two.
                self.push(self.pop() - (1 if not is_long else 2))
            elif v == Velocity.MEZZO:
                # Perform addition or modulo.
                b, a = self.pop(), self.pop()
                self.push(a + b if not is_long else a % b)
            elif v == Velocity.FORTE:
                # Perform multiplication or exponentiation.
                b, a = self.pop(), self.pop()
                self.push(a * b if not is_long else a ** b)

        # Note E handles subtraction, division, and bitwise logic.
        elif isinstance(token, E_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Flip the sign or apply bitwise NOT.
                self.push(self.pop() * -1 if not is_long else ~self.pop())
            elif v == Velocity.PIANO:
                # Calculate absolute value or square root.
                self.push(abs(self.pop())
                          if not is_long else int(self.pop()**0.5))
            elif v == Velocity.MEZZO:
                # Perform subtraction or bitwise XOR.
                b, a = self.pop(), self.pop()
                self.push(a - b if not is_long else a ^ b)
            elif v == Velocity.FORTE:
                # Perform integer division or bitwise AND.
                b, a = self.pop(), self.pop()
                self.push((a // b if b != 0 else 0) if not is_long else a & b)

        # Note F handles all console input and output operations.
        elif isinstance(token, F_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Read an integer or the first character of a string.
                self.push(int(input("Int: ")))
            elif v == Velocity.PIANO:
                # Read a single character as an ASCII value.
                self.push(ord(sys.stdin.read(1)))
            elif v == Velocity.MEZZO:
                # Print the value as a number or a hexadecimal string.
                val = self.pop()
                print(val if not is_long else hex(val), end=" ")
            elif v == Velocity.FORTE:
                # Print the value as a character or a binary string.
                val = self.pop()
                print(chr(val) if not is_long else bin(val), end="")

        # Note G handles organization and manipulation of the stack elements.
        elif isinstance(token, G_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Remove the top one or two elements.
                self.pop()
                if is_long:
                    self.pop()
            elif v == Velocity.PIANO:
                # Wipe the stack or move the bottom element to the top.
                if not is_long:
                    self._data_stack.clear()
                else:
                    self.push(self._data_stack.pop(0))
            elif v == Velocity.MEZZO:
                # Duplicate the top or the second element.
                if not is_long:
                    self.push(self._data_stack[-1])
                else:
                    self.push(self._data_stack[-2])
            elif v == Velocity.FORTE:
                if not is_long:
                    # Swap the top two elements.
                    self._data_stack[-1], self._data_stack[-2] = self._data_stack[-2], self._data_stack[-1]
                else:
                    # Rotate the top three elements.
                    a, b, c = self.pop(), self.pop(), self.pop()
                    self.push(b)
                    self.push(a)
                    self.push(c)

        # Note A handles all control flow and jumping logic.
        elif isinstance(token, A_Note_Token):
            target = token.target_label
            val = self.pop()
            should_jump = False

            if v == Velocity.PIANISSIMO:
                # Jump based on whether the value is zero.
                should_jump = (val == 0 if not is_long else val != 0)
            elif v == Velocity.PIANO:
                # Jump based on the sign of the value.
                should_jump = (val < 0 if not is_long else val > 0)
            elif v == Velocity.MEZZO:
                # Jump if the top two values are equal or not.
                val2 = self.pop()
                should_jump = (val == val2 if not is_long else val != val2)
            elif v == Velocity.FORTE:
                # Execute an unconditional jump.
                should_jump = True

            if should_jump:
                self.instruction_pointer = self.labels[target] - 1

        # Note B handles logical comparisons and boolean operators.
        elif isinstance(token, B_Note_Token):
            b, a = self.pop(), self.pop()
            res = 0
            if v == Velocity.PIANISSIMO:
                # Compare for equality or inequality.
                res = 1 if (a == b if not is_long else a != b) else 0
            elif v == Velocity.PIANO:
                # Compare for less than or less than or equal.
                res = 1 if (a < b if not is_long else a <= b) else 0
            elif v == Velocity.MEZZO:
                # Compare for greater than or greater than or equal.
                res = 1 if (a > b if not is_long else a >= b) else 0
            elif v == Velocity.FORTE:
                # Perform logical AND or logical OR.
                res = 1 if (a and b if not is_long else a or b) else 0
            self.push(res)

    def shutdown(self) -> None:
        print("--- Finalizing Audio ---")
        time.sleep(1.0)
        self.audio_player.close()
        print("--- Concert Ended ---")
