import time
import sys
from typing import List, Dict
from engine.tokens import (
    Base_Token, Start_Token, End_Token, Wait_Token, Wait_Beat_Token, Label_Token,
    Set_BPM_Token, Base_Note_Token, C_Note_Token, B_Note_Token, Set_Instrument_Token, Velocity,
    D_Note_Token, E_Note_Token, F_Note_Token, G_Note_Token, A_Note_Token,
)
from engine.audio import Symphony_Audio


def bpm_to_millis(bpm: int) -> float:
    """Converts BPM to milliseconds per beat."""
    return 60000 / bpm


class Symphony_Stack_Print_Config:
    """Configuration for printing stack state."""

    def __init__(self, tokens: bool = False, instructions: bool = False, stack: bool = False):
        self.tokens = tokens
        self.instructions = instructions
        self.stack = stack


class Symphony_Stack:
    """Implements the stack-based execution engine for Symphony."""

    def __init__(self, print_config: Symphony_Stack_Print_Config = Symphony_Stack_Print_Config()):
        self._data_stack: List[int] = []
        self.instruction_pointer: int = 0
        self.labels: Dict[str, int] = {}
        self.bpm = 120
        self.audio_player = Symphony_Audio()
        self.print_config = print_config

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
                if self.print_config.stack:
                    print(
                        f"Stack State: {self._data_stack}, Pointer: {self.instruction_pointer}")
                row = matrix[self.instruction_pointer]
                self.execute_line(row)
                self.instruction_pointer += 1
        except KeyboardInterrupt:
            print("\n--- Performance Interrupted ---")
        finally:
            self.shutdown()

    def execute_line(self, row: List[Base_Token]) -> None:
        """Processes a full line of tokens then waits for the beat."""

        total_wait_duration_ms = 0
        p = self.print_config.instructions

        # A. Process all instructions in the row sequentially (no delay between them).
        for token in row:
            if self.print_config.tokens:
                print(f"Processing Token: {token}")

            # Handle instructions.
            if isinstance(token, Start_Token):
                if p:
                    print("--- Performance Started ---")

            elif isinstance(token, End_Token):
                self.instruction_pointer = 999999
                if p:
                    print("--- Performance Ended ---")

            elif isinstance(token, Set_BPM_Token):
                self.bpm = token.bpm
                if p:
                    print(f"BPM Set To: {self.bpm}")

            elif isinstance(token, Set_Instrument_Token):
                self.audio_player.set_instrument(token.instrument_id)
                if p:
                    print(f"Instrument Set To ID: {token.instrument_id}")

            elif isinstance(token, Wait_Token):
                total_wait_duration_ms += token.duration_ms
                if p:
                    print(f"Added Wait: {token.duration_ms} Milliseconds")

            elif isinstance(token, Wait_Beat_Token):
                duration_ms = token.beat_count * bpm_to_millis(self.bpm)
                total_wait_duration_ms += duration_ms
                if p:
                    print(
                        f"Added Wait: {token.beat_count} Beat(s) = {duration_ms} Milliseconds")

            elif isinstance(token, Base_Note_Token):
                if not token.ignore_instruction:
                    self._process_note_instruction(token)

        # B. Trigger all audio in the row simultaneously.
        notes_to_play = [t for t in row if isinstance(
            t, Base_Note_Token) and not t.mute]
        if notes_to_play:
            self.audio_player.play(notes_to_play)

        # C. Wait one beat (plus any additional wait time) before proceeding to the next line.
        total_wait_duration_ms += bpm_to_millis(self.bpm)
        time.sleep(total_wait_duration_ms / 1000.0)

    def _process_note_instruction(self, token: Base_Note_Token) -> None:
        """Logic for notes C through B based on Pitch, Velocity, and Duration."""
        v = token.velocity
        p = self.print_config.instructions

        # Threshold for "Tenuto" vs "Staccato".
        is_long = token.duration_ms >= 1000
        dur_type = "Duration=Tenuto" if is_long else "Duration=Staccato"
        v_label = f"Velocity={token.velocity.name.title()}"

        # Note C handles pushing constant values onto the stack.
        if isinstance(token, C_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Push zero or negative one.
                val = 0 if not is_long else -1
                self.push(val)
                if p:
                    print(
                        f"Note C ({v_label}, {dur_type}): Pushed {val} to stack")
            elif v == Velocity.PIANO:
                # Push one or two.
                val = 1 if not is_long else 2
                self.push(val)
                if p:
                    print(
                        f"Note C ({v_label}, {dur_type}): Pushed {val} to stack")
            elif v == Velocity.MEZZO:
                # Push ten or sixteen.
                val = 10 if not is_long else 16
                self.push(val)
                if p:
                    print(
                        f"Note C ({v_label}, {dur_type}): Pushed {val} to stack")
            elif v == Velocity.FORTE:
                # Push one hundred or two hundred fifty six.
                val = 100 if not is_long else 256
                self.push(val)
                if p:
                    print(
                        f"Note C ({v_label}, {dur_type}): Pushed {val} to stack")

        # Note D handles addition, multiplication, and power operations.
        elif isinstance(token, D_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Increment by one or two.
                inc = 1 if not is_long else 2
                self.push(self.pop() + inc)
                if p:
                    print(
                        f"Note D ({v_label}, {dur_type}): Incremented top by {inc}")
            elif v == Velocity.PIANO:
                # Decrement by one or two.
                dec = 1 if not is_long else 2
                self.push(self.pop() - dec)
                if p:
                    print(
                        f"Note D ({v_label}, {dur_type}): Decremented top by {dec}")
            elif v == Velocity.MEZZO:
                # Perform addition or modulo.
                b, a = self.pop(), self.pop()
                res = a + b if not is_long else a % b
                self.push(res)
                if p:
                    print(
                        f"Note D ({v_label}, {dur_type}): {'Added' if not is_long else 'Modulo'} {a} and {b} result {res}")
            elif v == Velocity.FORTE:
                # Perform multiplication or exponentiation.
                b, a = self.pop(), self.pop()
                res = a * b if not is_long else a ** b
                self.push(res)
                if p:
                    print(
                        f"Note D ({v_label}, {dur_type}): {'Multiplied' if not is_long else 'Exponentiated'} {a} and {b} result {res}")

        # Note E handles subtraction, division, and bitwise logic.
        elif isinstance(token, E_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Flip the sign or apply bitwise NOT.
                val = self.pop()
                res = val * -1 if not is_long else ~val
                self.push(res)
                if p:
                    print(
                        f"Note E ({v_label}, {dur_type}): {'Negated' if not is_long else 'Bitwise NOT'} {val} to {res}")
            elif v == Velocity.PIANO:
                # Calculate absolute value or square root.
                val = self.pop()
                res = abs(val) if not is_long else int(val**0.5)
                self.push(res)
                if p:
                    print(
                        f"Note E ({v_label}, {dur_type}): {'Absolute' if not is_long else 'Square root'} of {val} is {res}")
            elif v == Velocity.MEZZO:
                # Perform subtraction or bitwise XOR.
                b, a = self.pop(), self.pop()
                res = a - b if not is_long else a ^ b
                self.push(res)
                if p:
                    print(
                        f"Note E ({v_label}, {dur_type}): {'Subtracted' if not is_long else 'Bitwise XOR'} {a} and {b} result {res}")
            elif v == Velocity.FORTE:
                # Perform integer division or bitwise AND.
                b, a = self.pop(), self.pop()
                res = (a // b if b != 0 else 0) if not is_long else a & b
                self.push(res)
                if p:
                    print(
                        f"Note E ({v_label}, {dur_type}): {'Divided' if not is_long else 'Bitwise AND'} {a} and {b} result {res}")

        # Note F handles all console input and output operations.
        elif isinstance(token, F_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Read an integer or the first character of a string.
                msg = "Int: " if not is_long else "String: "
                val = int(input(msg)) if not is_long else ord(input(msg)[0])
                self.push(val)
                if p:
                    print(
                        f"Note F ({v_label}, {dur_type}): Captured input {val}")
            elif v == Velocity.PIANO:
                # Read a single character as an ASCII value.
                val = ord(sys.stdin.read(1))
                self.push(val)
                if p:
                    print(
                        f"Note F ({v_label}, {dur_type}): Captured ASCII char {val}")
            elif v == Velocity.MEZZO:
                # Print the value as a number or a hexadecimal string.
                val = self.pop()
                output = str(val) if not is_long else hex(val)
                print(output, end=" ")
                if p:
                    print(
                        f"\nNote F ({v_label}, {dur_type}): Outputting {output}")
            elif v == Velocity.FORTE:
                # Print the value as a character or a binary string.
                val = self.pop()
                output = chr(val) if not is_long else bin(val)
                print(output, end="")
                if p:
                    print(
                        f"\nNote F ({v_label}, {dur_type}): Outputting {output}")

        # Note G handles organization and manipulation of the stack elements.
        elif isinstance(token, G_Note_Token):
            if v == Velocity.PIANISSIMO:
                # Remove the top one or two elements.
                self.pop()
                if is_long:
                    self.pop()
                if p:
                    print(
                        f"Note G ({v_label}, {dur_type}): Popped {'one' if not is_long else 'two'} element(s)")
            elif v == Velocity.PIANO:
                # Wipe the stack or move the bottom element to the top.
                if not is_long:
                    self._data_stack.clear()
                    if p:
                        print(
                            f"Note G ({v_label}, {dur_type}): Cleared the stack")
                else:
                    self.push(self._data_stack.pop(0))
                    if p:
                        print(
                            f"Note G ({v_label}, {dur_type}): Moved stack bottom to top")
            elif v == Velocity.MEZZO:
                # Duplicate the top or the second element.
                val = self._data_stack[-1] if not is_long else self._data_stack[-2]
                self.push(val)
                if p:
                    print(
                        f"Note G ({v_label}, {dur_type}): Duplicated {'top' if not is_long else 'second'} element {val}")
            elif v == Velocity.FORTE:
                if not is_long:
                    # Swap the top two elements.
                    self._data_stack[-1], self._data_stack[-2] = self._data_stack[-2], self._data_stack[-1]
                    if p:
                        print(
                            f"Note G ({v_label}, {dur_type}): Swapped top two elements")
                else:
                    # Rotate the top three elements.
                    a, b, c = self.pop(), self.pop(), self.pop()
                    self.push(b)
                    self.push(a)
                    self.push(c)
                    if p:
                        print(
                            f"Note G ({v_label}, {dur_type}): Rotated top three elements")

        # Note A handles all control flow and jumping logic.
        elif isinstance(token, A_Note_Token):
            target = token.target_label
            val = self.pop()
            should_jump = False

            if v == Velocity.PIANISSIMO:
                # Jump based on whether the value is zero.
                should_jump = (val == 0 if not is_long else val != 0)
                if p:
                    print(
                        f"Note A ({v_label}, {dur_type}): Jump to '{target}' ({'zero' if not is_long else 'non-zero'} check) result: {should_jump}")
            elif v == Velocity.PIANO:
                # Jump based on the sign of the value.
                should_jump = (val < 0 if not is_long else val > 0)
                if p:
                    print(
                        f"Note A ({v_label}, {dur_type}): Jump to '{target}' ({'negative' if not is_long else 'positive'} check) result: {should_jump}")
            elif v == Velocity.MEZZO:
                # Jump if the top two values are equal or not.
                val2 = self.pop()
                should_jump = (val == val2 if not is_long else val != val2)
                if p:
                    print(
                        f"Note A ({v_label}, {dur_type}): Jump to '{target}' ({'equality' if not is_long else 'inequality'} check) result: {should_jump}")
            elif v == Velocity.FORTE:
                # Execute an unconditional jump.
                should_jump = True
                if p:
                    print(
                        f"Note A ({v_label}, {dur_type}): Unconditional jump to '{target}'")

            if should_jump:
                self.instruction_pointer = self.labels[target] - 1

        # Note B handles logical comparisons and boolean operators.
        elif isinstance(token, B_Note_Token):
            b, a = self.pop(), self.pop()
            res = 0
            if v == Velocity.PIANISSIMO:
                # Compare for equality or inequality.
                res = 1 if (a == b if not is_long else a != b) else 0
                if p:
                    print(
                        f"Note B ({v_label}, {dur_type}): Comparison {a} {'==' if not is_long else '!='} {b} result: {res}")
            elif v == Velocity.PIANO:
                # Compare for less than or less than or equal.
                res = 1 if (a < b if not is_long else a <= b) else 0
                if p:
                    print(
                        f"Note B ({v_label}, {dur_type}): Comparison {a} {'<' if not is_long else '<='} {b} result: {res}")
            elif v == Velocity.MEZZO:
                # Compare for greater than or greater than or equal.
                res = 1 if (a > b if not is_long else a >= b) else 0
                if p:
                    print(
                        f"Note B ({v_label}, {dur_type}): Comparison {a} {'>' if not is_long else '>='} {b} result: {res}")
            elif v == Velocity.FORTE:
                # Perform logical AND or logical OR.
                res = 1 if (a and b if not is_long else a or b) else 0
                if p:
                    print(
                        f"Note B ({v_label}, {dur_type}): Logical {'AND' if not is_long else 'OR'} result: {res}")
            self.push(res)

    def shutdown(self) -> None:
        # print("--- Finalizing Audio ---")
        time.sleep(1.0)
        self.audio_player.close()
        # print("--- Concert Ended ---")
