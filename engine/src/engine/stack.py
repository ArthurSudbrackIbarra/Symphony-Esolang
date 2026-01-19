import time
import math
import sys
import gc
from typing import List, Dict, Tuple, Union
from engine.tokens import (
    Base_Token,
    Start_Token,
    End_Token,
    Label_Token,
    Base_Note_Token,
    C_Note_Token,
    C_Sharp_Note_Token,
    D_Note_Token,
    D_Sharp_Note_Token,
    E_Note_Token,
    F_Note_Token,
    F_Sharp_Note_Token,
    G_Note_Token,
    G_Sharp_Note_Token,
    A_Note_Token,
    A_Sharp_Note_Token,
    B_Note_Token,
    Percussion_Token,
    Force_Duration_Token,
    Force_Octave_Token,
    Force_Velocity_Token,
    Force_Instrument_Token,
    Wait_Token,
    Wait_Beat_Token,
    Set_BPM_Token,
    Set_Resolution_Token,
    Set_Default_Duration_Token,
    Set_Default_Octave_Token,
    Set_Default_Velocity_Token,
    Set_Default_Instrument_Token,
    Add_Octave_Token,
    Add_Velocity_Token,
    Add_Duration_Token,
    Call_Token,
)
from engine.audio import Symphony_Audio


class Symphony_Stack_Print_Config:
    """Configuration for printing stack state."""

    def __init__(
        self, tokens: bool = False, instructions: bool = False, stack: bool = False
    ):
        self.tokens = tokens
        self.instructions = instructions
        self.stack = stack


# Default configuration constants.
DEFAULT_PRINT_CONFIG = Symphony_Stack_Print_Config()
DEFAULT_BPM = 120
DEFAULT_NOTE_OCTAVE = 3
DEFAULT_NOTE_DURATION_MS = 500
DEFAULT_NOTE_VELOCITY = 85
DEFAULT_NOTE_INSTRUMENT = 1

# 1 line = 1 beat.
DEFAULT_LINE_RESOLUTION = 1.0


