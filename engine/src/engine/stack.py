import time
import sys
from typing import List, Dict, Tuple
from engine.tokens import (
    Base_Token, Start_Token, End_Token, Wait_Token, Wait_Beat_Token, Label_Token,
    Set_BPM_Token, Base_Note_Token, C_Note_Token, B_Note_Token, Set_Instrument_Token,
    D_Note_Token, E_Note_Token, F_Note_Token, G_Note_Token, A_Note_Token, Force_Duration_Token,
    Force_Octave_Token, Force_Velocity_Token, Set_Default_Duration_Token, Set_Default_Octave_Token,
    Set_Default_Velocity_Token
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
        self.audio_player = Symphony_Audio()
        self.print_config = print_config
        self.bpm = 120
        self.default_octave = 3
        self.default_duration = 500
        self.default_velocity = 110
        self.forced_octave = None
        self.forced_duration = None
        self.forced_velocity = None

    def push(self, value):
        self._data_stack.append(value)

    def pop(self):
        if not self.is_empty():
            return self._data_stack.pop()
        raise IndexError("Symphony Error: The stack is empty!")

    def is_empty(self):
        return len(self._data_stack) == 0

    def _precise_wait(self, start_time: float, target_seconds: float):
        """
        Uses one lazy sleep for the bulk of the duration,
        then spins for high-precision timing.
        """
        while True:
            now = time.perf_counter() - start_time
            remaining = target_seconds - now

            if remaining <= 0:
                break

            # If we have a significant amount of time (e.g., > 15ms),
            # take one big nap, but wake up 10ms early to be safe.
            if remaining > 0.015:
                time.sleep(remaining - 0.010)
                # After waking up, the loop continues.
                # 'remaining' will now be ~10ms, skipping this block.
                # and going straight to the high-precision spin.

            # High-precision spin (busy-wait).
            # This consumes CPU but hits the microsecond mark perfectly.
            pass

    def run(self, matrix: List[List[Base_Token]]) -> None:
        # 1. Map labels.
        for row_idx, row in enumerate(matrix):
            for token in row:
                if isinstance(token, Label_Token):
                    self.labels[token.label_name] = row_idx

        # 2. Performance loop.
        start_time = time.perf_counter()
        expected_elapsed_seconds = 0.0
        try:
            while self.instruction_pointer < len(matrix):
                if self.print_config.stack:
                    print(
                        f"Stack State: {self._data_stack}, Pointer: {self.instruction_pointer}")

                row = matrix[self.instruction_pointer]

                # Execute logic and get any extra wait beats from macros.
                extra_wait, extra_beats = self.execute_line(row)

                # Calculate timing.
                # Every line counts as 1 beat, plus whatever [wait] or [wait-beat] added.
                total_line_beats = 1.0 + extra_beats
                expected_elapsed_seconds += extra_wait + total_line_beats * \
                    (60.0 / self.bpm)

                # Precise sync.
                self._precise_wait(start_time, expected_elapsed_seconds)

                self.instruction_pointer += 1
        except KeyboardInterrupt:
            print("--- Performance Interrupted ---")
        finally:
            self.shutdown()

    def execute_line(self, row: List[Base_Token]) -> Tuple[float, float]:
        """Processes a full line of tokens then waits for the beat."""

        # A. Trigger all audio in the row simultaneously.
        notes_to_play = [t for t in row if isinstance(
            t, Base_Note_Token) and not t.mute]

        # Update note parameters based on forced/default settings.
        for note in notes_to_play:
            if self.forced_octave is not None:
                note.octave = self.forced_octave
            else:
                note.octave = note.octave if note.octave is not None else self.default_octave

            if self.forced_duration is not None:
                note.duration_ms = self.forced_duration
            else:
                note.duration_ms = note.duration_ms if note.duration_ms is not None else self.default_duration

            if self.forced_velocity is not None:
                note.velocity = self.forced_velocity
            else:
                note.velocity = note.velocity if note.velocity is not None else self.default_velocity

        if notes_to_play:
            self.audio_player.play(notes_to_play)

        p = self.print_config.instructions
        extra_wait = 0.0
        extra_beats = 0.0

        # B. Process all instructions in the row sequentially (no delay between them).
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
                    print(f"BPM Set To: {token.bpm}")

            elif isinstance(token, Set_Instrument_Token):
                self.audio_player.set_instrument(token.instrument_id)
                if p:
                    print(f"Instrument Set To ID: {token.instrument_id}")

            elif isinstance(token, Wait_Token):
                extra_wait += token.duration_ms / 1000.0
                if p:
                    print(f"Added Wait: {token.duration_ms} Milliseconds")

            elif isinstance(token, Wait_Beat_Token):
                extra_beats += token.beat_count
                if p:
                    print(
                        f"Added Wait: {token.beat_count} Beat(s) = {token.beat_count * bpm_to_millis(self.bpm)} Milliseconds")

            elif isinstance(token, Set_Default_Octave_Token):
                self.default_octave = token.octave
                if p:
                    print(f"Default Octave Set To: {token.octave}")

            elif isinstance(token, Set_Default_Duration_Token):
                self.default_duration = token.duration_ms
                if p:
                    print(f"Default Duration Set To: {token.duration_ms} ms")

            elif isinstance(token, Set_Default_Velocity_Token):
                self.default_velocity = token.velocity
                if p:
                    print(f"Default Velocity Set To: {token.velocity}")

            elif isinstance(token, Force_Octave_Token):
                if token.enable:
                    if p:
                        self.forced_octave = token.octave
                        print(f"Force Octave On: {token.octave}")
                else:
                    if p:
                        self.forced_octave = None
                        print("Force Octave Off")

            elif isinstance(token, Force_Duration_Token):
                if token.enable:
                    if p:
                        self.forced_duration = token.duration_ms
                        print(f"Force Duration On: {token.duration_ms} ms")
                else:
                    if p:
                        self.forced_duration = None
                        print("Force Duration Off")

            elif isinstance(token, Force_Velocity_Token):
                if token.enable:
                    if p:
                        self.forced_velocity = token.velocity
                        print(f"Force Velocity On: {token.velocity}")
                else:
                    if p:
                        self.forced_velocity = None
                        print("Force Velocity Off")

            elif isinstance(token, Base_Note_Token):
                if not token.ignore_instruction:
                    self._process_note_instruction(token)

        # C. Return any extra wait info.
        return extra_wait, extra_beats

    def _process_note_instruction(self, token: Base_Note_Token) -> None:
        """Logic for notes C through B based on Pitch, Velocity, and Duration."""

        # Type check (redundant, already ensured in execute_line).
        raw_v = token.velocity if token.velocity is not None else self.default_velocity
        raw_d = token.duration_ms if token.duration_ms is not None else self.default_duration

        if raw_v < 40:
            v_label = "Pianissimo"
            v_type = 0
        elif raw_v < 80:
            v_label = "Piano"
            v_type = 1
        elif raw_v < 110:
            v_label = "Mezzo"
            v_type = 2
        else:
            v_label = "Forte"
            v_type = 3

        p = self.print_config.instructions

        # Threshold for "Tenuto" vs "Staccato".
        is_long = raw_d >= 1000
        display_d = "Duration=Tenuto" if is_long else f"Duration=Staccato({raw_d})"
        display_v = f"Velocity={v_label}({raw_v})"

        # Note C handles pushing constant values onto the stack.
        if isinstance(token, C_Note_Token):
            if v_type == 0:
                # Push zero or negative one.
                val = 0 if not is_long else -1
                self.push(val)
                if p:
                    print(
                        f"Note C ({display_v}, {display_d}): Pushed {val} to stack")
            elif v_type == 1:
                # Push one or two.
                val = 1 if not is_long else 2
                self.push(val)
                if p:
                    print(
                        f"Note C ({display_v}, {display_d}): Pushed {val} to stack")
            elif v_type == 2:
                # Push ten or sixteen.
                val = 10 if not is_long else 16
                self.push(val)
                if p:
                    print(
                        f"Note C ({display_v}, {display_d}): Pushed {val} to stack")
            elif v_type == 3:
                # Push one hundred or two hundred fifty six.
                val = 100 if not is_long else 256
                self.push(val)
                if p:
                    print(
                        f"Note C ({display_v}, {display_d}): Pushed {val} to stack")

        # Note D handles addition, multiplication, and power operations.
        elif isinstance(token, D_Note_Token):
            if v_type == 0:
                # Increment by one or two.
                inc = 1 if not is_long else 2
                self.push(self.pop() + inc)
                if p:
                    print(
                        f"Note D ({display_v}, {display_d}): Incremented top by {inc}")
            elif v_type == 1:
                # Decrement by one or two.
                dec = 1 if not is_long else 2
                self.push(self.pop() - dec)
                if p:
                    print(
                        f"Note D ({display_v}, {display_d}): Decremented top by {dec}")
            elif v_type == 2:
                # Perform addition or modulo.
                b, a = self.pop(), self.pop()
                res = a + b if not is_long else a % b
                self.push(res)
                if p:
                    print(
                        f"Note D ({display_v}, {display_d}): {'Added' if not is_long else 'Modulo'} {a} and {b} result {res}")
            elif v_type == 3:
                # Perform multiplication or exponentiation.
                b, a = self.pop(), self.pop()
                res = a * b if not is_long else a ** b
                self.push(res)
                if p:
                    print(
                        f"Note D ({display_v}, {display_d}): {'Multiplied' if not is_long else 'Exponentiated'} {a} and {b} result {res}")

        # Note E handles subtraction, division, and bitwise logic.
        elif isinstance(token, E_Note_Token):
            if v_type == 0:
                # Flip the sign or apply bitwise NOT.
                val = self.pop()
                res = val * -1 if not is_long else ~val
                self.push(res)
                if p:
                    print(
                        f"Note E ({display_v}, {display_d}): {'Negated' if not is_long else 'Bitwise NOT'} {val} to {res}")
            elif v_type == 1:
                # Calculate absolute value or square root.
                val = self.pop()
                res = abs(val) if not is_long else int(val**0.5)
                self.push(res)
                if p:
                    print(
                        f"Note E ({display_v}, {display_d}): {'Absolute' if not is_long else 'Square root'} of {val} is {res}")
            elif v_type == 2:
                # Perform subtraction or bitwise XOR.
                b, a = self.pop(), self.pop()
                res = a - b if not is_long else a ^ b
                self.push(res)
                if p:
                    print(
                        f"Note E ({display_v}, {display_d}): {'Subtracted' if not is_long else 'Bitwise XOR'} {a} and {b} result {res}")
            elif v_type == 3:
                # Perform integer division or bitwise AND.
                b, a = self.pop(), self.pop()
                res = (a // b if b != 0 else 0) if not is_long else a & b
                self.push(res)
                if p:
                    print(
                        f"Note E ({display_v}, {display_d}): {'Divided' if not is_long else 'Bitwise AND'} {a} and {b} result {res}")

        # Note F handles all console input and output operations.
        elif isinstance(token, F_Note_Token):
            if v_type == 0:
                # Read an integer or the first character of a string.
                msg = "Int: " if not is_long else "String: "
                val = int(input(msg)) if not is_long else ord(input(msg)[0])
                self.push(val)
                if p:
                    print(
                        f"Note F ({display_v}, {display_d}): Captured input {val}")
            elif v_type == 1:
                # Read a single character as an ASCII value.
                val = ord(sys.stdin.read(1))
                self.push(val)
                if p:
                    print(
                        f"Note F ({display_v}, {display_d}): Captured ASCII char {val}")
            elif v_type == 2:
                # Print the value as a number or a hexadecimal string.
                val = self.pop()
                output = str(val) if not is_long else hex(val)
                print(output, end=" ")
                if p:
                    print(
                        f"\nNote F ({display_v}, {display_d}): Outputting {output}")
            elif v_type == 3:
                # Print the value as a character or a binary string.
                val = self.pop()
                output = chr(val) if not is_long else bin(val)
                print(output, end="")
                if p:
                    print(
                        f"\nNote F ({display_v}, {display_d}): Outputting {output}")

        # Note G handles organization and manipulation of the stack elements.
        elif isinstance(token, G_Note_Token):
            if v_type == 0:
                # Remove the top one or two elements.
                self.pop()
                if is_long:
                    self.pop()
                if p:
                    print(
                        f"Note G ({display_v}, {display_d}): Popped {'one' if not is_long else 'two'} element(s)")
            elif v_type == 1:
                # Wipe the stack or move the bottom element to the top.
                if not is_long:
                    self._data_stack.clear()
                    if p:
                        print(
                            f"Note G ({display_v}, {display_d}): Cleared the stack")
                else:
                    self.push(self._data_stack.pop(0))
                    if p:
                        print(
                            f"Note G ({display_v}, {display_d}): Moved stack bottom to top")
            elif v_type == 2:
                # Duplicate the top or the second element.
                val = self._data_stack[-1] if not is_long else self._data_stack[-2]
                self.push(val)
                if p:
                    print(
                        f"Note G ({display_v}, {display_d}): Duplicated {'top' if not is_long else 'second'} element {val}")
            elif v_type == 3:
                if not is_long:
                    # Swap the top two elements.
                    self._data_stack[-1], self._data_stack[-2] = self._data_stack[-2], self._data_stack[-1]
                    if p:
                        print(
                            f"Note G ({display_v}, {display_d}): Swapped top two elements")
                else:
                    # Rotate the top three elements.
                    a, b, c = self.pop(), self.pop(), self.pop()
                    self.push(b)
                    self.push(a)
                    self.push(c)
                    if p:
                        print(
                            f"Note G ({display_v}, {display_d}): Rotated top three elements")

        # Note A handles all control flow and jumping logic.
        elif isinstance(token, A_Note_Token):
            target = token.target_label
            val = self.pop()
            should_jump = False

            if v_type == 0:
                # Jump based on whether the value is zero.
                should_jump = (val == 0 if not is_long else val != 0)
                if p:
                    print(
                        f"Note A ({display_v}, {display_d}): Jump to '{target}' ({'zero' if not is_long else 'non-zero'} check) result: {should_jump}")
            elif v_type == 1:
                # Jump based on the sign of the value.
                should_jump = (val < 0 if not is_long else val > 0)
                if p:
                    print(
                        f"Note A ({display_v}, {display_d}): Jump to '{target}' ({'negative' if not is_long else 'positive'} check) result: {should_jump}")
            elif v_type == 2:
                # Jump if the top two values are equal or not.
                val2 = self.pop()
                should_jump = (val == val2 if not is_long else val != val2)
                if p:
                    print(
                        f"Note A ({display_v}, {display_d}): Jump to '{target}' ({'equality' if not is_long else 'inequality'} check) result: {should_jump}")
            elif v_type == 3:
                # Execute an unconditional jump.
                should_jump = True
                if p:
                    print(
                        f"Note A ({display_v}, {display_d}): Unconditional jump to '{target}'")

            if should_jump:
                self.instruction_pointer = self.labels[target] - 1

        # Note B handles logical comparisons and boolean operators.
        elif isinstance(token, B_Note_Token):
            b, a = self.pop(), self.pop()
            res = 0
            if v_type == 0:
                # Compare for equality or inequality.
                res = 1 if (a == b if not is_long else a != b) else 0
                if p:
                    print(
                        f"Note B ({display_v}, {display_d}): Comparison {a} {'==' if not is_long else '!='} {b} result: {res}")
            elif v_type == 1:
                # Compare for less than or less than or equal.
                res = 1 if (a < b if not is_long else a <= b) else 0
                if p:
                    print(
                        f"Note B ({display_v}, {display_d}): Comparison {a} {'<' if not is_long else '<='} {b} result: {res}")
            elif v_type == 2:
                # Compare for greater than or greater than or equal.
                res = 1 if (a > b if not is_long else a >= b) else 0
                if p:
                    print(
                        f"Note B ({display_v}, {display_d}): Comparison {a} {'>' if not is_long else '>='} {b} result: {res}")
            elif v_type == 3:
                # Perform logical AND or logical OR.
                res = 1 if (a and b if not is_long else a or b) else 0
                if p:
                    print(
                        f"Note B ({display_v}, {display_d}): Logical {'AND' if not is_long else 'OR'} result: {res}")
            self.push(res)

    def shutdown(self) -> None:
        # print("--- Finalizing Audio ---")
        time.sleep(1.0)
        self.audio_player.close()
        # print("--- Concert Ended ---")