class Symphony_Stack:
    """Implements the stack-based execution engine for Symphony."""

    def __init__(
        self, print_config: Symphony_Stack_Print_Config = DEFAULT_PRINT_CONFIG
    ):
        self.print_config = print_config
        self.audio_player = Symphony_Audio()

        self._data_stack: List[float] = []
        self.instruction_pointer: int = 0
        self.has_started = False
        self.bpm = DEFAULT_BPM

        # Resolution factor.
        # Defines how much of a beat 1 line represents.
        self.line_resolution = DEFAULT_LINE_RESOLUTION

        self.default_octave = DEFAULT_NOTE_OCTAVE
        self.default_duration = DEFAULT_NOTE_DURATION_MS
        self.default_velocity = DEFAULT_NOTE_VELOCITY
        self.default_instrument = DEFAULT_NOTE_INSTRUMENT
        self.forced_octave = None
        self.forced_duration = None
        self.forced_velocity = None
        self.forced_instrument = None
        self.octave_offset = 0
        self.duration_offset = 0
        self.velocity_offset = 0

        # Labels to store (Matrix_Reference, Row_Index) for cross-section jumping.
        self.labels: Dict[str, Tuple[List[List[Base_Token]], int]] = {}

        # Sections store named matrices for call/return functionality.
        self.sections: Dict[str, List[List[Base_Token]]] = {}

        # (Matrix, Return_IP, Remaining_Repeats).
        self.call_stack: List[Tuple[List[List[Base_Token]], int, int]] = []

        self.current_matrix: List[List[Base_Token]] = []
        self.current_repeats: int = 1

    def push(self, value):
        self._data_stack.append(value)

    def pop(self):
        if not self.is_empty():
            return self._data_stack.pop()
        raise IndexError("The stack is empty!")

    def is_empty(self):
        return len(self._data_stack) == 0

    def _build_note_cache(
        self, matrix: List[List[Base_Token]]
    ) -> List[List[Base_Note_Token | Percussion_Token]]:
        """
        Pre-scans the matrix to create a fast-access list of note tokens.
        This prevents iterating and filtering lists during the live performance.
        """
        cache = []
        for row in matrix:
            # Filter for notes once, before the music starts.
            notes = [
                t for t in row if isinstance(t, (Base_Note_Token, Percussion_Token))
            ]
            cache.append(notes)
        return cache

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
            else:
                # time.sleep(0) releases the GIL.
                # This allows the Audio Scheduler thread to process note-offs
                # without being starved by this busy-wait loop.
                time.sleep(0)

    def reset(self):
        """Resets the stack and execution state."""
        self._data_stack.clear()
        self.instruction_pointer = 0
        self.has_started = False
        self.bpm = DEFAULT_BPM
        self.line_resolution = DEFAULT_LINE_RESOLUTION
        self.default_octave = DEFAULT_NOTE_OCTAVE
        self.default_duration = DEFAULT_NOTE_DURATION_MS
        self.default_velocity = DEFAULT_NOTE_VELOCITY
        self.default_instrument = DEFAULT_NOTE_INSTRUMENT
        self.forced_octave = None
        self.forced_duration = None
        self.forced_velocity = None
        self.forced_instrument = None
        self.octave_offset = 0
        self.duration_offset = 0
        self.velocity_offset = 0
        self.labels.clear()
        self.sections.clear()
        self.call_stack.clear()
        self.current_matrix = []
        self.current_repeats = 1

    def set_print_config(self, config: Symphony_Stack_Print_Config):
        """Updates the print configuration."""
        self.print_config = config

    def _apply_note_defaults(self, note: Union[Base_Note_Token, Percussion_Token]):
        """Helper to apply forced or default values to a note/percussion token."""
        if isinstance(note, Base_Note_Token):
            # Octave.
            if self.forced_octave is not None:
                note.octave = self.forced_octave
            else:
                base_octave = (
                    note.octave if note.octave is not None else self.default_octave
                )
                note.octave = max(0, min(8, base_octave + self.octave_offset))

            # Instrument.
            if self.forced_instrument is not None:
                note.instrument_id = self.forced_instrument
            else:
                note.instrument_id = (
                    note.instrument_id
                    if note.instrument_id is not None
                    else self.default_instrument
                )

        # Duration.
        if self.forced_duration is not None:
            note.duration_ms = self.forced_duration
        else:
            base_duration = (
                note.duration_ms
                if note.duration_ms is not None
                else self.default_duration
            )
            note.duration_ms = max(0, base_duration + self.duration_offset)

        # Velocity.
        if self.forced_velocity is not None:
            note.velocity = self.forced_velocity
        else:
            base_velocity = (
                note.velocity if note.velocity is not None else self.default_velocity
            )
            note.velocity = max(0, min(127, base_velocity + self.velocity_offset))

    def _dispatch_instruction(self, token: Base_Token) -> Tuple[float, float]:
        """
        Executes the logic of a single token.
        Returns (added_wait_seconds, added_wait_beats).
        Does NOT handle Start/End tokens.
        """
        p = self.print_config.instructions

        # --- Settings & Configuration ---
        if isinstance(token, Set_BPM_Token):
            self.bpm = token.bpm
            if p:
                print(f"  BPM Set To: {token.bpm if token.bpm is not None else 'Off'}")

        elif isinstance(token, Set_Default_Octave_Token):
            self.default_octave = token.octave
            if p:
                print(f"  Default Octave Set To: {token.octave}")

        elif isinstance(token, Set_Default_Duration_Token):
            self.default_duration = token.duration_ms
            if p:
                print(f"  Default Duration Set To: {token.duration_ms} Milliseconds")

        elif isinstance(token, Set_Default_Velocity_Token):
            self.default_velocity = token.velocity
            if p:
                print(f"  Default Velocity Set To: {token.velocity}")

        elif isinstance(token, Set_Default_Instrument_Token):
            self.default_instrument = token.instrument_id
            if p:
                print(f"  Default Instrument Set To: {token.instrument_id}")

        # --- Forces ---
        elif isinstance(token, Force_Octave_Token):
            self.forced_octave = token.octave
            if p:
                print(
                    f"  Force Octave {'On: ' + str(token.octave) if token.enable else 'Off'}"
                )

        elif isinstance(token, Force_Duration_Token):
            self.forced_duration = token.duration_ms
            if p:
                print(
                    f"  Force Duration {'On: ' + str(token.duration_ms) if token.enable else 'Off'}"
                )

        elif isinstance(token, Force_Velocity_Token):
            self.forced_velocity = token.velocity
            if p:
                print(
                    f"  Force Velocity {'On: ' + str(token.velocity) if token.enable else 'Off'}"
                )

        elif isinstance(token, Force_Instrument_Token):
            self.forced_instrument = token.instrument_id
            if p:
                print(
                    f"  Force Instrument {'On: ' + str(token.instrument_id) if token.enable else 'Off'}"
                )

        # --- Adds ---
        elif isinstance(token, Add_Octave_Token):
            self.octave_offset += token.offset
            if p:
                print(
                    f"  Octave Offset Adjusted By: {token.offset} | New Offset: {self.octave_offset}"
                )

        elif isinstance(token, Add_Velocity_Token):
            self.velocity_offset += token.offset
            if p:
                print(
                    f"  Velocity Offset Adjusted By: {token.offset} | New Offset: {self.velocity_offset}"
                )

        elif isinstance(token, Add_Duration_Token):
            self.duration_offset += token.offset
            if p:
                print(
                    f"  Duration Offset Adjusted By: {token.offset} | New Offset: {self.duration_offset}"
                )

        # --- Timing ---
        elif isinstance(token, Wait_Token):
            if p:
                print(f"  Added Wait: {token.duration_ms} Milliseconds")
            return token.duration_ms / 1000.0, 0.0

        elif isinstance(token, Wait_Beat_Token):
            if p:
                print(f"  Added Wait: {token.beat_count} Beats")
            return 0.0, token.beat_count

        elif isinstance(token, Set_Resolution_Token):
            if token.resolution > 0:
                self.line_resolution = 1.0 / token.resolution
                if p:
                    print(
                        f"  Line Resolution Set To 1/{token.resolution} (Each Line = {self.line_resolution} Beats)"
                    )
            else:
                if p:
                    print("  Invalid resolution value; must be > 0.")

        # --- Call (Functions) ---
        elif isinstance(token, Call_Token):
            if token.section_name in self.sections:
                if p:
                    print(
                        f"  Calling Section: {token.section_name} ({token.repeat_count}x)"
                    )

                # Save current context to return to later.
                # We save IP as it is, because the loop will increment it upon return.
                self.call_stack.append(
                    (
                        self.current_matrix,
                        self.instruction_pointer,
                        self.current_repeats,
                    )
                )

                # Switch to new context.
                self.current_matrix = self.sections[token.section_name]

                # Set to -1 because the loop increments it to 0 immediately after dispatch.
                self.instruction_pointer = -1
                self.current_repeats = token.repeat_count
            else:
                if p:
                    print(f"  Error: Section '{token.section_name}' not found.")

        # --- Logic (Notes C-B) + Percussion (No Logic Yet...) ---
        elif isinstance(token, Base_Note_Token):
            if not token.ignore_instruction:
                extra_input_time = self._process_note_instruction(token)
                return extra_input_time, 0.0

        return 0.0, 0.0

    def run_single_instruction(self, token: Base_Token):
        """Runs a single token immediately."""
        if self.print_config.tokens:
            print(f"  Processing Token: {token}")

        # 1. Handle Audio immediately (if it's a note).
        if isinstance(token, (Base_Note_Token, Percussion_Token)):
            self._apply_note_defaults(token)
            if not token.mute:
                self.audio_player.play([token])

        # Start the background thread responsible for handling note durations.
        self.audio_player.start_scheduler()

        # 2. Execute logic.
        # We ignore the returned wait times in live mode (or you could time.sleep them).
        try:
            self._dispatch_instruction(token)
        except Exception as e:
            print(f"  Runtime Error: {e}")

        # 3. Print stack state.
        if self.print_config.stack:
            print(f"  Stack: {self._data_stack} | IP: {self.instruction_pointer}")

        # Stop the background thread responsible for handling note durations.
        self.audio_player.stop_scheduler()

    def run_score(
        self,
        matrix: List[List[Base_Token]],
        sections: Dict[str, List[List[Base_Token]]],
    ) -> None:
        """Executes a full Symphony score matrix with section support."""
        self.sections = sections
        self.current_matrix = matrix
        self.current_repeats = 1

        # Map labels across ALL matrices (Main + Sections).
        self.labels.clear()

        def map_matrix_labels(m):
            for r_idx, r in enumerate(m):
                for t in r:
                    if isinstance(t, Label_Token):
                        self.labels[t.label_name] = (m, r_idx)

        # Map the main matrix.
        map_matrix_labels(self.current_matrix)

        # Map all section matrices.
        for s_name, s_matrix in self.sections.items():
            map_matrix_labels(s_matrix)

        # Check for [start] token (search main matrix only).
        if not any(
            any(isinstance(t, Start_Token) for t in row) for row in self.current_matrix
        ):
            raise ValueError("No [start] instruction found.")

        start_time = time.perf_counter()
        current_beat_cursor = 0.0
        self.instruction_pointer = 0

        # OPTIMIZATION: Build the Note Cache.
        # We create a parallel list where index i contains only the notes for matrix[i].
        self.note_cache = self._build_note_cache(self.current_matrix)

        # OPTIMIZATION: Disable Garbage Collection.
        # This prevents random "stutters" during playback.
        # We will re-enable it when the score finishes.
        gc.disable()

        # Start the background thread responsible for handling note durations.
        self.audio_player.start_scheduler()

        # Performance loop.
        try:
            while True:
                # Break condition: end of current matrix.
                if self.instruction_pointer >= len(self.current_matrix):
                    # Should we repeat this section?
                    # Don't break, just continue from top of section.
                    if self.current_repeats > 1:
                        self.current_repeats -= 1
                        self.instruction_pointer = 0
                    elif self.call_stack:
                        # Return to caller.
                        (
                            self.current_matrix,
                            self.instruction_pointer,
                            self.current_repeats,
                        ) = self.call_stack.pop()

                        # Move to the next line after the [call].
                        self.instruction_pointer += 1

                        if self.instruction_pointer >= len(self.current_matrix):
                            # Check if parent also needs to pop/repeat.
                            continue
                    else:
                        # Truly the end of the main score.
                        break

                if self.instruction_pointer >= len(self.current_matrix):
                    break

                row = self.current_matrix[self.instruction_pointer]

                # Fetch pre-cached notes for this specific line
                cached_notes = self.note_cache[self.instruction_pointer]

                # Execute line logic.
                extra_wait_sec, extra_wait_beats = self.execute_line(row, cached_notes)

                # Lines that are "meta" (labels, calls...) don't consume a beat.
                is_meta_line = len(row) == 1 and isinstance(
                    row[0], (Label_Token, Call_Token)
                )

                if self.has_started and not is_meta_line:
                    line_duration_sec = 0.0

                    # Only calculate beat-based duration if BPM is defined (not set to 'off' by the user).
                    if self.bpm is not None:
                        # Calculate the 'base cost' of this line in beats.
                        line_cost_beats = self.line_resolution

                        # Add any explicit waits (example: [wait-beat 2]).
                        total_beats_for_line = line_cost_beats + extra_wait_beats

                        # Calculate duration using the formula: Beats * (60 / BPM)
                        line_duration_sec = total_beats_for_line * (60.0 / self.bpm)

                    # Always add explicit second waits (example: [wait 1000]),
                    line_duration_sec += extra_wait_sec

                    # Update our "Ideal Clock".
                    current_beat_cursor += line_duration_sec

                    # Perform the wait.
                    # (If both BPM is None and no [wait] macro exists, this is 0ms)
                    self._precise_wait(start_time, current_beat_cursor)

                # Print stack state.
                if self.print_config.stack:
                    print(
                        f"  Stack: {self._data_stack} | IP: {self.instruction_pointer}"
                    )

                self.instruction_pointer += 1

        except KeyboardInterrupt:
            print("  --- Performance Interrupted ---")

        finally:
            # Enable Garbage Collection again.
            gc.enable()

            # Clear cached notes (to free memory).
            self.note_cache.clear()

            # Stop the background thread responsible for handling note durations.
            self.audio_player.stop_scheduler()

    def execute_line(
        self,
        row: List[Base_Token],
        cached_notes: Union[List[Base_Note_Token | Percussion_Token], None] = None,
    ) -> Tuple[float, float]:
        """Processes a full line of tokens in Score Mode. Uses cached_notes if provided to skip filtering."""
        p = self.print_config.instructions
        total_wait = 0.0
        total_beats = 0.0

        # We use the pre-calculated list. No list comprehensions, no searching.
        if self.has_started and cached_notes:
            # Apply defaults.
            for note in cached_notes:
                self._apply_note_defaults(note)

            # Send to audio engine immediately.
            # The audio player will automatically handle note-off events in the background.
            # Muted notes will be ignored and not played.
            self.audio_player.play(cached_notes)

        # Sequential logic processing.
        for token in row:
            if self.print_config.tokens:
                print(f"  Processing Token: {token}")

            # Handle Flow Control (Start/End) explicitly here.
            if isinstance(token, Start_Token):
                if not self.has_started:
                    self.has_started = True
                    if p:
                        print("  --- Performance Started ---")
                # Done with this token.
                continue

            if not self.has_started:
                # Skip everything else if not started.
                continue

            if isinstance(token, End_Token):
                self.has_started = False
                self.call_stack.clear()
                self.instruction_pointer = sys.maxsize
                if p:
                    print("  --- Performance Ended ---")
                return 0.0, 0.0

            # 3. Handle everything else via the shared dispatcher.
            w_s, w_b = self._dispatch_instruction(token)
            total_wait += w_s
            total_beats += w_b

        return total_wait, total_beats

    def _process_note_instruction(self, token: Base_Note_Token) -> float:
        """
        Logic for notes C through B based on Pitch, Velocity, and Duration.
        Returns extra input time in seconds (if any).
        """

        # Track input time for accurate timing compensation.
        input_start_time = input_end_time = time.perf_counter()

        raw_o = token.octave
        raw_v = token.velocity
        raw_d = token.duration_ms

        # By this time, all defaults/forces have been applied.
        # token.octave, token.velocity, token.duration_ms are all set.
        assert raw_v is not None
        assert raw_d is not None
        assert raw_o is not None

        if raw_v <= 40:
            v_label = "Pianissimo"
            v_type = 0
        elif raw_v <= 65:
            v_label = "Piano"
            v_type = 1
        elif raw_v <= 90:
            # Default.
            v_label = "Mezzo-Piano"
            v_type = 2
        elif raw_v <= 110:
            v_label = "Mezzo-Forte"
            v_type = 3
        else:
            v_label = "Fortissimo"
            v_type = 4

        p = self.print_config.instructions
        note_prefix = f"Note {token.pitch.value}{raw_o}"

        # Classify duration as Staccato (short) or Tenuto (long).
        is_long = raw_d >= 600
        display_d = (
            f"Duration=Tenuto({raw_d})" if is_long else f"Duration=Staccato({raw_d})"
        )
        display_v = f"Velocity={v_label}({raw_v})"

        # --- NOTE C: THE FOUNDATION (Constants) ---
        # Note C pushes primitive numbers to the stack.
        if isinstance(token, C_Note_Token) or isinstance(token, C_Sharp_Note_Token):
            if v_type == 0:
                # Staccato: Push negative one.
                # Tenuto: Push negative zero point one.
                val = -1.0 if not is_long else -0.1
                self.push(val)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): pushed {val} to stack"
                    )

            elif v_type == 1:
                # Staccato: Push zero point one.
                # Tenuto: Push zero point zero one.
                val = 0.1 if not is_long else 0.01
                self.push(val)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): pushed {val} to stack"
                    )

            elif v_type == 2:
                # Staccato: Push one.
                # Tenuto: Push zero.
                val = 1.0 if not is_long else 0.0
                self.push(val)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): pushed {val} to stack"
                    )

            elif v_type == 3:
                # Staccato: Push ten.
                # Tenuto: Push one hundred.
                val = 10.0 if not is_long else 100.0
                self.push(val)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): pushed {val} to stack"
                    )

            elif v_type == 4:
                # Staccato: Push the value of PI.
                # Tenuto: Push the value of e (Euler's number).
                val = 3.14159 if not is_long else 2.71828
                self.push(val)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): pushed {val} to stack"
                    )

        # --- NOTE D: THE ARTISAN (Basic Arithmetic) ---
        # Note D performs mathematical operations between two numbers.
        elif isinstance(token, D_Note_Token) or isinstance(token, D_Sharp_Note_Token):
            if v_type == 0:
                # Staccato: Increment top value by 1.
                # Tenuto: Decrement top value by 1.
                val = self.pop()
                res = val + 1.0 if not is_long else val - 1.0
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {'incremented' if not is_long else 'decremented'} {val} to {res}"
                    )

            elif v_type == 1:
                # Staccato: Multiply top two elements.
                # Tenuto: Divide top two elements.
                a, b = self.pop(), self.pop()
                res = a * b if not is_long else a / b
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {'multiplied' if not is_long else 'divided'} {a} and {b} result: {res}"
                    )

            elif v_type == 2:
                # Staccato: Add top two elements (The most common operation).
                # Tenuto: Subtract top two elements (a - b).
                a, b = self.pop(), self.pop()
                res = a + b if not is_long else a - b
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {'added' if not is_long else 'subtracted'} {a} and {b} result: {res}"
                    )

            elif v_type == 3:
                # Staccato: Perform Root (a^(1/b)).
                # Tenuto: Perform Power (a^b).
                a, b = self.pop(), self.pop()
                res = a ** (1 / b) if not is_long else a ** b
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {'root' if not is_long else 'power'} {a} and {b} result: {res}"
                    )

            elif v_type == 4:
                # Staccato: Modulo Division (a % b).
                # Tenuto: Floor Division (a // b).
                a, b = self.pop(), self.pop()
                res = a % b if not is_long else a // b
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {'modulo' if not is_long else 'floor'} division of {a} and {b} result: {res}"
                    )

        # --- NOTE E: THE TRANSFORMER (Bitwise & Unary) ---
        # Note E transforms single values or performs integer bitwise operations.
        elif isinstance(token, E_Note_Token):
            if v_type == 0:
                # Staccato: Round down (Floor).
                # Tenuto: Round up (Ceil).
                val = self.pop()
                if not is_long:
                    res = math.floor(val)
                    op = "floored"
                else:
                    res = math.ceil(val)
                    op = "ceiled"
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {op} {val} to {res}"
                    )

            elif v_type == 1:
                # Staccato: Bitwise AND.
                # Tenuto: Bitwise OR.
                a, b = int(self.pop()), int(self.pop())
                if not is_long:
                    res = a & b
                    op = "AND"
                else:
                    res = a | b
                    op = "OR"
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): bitwise {op} on {a}, {b} result: {res}"
                    )

            elif v_type == 2:
                # Staccato: Absolute value (The most common transformation).
                # Tenuto: Negate sign (val * -1).
                val = self.pop()
                if not is_long:
                    res = abs(val)
                    op = "absolute value"
                else:
                    res = -val
                    op = "negated"
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {op} of {val} is {res}"
                    )

            elif v_type == 3:
                # Staccato: Bitwise XOR.
                # Tenuto: Bitwise NOT.
                if not is_long:
                    a, b = int(self.pop()), int(self.pop())
                    res = a ^ b
                    msg = f"bitwise XOR on {a}, {b} result: {res}"
                else:
                    a = int(self.pop())
                    res = ~a
                    msg = f"bitwise NOT on {a} result: {res}"
                self.push(res)
                if p:
                    print(f"  {note_prefix} ({display_v}, {display_d}): {msg}")

            elif v_type == 4:
                # Staccato: Square root.
                # Tenuto: Natural Logarithm (ln).
                val = self.pop()
                if not is_long:
                    res = val**0.5
                    op = "square root"
                else:
                    res = math.log(val)
                    op = "natural log"
                self.push(res)
                if p:
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): {op} of {val} is {res}"
                    )

        # --- NOTE F: THE VOICE (Input/Output) ---
        # Note F handles input and output operations (I/O).
        elif isinstance(token, (F_Note_Token, F_Sharp_Note_Token)):
            if v_type == 0:
                # Staccato: Read single digit (0-9).
                # Tenuto: Read single ASCII character.
                if not is_long:
                    inp = input("\n[Input Digit 0-9]: ").strip()
                    val = float(inp[0]) if inp else 0.0
                else:
                    inp = input("\n[Input ASCII Char]: ")
                    val = float(ord(inp[0])) if inp else 0.0
                self.push(val)

                # Compensate for input time in timing calculations.
                input_end_time = time.perf_counter()

                if p:
                    print(f"  {note_prefix} ({display_v}, {display_d}): captured {val}")

            elif v_type == 1:
                # Staccato: Read a full floating point number.
                # Tenuto: Print top value as Fixed-Point (2 decimal places).
                if not is_long:
                    inp = input("\n[Input Number]: ").strip()
                    try:
                        val = float(inp)
                    except ValueError:
                        val = 0.0
                    self.push(val)
                    msg = f"captured {val}"

                    # Compensate for input time in timing calculations.
                    input_end_time = time.perf_counter()
                else:
                    val = self.pop()
                    output = f"{val:.2f}"
                    print(output, end=" ", flush=True)
                    msg = f"outputted {output}"
                if p:
                    print(f"\n  {note_prefix} ({display_v}, {display_d}): {msg}")

            elif v_type == 2:
                # Staccato: Print as ASCII character.
                # Tenuto: Print as raw number.
                val = self.pop()
                if not is_long:
                    try:
                        output = chr(int(val))
                    except (ValueError, OverflowError):
                        output = "?"
                    print(output, end="", flush=True)
                else:
                    output = str(val)
                    print(output, end=" ", flush=True)
                if p:
                    # Added a space before 'outputted' for cleaner debug logs
                    print(
                        f"\n  {note_prefix} ({display_v}, {display_d}): outputted {output}"
                    )

            elif v_type == 3:
                # Staccato: Print a Space (" ").
                # Tenuto: Print a Newline ("\n").
                output = " " if not is_long else "\n"
                print(output, end="", flush=True)
                if p:
                    label = "space" if not is_long else "newline"
                    print(
                        f"\n  {note_prefix} ({display_v}, {display_d}): outputted {label}"
                    )

            elif v_type == 4:
                # Staccato: Print as Hexadecimal.
                # Tenuto: Print as Binary.
                val = int(self.pop())
                output = hex(val) if not is_long else bin(val)
                print(output, end=" ", flush=True)
                if p:
                    print(
                        f"\n  {note_prefix} ({display_v}, {display_d}): outputted {output}"
                    )

        # --- NOTE G: THE CONDUCTOR (Stack Management) ---
        # Note G manipulates the order and size of the stack.
        elif isinstance(token, G_Note_Token) or isinstance(token, G_Sharp_Note_Token):
            if v_type == 0:
                # Staccato: Clear the entire stack.
                # Tenuto: Drop the top two elements.
                if not is_long:
                    self._data_stack.clear()
                    msg = "cleared the entire stack"
                else:
                    self.pop()
                    self.pop()
                    msg = "dropped top two elements"
                if p:
                    print(f"  {note_prefix} ({display_v}, {display_d}): {msg}")

            elif v_type == 1:
                # Staccato: Rotate top three (a b c -> b c a).
                # Tenuto: Nip (Remove the second element, keep the top).
                if not is_long:
                    a, b, c = self.pop(), self.pop(), self.pop()
                    self.push(b)
                    self.push(a)
                    self.push(c)
                    msg = "rotated top three"
                else:
                    top = self.pop()
                    self.pop()
                    self.push(top)
                    msg = "nipped (removed second element)"
                if p:
                    print(f"  {note_prefix} ({display_v}, {display_d}): {msg}")

            elif v_type == 2:
                # Staccato: Duplicate top element (The most common management op).
                # Tenuto: Drop top element.
                if not is_long:
                    val = self._data_stack[-1]
                    self.push(val)
                    msg = f"duplicated {val}"
                else:
                    val = self.pop()
                    msg = f"dropped {val}"
                if p:
                    print(f"  {note_prefix} ({display_v}, {display_d}): {msg}")

            elif v_type == 3:
                # Staccato: Swap top two elements.
                # Tenuto: Over (Copy 2nd element to top).
                if not is_long:
                    self._data_stack[-1], self._data_stack[-2] = (
                        self._data_stack[-2],
                        self._data_stack[-1],
                    )
                    msg = "swapped top two"
                else:
                    val = self._data_stack[-2]
                    self.push(val)
                    msg = f"copied {val} to top (Over)"
                if p:
                    print(f"  {note_prefix} ({display_v}, {display_d}): {msg}")

            elif v_type == 4:
                # Staccato: Tuck (Copy top and insert below 2nd: a b -> a b a).
                # Tenuto: Roll (Move bottom-most element to the top).
                if not is_long:
                    top = self.pop()
                    next_val = self.pop()
                    self.push(top)
                    self.push(next_val)
                    self.push(top)
                    msg = "tucked top element below second"
                else:
                    val = self._data_stack.pop(0)
                    self.push(val)
                    msg = "moved stack bottom to top"
                if p:
                    print(f"  {note_prefix} ({display_v}, {display_d}): {msg}")

        # --- NOTE A: THE NAVIGATOR (Control Flow) ---
        # Note A jumps to labels.
        elif isinstance(token, A_Note_Token) or isinstance(token, A_Sharp_Note_Token):
            target = token.target_label
            should_jump = False
            jump_type = ""

            if v_type == 0:
                # Staccato: Jump if zero.
                # Tenuto: Jump if not zero.
                val = self.pop()
                should_jump = val == 0.0 if not is_long else val != 0.0
                jump_type = "zero" if not is_long else "non-zero"

            elif v_type == 1:
                # Staccato: Jump if positive (> 0).
                # Tenuto: Jump if negative (< 0).
                val = self.pop()
                should_jump = val > 0.0 if not is_long else val < 0.0
                jump_type = "positive" if not is_long else "negative"

            elif v_type == 2:
                # Staccato: Unconditional jump.
                if not is_long:
                    should_jump = True
                    jump_type = "unconditional"
                else:
                    # Tenuto: Jump to previous label IN THE CURRENT MATRIX.
                    current_ip = self.instruction_pointer
                    prev_label_name = ""
                    prev_label_row = -1

                    for label_name, (l_matrix, l_row) in self.labels.items():
                        # Only look for labels within the same section/matrix we are currently playing.
                        if l_matrix is self.current_matrix and l_row < current_ip:
                            if l_row > prev_label_row:
                                prev_label_name = label_name
                                prev_label_row = l_row

                    if prev_label_row != -1:
                        self.instruction_pointer = prev_label_row - 1
                        if p:
                            print(
                                f"  {note_prefix} ({display_v}, {display_d}): jumped to previous label '{prev_label_name}'"
                            )
                    else:
                        if p:
                            print(
                                f"  {note_prefix} ({display_v}, {display_d}): no previous label found in this section"
                            )

                    # Exit early as we handled the IP change.
                    return input_end_time - input_start_time

            elif v_type == 3:
                # Staccato: Jump if top two are equal.
                # Tenuto: Jump if unequal.
                a, b = self.pop(), self.pop()
                should_jump = a == b if not is_long else a != b
                jump_type = "equality" if not is_long else "inequality"

            elif v_type == 4:
                # Staccato: Jump if a > b.
                # Tenuto: Jump if a < b.
                a, b = self.pop(), self.pop()
                should_jump = a > b if not is_long else a < b
                jump_type = f"comparison: {a} {'greater than' if not is_long else 'less than'} {b}"

            # --- Execution of Targeted Jumps ---
            if target in self.labels:
                if should_jump:
                    target_matrix, target_row = self.labels[target]
                    # Switch the active matrix context and the pointer.
                    self.current_matrix = target_matrix
                    self.instruction_pointer = target_row - 1

                if p:
                    status = "jumped" if should_jump else "skipped"
                    print(
                        f"  {note_prefix} ({display_v}, {display_d}): jump to '{target}' ({jump_type}) result: {status}"
                    )
            else:
                if p:
                    msg = (
                        "no target label specified"
                        if target is None
                        else f"label '{target}' not found"
                    )
                    print(f"  {note_prefix} ({display_v}, {display_d}): {msg}")

        # --- NOTE B: THE CRITIC (Logic/Comparison) ---
        # Note B compares values and pushes 1.0 (True) or 0.0 (False) onto the stack.
        elif isinstance(token, B_Note_Token):
            a, b = self.pop(), self.pop()
            res = False
            op = ""

            if v_type == 0:
                # Staccato: Proximity (Are they within 1.0 of each other?)
                # Tenuto: Precision (Are they within 0.01 of each other?)
                diff = abs(a - b)
                if not is_long:
                    res = diff <= 1.0
                    op = "is within 1.0 of"
                else:
                    res = diff <= 0.01
                    op = "is nearly equal to (0.01 tolerance)"

            elif v_type == 1:
                # Staccato: Less than.
                # Tenuto: Less than or equal.
                if not is_long:
                    res = a < b
                    op = "<"
                else:
                    res = a <= b
                    op = "<="

            elif v_type == 2:
                # Staccato: Equality.
                # Tenuto: Inequality.
                if not is_long:
                    res = a == b
                    op = "=="
                else:
                    res = a != b
                    op = "!="

            elif v_type == 3:
                # Staccato: Greater than.
                # Tenuto: Greater than or equal.
                if not is_long:
                    res = a > b
                    op = ">"
                else:
                    res = a >= b
                    op = ">="

            elif v_type == 4:
                # Staccato: Logical AND (Both are non-zero).
                # Tenuto: Logical OR (Either is non-zero).
                # Note: This is logical, not bitwise (handled by Note E).
                if not is_long:
                    res = bool(a) and bool(b)
                    op = "AND"
                else:
                    res = bool(a) or bool(b)
                    op = "OR"

            result_val = 1.0 if res else 0.0
            self.push(result_val)
            if p:
                print(
                    f"  {note_prefix} ({display_v}, {display_d}): logic {a} {op} {b} result: {result_val}"
                )

        # --- DRUMS: PERCUSSION (No Logic Yet) ---
        elif isinstance(token, Percussion_Token):
            if p:
                print(
                    f"  {note_prefix} (Drum Hit: {token.note_number}, {display_v}, {display_d}): no instruction effect"
                )

        # Return any input time taken.
        return input_end_time - input_start_time

    def refresh_audio_player(self) -> None:
        """Refreshes audio resources (e.g., after a device change)."""
        self.audio_player.refresh_audio_player()

    def close_audio_player(self) -> None:
        """Cleans up audio resources."""
        self.audio_player.close_audio_player()
