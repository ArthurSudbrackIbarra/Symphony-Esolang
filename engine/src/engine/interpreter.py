import time
import math
from typing import Callable
from functools import reduce
import operator
import sys
import gc
from typing import List, Dict, Tuple, Union
from engine.constants import INTERPRETER_MAIN_SECTION_NAME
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
    Exit_Token,
)
from engine.audio import Symphony_Audio


class Stack:
    """
    A standard stack data structure (LIFO - Last In, First Out).
    """

    def __init__(self):
        self._items: List[float] = []

    def size(self) -> int:
        """Return the current size of the stack."""
        return len(self._items)

    def set_contents(self, values: List[float]):
        """Set the entire contents of the stack."""
        self._items = values[:]

    def get_index(self, index: int) -> float:
        """Get the value at a specific index in the stack."""
        if 0 <= index < len(self._items):
            return self._items[index]
        else:
            raise IndexError("Stack index out of range.")

    def set_index(self, index: int, value: float):
        """Set the value at a specific index in the stack."""
        if index == 0 and len(self._items) == 0:
            self._items.append(value)
        elif 0 <= index < len(self._items):
            self._items[index] = value
        else:
            raise IndexError("Stack index out of range.")

    def push(self, value: float):
        """Push a value onto the top of the stack."""
        self._items.append(value)

    def push_bottom(self, value: float):
        """Push a value onto the bottom of the stack."""
        self._items.insert(0, value)

    def pop(self) -> float:
        """Pop a value from the top of the stack."""
        if not self.is_empty():
            return self._items.pop()
        raise IndexError("The stack is empty.")

    def pop_bottom(self) -> float:
        """Pop a value from the bottom of the stack."""
        if not self.is_empty():
            return self._items.pop(0)
        raise IndexError("The stack is empty.")

    def pop_all(self) -> List[float]:
        """
        Remove and return all items from the stack, in order.
        Older items come first.
        """
        all_items = self._items[:]
        self._items.clear()
        return all_items

    def peek(self) -> float:
        """Peek at the top item of the stack without removing it."""
        if not self.is_empty():
            return self._items[-1]
        raise IndexError("The stack is empty.")

    def peek_bottom(self) -> float:
        """Peek at the bottom item of the stack without removing it."""
        if not self.is_empty():
            return self._items[0]
        raise IndexError("The stack is empty.")

    def peek_all(self) -> List[float]:
        """
        Return all items from the stack without removing them.
        Older items come first.
        """
        return self._items[:]

    def is_empty(self) -> bool:
        """Check if the stack is empty."""
        return len(self._items) == 0

    def reverse(self):
        """Reverse the order of items in the stack."""
        self._items.reverse()

    def clear(self):
        """Clear all items from the stack."""
        self._items.clear()

    def __repr__(self):
        return str(self._items)


class Symphony_Interpreter_Print_Config:
    """Configuration for printing during interpretation."""

    def __init__(
        self, tokens: bool = False, instructions: bool = False, stacks: bool = False
    ):
        self.tokens = tokens
        self.instructions = instructions
        self.stacks = stacks


# Default configuration constants.
DEFAULT_PRINT_CONFIG = Symphony_Interpreter_Print_Config()
DEFAULT_BPM = 120
DEFAULT_NOTE_OCTAVE = 3
DEFAULT_NOTE_DURATION_MS = 500
DEFAULT_NOTE_VELOCITY = 85
DEFAULT_NOTE_INSTRUMENT = 1

# 1 line = 1 beat.
DEFAULT_LINE_RESOLUTION = 1.0


class Symphony_Interpreter:
    """Interpreter for executing Symphony language scores."""

    def __init__(
        self, print_config: Symphony_Interpreter_Print_Config = DEFAULT_PRINT_CONFIG
    ):
        self.print_config = print_config
        self.audio_player = Symphony_Audio()

        # Initialize with one empty stack at index 0.
        self.stacks = [Stack()]
        self.current_stack_index = 0

        self.instruction_pointer = 0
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
        # Each section has its own label dictionary.
        self.labels: Dict[str, Dict[str, Tuple[List[List[Base_Token]], int]]] = {}

        # Sections store named matrices for call/return functionality.
        self.sections: Dict[str, List[List[Base_Token]]] = {}

        # Note caches for fast access during performance.
        self.current_notes_cache: List[List[Base_Note_Token | Percussion_Token]] = []
        self.section_notes_cache: Dict[
            str, List[List[Base_Note_Token | Percussion_Token]]
        ] = {}

        # (Matrix, Section_Name, Return_IP, Remaining_Repeats, Notes_Cache)
        self.call_stack: List[
            Tuple[
                List[List[Base_Token]],
                str,
                int,
                int,
                List[List[Base_Note_Token | Percussion_Token]],
            ]
        ] = []

        self.current_matrix: List[List[Base_Token]] = []
        self.current_section = INTERPRETER_MAIN_SECTION_NAME
        self.current_repeats = 1

        # For detecting stack changes (to avoid redundant prints).
        self.last_stacks_repr = ""

    @property
    def act_stk(self) -> Stack:
        """Helper to get the currently active/selected stack."""
        return self.stacks[self.current_stack_index]

    def move_right(self):
        """Moves the active stack pointer to the right, creating a new stack if necessary."""
        self.current_stack_index += 1
        if self.current_stack_index >= len(self.stacks):
            self.stacks.append(Stack())

    def move_left(self):
        """Moves the active stack pointer to the left, raising an error if already at the leftmost stack."""
        if self.current_stack_index > 0:
            self.current_stack_index -= 1
        else:
            raise IndexError("Cannot move left; already at the leftmost stack.")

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
        # Reset to initial state: one empty stack at index 0.
        self.stacks = [Stack()]
        self.current_stack_index = 0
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
        self.current_notes_cache.clear()
        self.section_notes_cache.clear()
        self.call_stack.clear()
        self.current_matrix.clear()
        self.current_section = INTERPRETER_MAIN_SECTION_NAME
        self.current_repeats = 1
        self.last_stacks_repr = ""

    def get_stacks_representation(self) -> str:
        """
        Returns a string representation of stacks vertically with aligned brackets
        and dynamic width pointers.
        """
        if not self.stacks or all(stack.is_empty() for stack in self.stacks):
            # Return an empty string if there are no stacks or all are empty.
            return ""

        output = []

        # Prepare data and determine the global maximum width of values.
        all_data = [stack.peek_all() for stack in self.stacks]
        max_height = max(len(d) for d in all_data) if all_data else 0

        # We find the longest string representation to pad all other slots.
        max_val_width = 0
        for data in all_data:
            for val in data:
                v_str = f"{round(val, 3)}"
                max_val_width = max(max_val_width, len(v_str))

        # If no data, set a default width for empty brackets.
        if max_val_width == 0:
            max_val_width = 1

        # Determine column widths (must be at least as wide as the label "SXX").
        col_widths = []
        labels = []
        for i in range(len(self.stacks)):
            label = f"S{i}"
            labels.append(label)
            # Width is the larger of the label length OR the bracketed value length.
            # [value ] is max_val_width + 2 for the brackets.
            col_widths.append(max(len(label), max_val_width + 2))

        output.append(
            f"\n--- Stack Array State (Pointer: S{self.current_stack_index}) ---\n"
        )

        # Build the stacks from the top down.
        for row_idx in range(max_height - 1, -1, -1):
            row_str = ""
            for col_idx in range(len(self.stacks)):
                data = all_data[col_idx]
                width = col_widths[col_idx]

                if row_idx < len(data):
                    val_str = f"{round(data[row_idx], 3)}"
                    # ljust(max_val_width) ensures the space is added after the number,
                    # so the closing bracket ] stays aligned.
                    slot = f"[{val_str.ljust(max_val_width)}]"
                    row_str += slot.center(width)
                else:
                    row_str += " " * width
            output.append(row_str)

        # Build the footer with labels and dynamic pointers.
        footer_line = ""
        pointer_line = ""

        for i, label in enumerate(labels):
            width = col_widths[i]
            footer_line += label.center(width)

            if i == self.current_stack_index:
                pointer = "^" * len(label)
                pointer_line += pointer.center(width)
            else:
                pointer_line += " " * width

        output.append("-" * sum(col_widths))
        output.append(footer_line)
        output.append(pointer_line)

        return "\n".join(output)

    def set_print_config(self, config: Symphony_Interpreter_Print_Config):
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
                note.octave = max(-1, min(9, base_octave + self.octave_offset))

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
                print(f"BPM Set To: {token.bpm if token.bpm is not None else 'Off'}")

        elif isinstance(token, Set_Default_Octave_Token):
            self.default_octave = token.octave
            if p:
                print(f"Default Octave Set To: {token.octave}")

        elif isinstance(token, Set_Default_Duration_Token):
            self.default_duration = token.duration_ms
            if p:
                print(f"Default Duration Set To: {token.duration_ms} Milliseconds")

        elif isinstance(token, Set_Default_Velocity_Token):
            self.default_velocity = token.velocity
            if p:
                print(f"Default Velocity Set To: {token.velocity}")

        elif isinstance(token, Set_Default_Instrument_Token):
            self.default_instrument = token.instrument_id
            if p:
                print(f"Default Instrument Set To: {token.instrument_id}")

        # --- Forces ---
        elif isinstance(token, Force_Octave_Token):
            self.forced_octave = token.octave
            if p:
                print(
                    f"Force Octave {'On: ' + str(token.octave) if token.enable else 'Off'}"
                )

        elif isinstance(token, Force_Duration_Token):
            self.forced_duration = token.duration_ms
            if p:
                print(
                    f"Force Duration {'On: ' + str(token.duration_ms) if token.enable else 'Off'}"
                )

        elif isinstance(token, Force_Velocity_Token):
            self.forced_velocity = token.velocity
            if p:
                print(
                    f"Force Velocity {'On: ' + str(token.velocity) if token.enable else 'Off'}"
                )

        elif isinstance(token, Force_Instrument_Token):
            self.forced_instrument = token.instrument_id
            if p:
                print(
                    f"Force Instrument {'On: ' + str(token.instrument_id) if token.enable else 'Off'}"
                )

        # --- Adds ---
        elif isinstance(token, Add_Octave_Token):
            self.octave_offset += token.offset
            if p:
                print(
                    f"Octave Offset Adjusted By: {token.offset} | New Offset: {self.octave_offset}"
                )

        elif isinstance(token, Add_Velocity_Token):
            self.velocity_offset += token.offset
            if p:
                print(
                    f"Velocity Offset Adjusted By: {token.offset} | New Offset: {self.velocity_offset}"
                )

        elif isinstance(token, Add_Duration_Token):
            self.duration_offset += token.offset
            if p:
                print(
                    f"Duration Offset Adjusted By: {token.offset} | New Offset: {self.duration_offset}"
                )

        # --- Timing ---
        elif isinstance(token, Wait_Token):
            if p:
                print(f"Added Wait: {token.duration_ms} Milliseconds")
            return token.duration_ms / 1000.0, 0.0

        elif isinstance(token, Wait_Beat_Token):
            if p:
                print(f"Added Wait: {token.beat_count} Beats")
            return 0.0, token.beat_count

        elif isinstance(token, Set_Resolution_Token):
            self.line_resolution = 1.0 / token.resolution
            if p:
                print(
                    f"Line Resolution Set To 1/{token.resolution} (Each Line = {self.line_resolution} Beats)"
                )

        # --- Call (Functions) ---
        elif isinstance(token, Call_Token):
            if token.section_name in self.sections:
                if p:
                    print(
                        f"Calling Section: '{token.section_name}' ({token.repeat_count}x)"
                    )

                # Save current context to return to later.
                # We save IP as it is, because the loop will increment it upon return.
                self.call_stack.append(
                    (
                        self.current_matrix,
                        self.current_section,
                        self.instruction_pointer,
                        self.current_repeats,
                        self.current_notes_cache,
                    )
                )

                # Switch to new context.
                self.current_matrix = self.sections[token.section_name]
                self.current_section = token.section_name

                # Set to -1 because the loop increments it to 0 immediately after dispatch.
                self.instruction_pointer = -1
                self.current_repeats = token.repeat_count

                # Switch to the pre-built note cache for this section.
                self.current_notes_cache = self.section_notes_cache[token.section_name]
            else:
                raise RuntimeError(f"Section '{token.section_name}' not found.")

        elif isinstance(token, Exit_Token):
            if self.call_stack:
                (
                    self.current_matrix,
                    self.current_section,
                    self.instruction_pointer,
                    self.current_repeats,
                    self.current_notes_cache,
                ) = self.call_stack.pop()

                if p:
                    print(f"Exiting To Section '{self.current_section}'")
            else:
                raise RuntimeError("No active section to exit from.")

        # --- Logic (Notes C-B) ---
        elif isinstance(token, Base_Note_Token):
            if not token.ignore_instruction:
                extra_input_time = self._process_note_instruction(token)
                return extra_input_time, 0.0

        # --- Percussion ---
        elif isinstance(token, Percussion_Token):
            if not token.ignore_instruction:
                self._process_percussion_instruction(token)

        return 0.0, 0.0

    def run_single_instruction(self, token: Base_Token):
        """Runs a single token immediately."""
        if self.print_config.tokens:
            print(f"Processing Token: {token}")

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
            print(f"Runtime Error: {e}")

        # 3. Print stack state.
        if self.print_config.stacks:
            stacks_repr = self.get_stacks_representation()
            if stacks_repr != self.last_stacks_repr:
                print(stacks_repr)
                self.last_stacks_repr = stacks_repr

        # Stop the background thread responsible for handling note durations.
        self.audio_player.stop_scheduler()

    def run_score(
        self,
        matrix: List[List[Base_Token]],
        sections: Dict[str, List[List[Base_Token]]] = {},
        on_tokens_processed: Union[Callable[[List[Base_Token]], None], None] = None,
        skip_waiting: bool = False,
    ) -> None:
        """Executes a full Symphony score matrix with section support."""
        self.sections = sections
        self.current_matrix = matrix
        self.current_section = INTERPRETER_MAIN_SECTION_NAME
        self.current_repeats = 1

        # Map labels across all matrices (Main + Sections).
        self.labels.clear()

        def map_matrix_labels(m, n):
            # m = Matrix, n = Section Name.
            for r_idx, r in enumerate(m):
                for t in r:
                    if isinstance(t, Label_Token):
                        if n not in self.labels:
                            self.labels[n] = {}
                        self.labels[n][t.label_name] = (m, r_idx)

        # Map the main matrix.
        map_matrix_labels(self.current_matrix, INTERPRETER_MAIN_SECTION_NAME)

        # Map all section matrices.
        for s_name, s_matrix in self.sections.items():
            map_matrix_labels(s_matrix, s_name)

        # Check for [start] token (search main matrix only).
        if not any(
            any(isinstance(t, Start_Token) for t in row) for row in self.current_matrix
        ):
            raise RuntimeError("No [start] instruction found.")

        start_time = time.perf_counter()
        current_beat_cursor = 0.0
        self.instruction_pointer = 0

        # OPTIMIZATION: Build the Note Caches.
        # We create a parallel list where index i contains only the notes for matrix[i].

        # Build cache for the main program.
        self.current_notes_cache = self._build_note_cache(self.current_matrix)

        # Build a dictionary of caches for every section.
        self.section_notes_cache = {}
        for name, section_matrix in self.sections.items():
            self.section_notes_cache[name] = self._build_note_cache(section_matrix)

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
                            self.current_section,
                            self.instruction_pointer,
                            self.current_repeats,
                            self.current_notes_cache,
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
                cached_notes = self.current_notes_cache[self.instruction_pointer]

                # Callback for processed tokens.
                if on_tokens_processed is not None:
                    on_tokens_processed(row)

                # Execute line logic.
                extra_wait_sec, extra_wait_beats = self.execute_line(row, cached_notes)

                # Lines that are "meta" (labels, calls...) don't consume a beat.
                is_meta_line = len(row) == 1 and isinstance(
                    row[0], (Label_Token, Call_Token, Exit_Token)
                )

                if self.has_started and not is_meta_line and not skip_waiting:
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
                if self.print_config.stacks:
                    stacks_repr = self.get_stacks_representation()
                    if stacks_repr != self.last_stacks_repr:
                        print(stacks_repr)
                        self.last_stacks_repr = stacks_repr

                self.instruction_pointer += 1

        except KeyboardInterrupt:
            print("--- Performance Interrupted ---")

        finally:
            # Enable Garbage Collection again.
            gc.enable()

            # Clear cached notes (to free memory).
            self.current_notes_cache.clear()
            self.section_notes_cache.clear()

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
                print(f"Processing Token: {token}")

            # Handle Flow Control (Start/End) explicitly here.
            if isinstance(token, Start_Token):
                if not self.has_started:
                    self.has_started = True
                    if p:
                        print("--- Performance Started ---")
                return 0.0, 0.0

            if not self.has_started:
                # Skip everything else if not started.
                return 0.0, 0.0

            if isinstance(token, End_Token):
                self.has_started = False
                self.call_stack.clear()
                self.instruction_pointer = sys.maxsize - 1
                if p:
                    print("--- Performance Ended ---")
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

        # Message placeholder.
        msg = "no operation performed"

        # --- NOTE C: THE FOUNDATION (Constants) ---
        # Note C pushes values into the current active stack.
        if isinstance(token, C_Note_Token) or isinstance(token, C_Sharp_Note_Token):
            val = 0.0
            if v_type == 0:
                # Staccato: -1.0 | Tenuto: -0.1
                val = -1.0 if not is_long else -0.1
            elif v_type == 1:
                # Staccato: 0.1 | Tenuto: 0.01
                val = 0.1 if not is_long else 0.01
            elif v_type == 2:
                # Staccato: 1.0 | Tenuto: 0.0
                val = 1.0 if not is_long else 0.0
            elif v_type == 3:
                # Staccato: 10.0 | Tenuto: Size of the current stack (before this push).
                val = 10.0 if not is_long else float(self.act_stk.size())
            elif v_type == 4:
                # Staccato: PI | Tenuto: Euler's Number (e)
                val = 3.14159 if not is_long else 2.71828

            self.act_stk.push(val)
            msg = f"pushed {val}"

        # --- NOTE D: THE ARTISAN (Arithmetic) ---
        # Note D performs arithmetic operations.
        elif isinstance(token, D_Note_Token) or isinstance(token, D_Sharp_Note_Token):
            if v_type == 0:
                if not is_long:
                    # Staccato: Pop 2, Subtract, Push Result.
                    if self.act_stk.size() >= 2:
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = a - b
                        self.act_stk.push(res)
                        msg = f"subtracted {a} - {b} = {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Subtract all items in the current stack.
                    items = self.act_stk.pop_all()

                    # We need to reverse the items to maintain correct subtraction order.
                    # pop_all gives us [oldest, ..., newest].
                    items.reverse()

                    if items:
                        res = reduce(operator.sub, items)
                        self.act_stk.push(res)
                        msg = f"subtracted entire stack = {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 1:
                if not is_long:
                    # Staccato: Pop 2, Multiply, Push Result.
                    if self.act_stk.size() >= 2:
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = a * b
                        self.act_stk.push(res)
                        msg = f"multiplied {a} * {b} = {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Multiply all items in the current stack.
                    items = self.act_stk.pop_all()
                    if items:
                        res = reduce(operator.mul, items, 1.0)
                        self.act_stk.push(res)
                        msg = f"multiplied entire stack = {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 2:
                if not is_long:
                    # Staccato: Pop 2, Add, Push Result.
                    if self.act_stk.size() >= 2:
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = a + b
                        self.act_stk.push(res)
                        msg = f"added {a} + {b} = {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Sum all items in the current stack.
                    items = self.act_stk.pop_all()
                    if items:
                        res = sum(items)
                        self.act_stk.push(res)
                        msg = f"summed entire stack = {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 3:
                if self.act_stk.size() >= 2:
                    if not is_long:
                        # Staccato: Power (a ** b).
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = a**b
                        self.act_stk.push(res)
                        msg = f"power {a} ^ {b} = {res}"
                    else:
                        # Tenuto: Division (a / b).
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        # Do not handle divisions by zero; let it raise naturally.
                        res = a / b
                        self.act_stk.push(res)
                        msg = f"divided {a} / {b} = {res}"
                else:
                    msg = "ignored (underflow)"

            elif v_type == 4:
                if self.act_stk.size() >= 2:
                    a, b = self.act_stk.pop(), self.act_stk.pop()
                    # Staccato: Modulo (a % b).
                    if not is_long:
                        res = a % b
                        op = "modulo"
                    else:
                        # Tenuto: Floor Division (a // b).
                        res = a // b
                        op = "floor div"
                    self.act_stk.push(res)
                    msg = f"{op} {a}, {b} = {res}"
                else:
                    msg = "ignored (underflow)"

        # --- NOTE E: THE TRANSFORMER (Logical & Unary Operations) ---
        # Note E performs logical operations (OR, AND, NOT) and unary transformations.
        elif isinstance(token, E_Note_Token):
            if v_type == 0:
                if not self.act_stk.is_empty():
                    # Staccato: Round down (Floor).
                    val = self.act_stk.pop()
                    if not is_long:
                        res = math.floor(val)
                        op = "floored"
                    else:
                        # Tenuto: Round up (Ceil).
                        res = math.ceil(val)
                        op = "ceiled"
                    self.act_stk.push(res)
                    msg = f"{op} {val} = {res}"
                else:
                    msg = "ignored (underflow)"

            elif v_type == 1:
                # Staccato: Logical OR of top two values.
                if not is_long:
                    if self.act_stk.size() >= 2:
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = 1.0 if (a > 0 or b > 0) else 0.0
                        self.act_stk.push(res)
                        msg = f"logical OR {a} or {b} = {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Logical OR of all values in the stack.
                    items = self.act_stk.pop_all()
                    if items:
                        res = 1.0 if any(val > 0 for val in items) else 0.0
                        self.act_stk.push(res)
                        msg = f"logical OR of entire stack = {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 2:
                # Staccato: Logical AND of top two values.
                if not is_long:
                    if self.act_stk.size() >= 2:
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = 1.0 if (a > 0 and b > 0) else 0.0
                        self.act_stk.push(res)
                        msg = f"logical AND {a} and {b} = {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Logical AND of all values in the stack.
                    items = self.act_stk.pop_all()
                    if items:
                        res = 1.0 if all(val > 0 for val in items) else 0.0
                        self.act_stk.push(res)
                        msg = f"logical AND of entire stack = {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 3:
                # Staccato: Logical NOT of the top value.
                if not is_long:
                    if not self.act_stk.is_empty():
                        val = self.act_stk.pop()
                        res = 1.0 if val <= 0 else 0.0
                        self.act_stk.push(res)
                        msg = f"logical NOT of {val} = {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Logical NOT of all values in the stack.
                    items = self.act_stk.pop_all()
                    if items:
                        res = 1.0 if all(val <= 0 for val in items) else 0.0
                        self.act_stk.push(res)
                        msg = f"logical NOT of entire stack = {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 4:
                if not self.act_stk.is_empty():
                    # Staccato: Negate the sign of the top value.
                    val = self.act_stk.pop()
                    if not is_long:
                        res = -val
                        msg = f"negated {val} = {res}"
                    else:
                        # Tenuto: Absolute value of the top value.
                        res = abs(val)
                        msg = f"absolute value of {val} = {res}"
                    self.act_stk.push(res)
                else:
                    msg = "ignored (underflow)"

        # --- NOTE F: THE VOICE (Input/Output) ---
        # Note F handles input and output operations (I/O).
        elif isinstance(token, F_Note_Token) or isinstance(token, F_Sharp_Note_Token):
            if v_type == 0:
                # Staccato: Read a single number from input.
                if not is_long:
                    inp = input("[Input Number]: ").strip()
                    # Do not handle conversion errors; let them raise naturally.
                    val = float(inp)
                    self.act_stk.push(val)
                    msg = f"read number {val}"
                else:
                    # Tenuto: Read numbers until an empty input is given.
                    numbers = []
                    while True:
                        inp = input("[Input Number or Empty to Stop]: ").strip()
                        if not inp:
                            break
                        val = float(inp)
                        numbers.append(val)
                    for num in numbers:
                        self.act_stk.push(num)
                    msg = f"read numbers {numbers}"
                input_end_time = time.perf_counter()

            elif v_type == 1:
                # Staccato: Read a single character from input.
                if not is_long:
                    inp = input("[Input Char]: ")
                    val = float(ord(inp[0])) if inp else 0.0
                    self.act_stk.push(val)
                    msg = (
                        f"read char '{inp[0]}' as ASCII {val}"
                        if inp
                        else "read empty char"
                    )
                else:
                    # Tenuto: Read a string (sequence of characters).
                    inp = input("[Input String]: ")
                    ascii_values = [float(ord(c)) for c in inp]
                    # Reverse so the first character ends up on top of the stack.
                    ascii_values.reverse()
                    for val in ascii_values:
                        self.act_stk.push(val)
                    msg = f"read string '{inp}' as ASCII values {ascii_values}"
                input_end_time = time.perf_counter()

            elif v_type == 2:
                # Staccato: Print the top value as a number.
                if not is_long:
                    if not self.act_stk.is_empty():
                        val = self.act_stk.pop()
                        print(val)
                        msg = f"printed number {val}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Print all values in the stack as numbers (comma-separated).
                    items = self.act_stk.pop_all()
                    items.reverse()

                    if items:
                        print(", ".join(map(str, items)))
                        msg = f"printed all numbers"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 3:
                # Staccato: Print the top value as an ASCII character.
                if not is_long:
                    if not self.act_stk.is_empty():
                        val = self.act_stk.pop()
                        try:
                            char = chr(int(val))
                            # Print without newline and flush immediately.
                            # This allows chars to be printed in sequence properly (same line).
                            print(char, end="", flush=True)
                            msg = f"printed char '{char}'"
                        except (ValueError, OverflowError):
                            msg = f"invalid char for value {val}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: Print all values in the stack as a joined string.
                    items = self.act_stk.pop_all()
                    items.reverse()

                    if items:
                        try:
                            string = "".join(chr(int(val)) for val in items)
                            print(string)
                            msg = f"printed string '{string}'"
                        except (ValueError, OverflowError):
                            msg = f"invalid chars for values {items}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 4:
                # Staccato: Print a space (" ").
                if not is_long:
                    print(" ", end="", flush=True)
                    msg = "printed space"
                else:
                    # Tenuto: Print a newline ("\n").
                    print()
                    msg = "printed newline"

        # --- NOTE G: THE CONDUCTOR (Stacks Management) ---
        # Note G manipulates the stacks.
        elif isinstance(token, G_Note_Token) or isinstance(token, G_Sharp_Note_Token):
            if v_type == 0:
                if not self.act_stk.is_empty():
                    # Staccato: Move top element to the next stack.
                    if not is_long:
                        val = self.act_stk.pop()
                        self.move_right()
                        self.act_stk.push(val)
                        self.move_left()
                        msg = f"moved top value {val} to next stack"
                    else:
                        # Tenuto: Move top element to the previous stack.
                        if self.current_stack_index > 0:
                            val = self.act_stk.pop()
                            self.move_left()
                            self.act_stk.push(val)
                            self.move_right()
                            msg = f"moved top value {val} to previous stack"
                        else:
                            msg = "ignored (no previous stack)"
                else:
                    msg = "ignored (empty stack)"

            elif v_type == 1:
                # Staccato: Pop top element.
                if not is_long:
                    if not self.act_stk.is_empty():
                        val = self.act_stk.pop()
                        msg = f"removed top value {val}"
                    else:
                        msg = "ignored (empty stack)"
                else:
                    # Tenuto: Pop all elements (clear stack).
                    self.act_stk.clear()
                    msg = "cleared the entire stack"

            elif v_type == 2:
                # Staccato: Copy top element (duplicate top value).
                if not is_long:
                    if not self.act_stk.is_empty():
                        val = self.act_stk.peek()
                        self.act_stk.push(val)
                        msg = f"duplicated top value {val}"
                    else:
                        msg = "ignored (empty stack)"
                else:
                    # Tenuto: Copy entire stack (copy stack to the next array position).
                    self.move_right()
                    self.act_stk.set_contents(
                        self.stacks[self.current_stack_index - 1].peek_all()
                    )
                    self.move_left()
                    msg = "copied entire stack to the next array position"

            elif v_type == 3:
                # Staccato: Reverse first and last elements.
                if not is_long:
                    if self.act_stk.size() >= 2:
                        first = self.act_stk.pop_bottom()
                        last = self.act_stk.pop()
                        self.act_stk.push(first)
                        self.act_stk.push_bottom(last)
                        msg = f"reversed first and last elements: {first} <-> {last}"
                    else:
                        msg = "ignored (stack underflow)"
                else:
                    # Tenuto: Reverse the entire stack.
                    if not self.act_stk.is_empty():
                        self.act_stk.reverse()
                        msg = "reversed the entire stack"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 4:
                # Staccato: Swap top two elements.
                if self.act_stk.size() >= 2:
                    if not is_long:
                        first, second = self.act_stk.pop(), self.act_stk.pop()
                        self.act_stk.push(first)
                        self.act_stk.push(second)
                        msg = "swapped top two elements"
                    else:
                        # Tenuto: Over (copy 2nd element to the top).
                        val = self.act_stk.get_index(self.act_stk.size() - 2)
                        self.act_stk.push(val)
                        msg = f"copied 2nd element {val} to the top (over)"
                else:
                    msg = "ignored (stack underflow)"

        # --- NOTE A: THE NAVIGATOR (Control Flow) ---
        # Note A jumps to labels.
        elif isinstance(token, A_Note_Token) or isinstance(token, A_Sharp_Note_Token):
            target = token.target_label
            curr_sect = self.current_section
            should_jump = False
            jump_type = ""

            if v_type == 0:
                # Staccato: Jump if zero | Tenuto: Jump if not zero.
                if not self.act_stk.is_empty():
                    val = self.act_stk.pop()
                    should_jump = val == 0.0 if not is_long else val != 0.0
                    jump_type = "zero" if not is_long else "non-zero"
                else:
                    # Exit early on underflow.
                    msg = "ignored (underflow)"
                    if p:
                        print(f"{note_prefix} ({display_v}, {display_d}): {msg}")
                    return 0.0

            elif v_type == 1:
                # Staccato: Jump if positive (> 0) | Tenuto: Jump if negative (< 0).
                if not self.act_stk.is_empty():
                    val = self.act_stk.pop()
                    should_jump = val > 0.0 if not is_long else val < 0.0
                    jump_type = "positive" if not is_long else "negative"
                else:
                    # Exit early on underflow.
                    msg = "ignored (underflow)"
                    if p:
                        print(f"{note_prefix} ({display_v}, {display_d}): {msg}")
                    return 0.0

            elif v_type == 2:
                # Staccato: Unconditional jump.
                if not is_long:
                    should_jump = True
                    jump_type = "unconditional"
                else:
                    # Tenuto: Jump to previous label (in the current matrix/section).
                    current_ip = self.instruction_pointer
                    prev_label_name = ""
                    prev_label_row = -1

                    for label_name, (l_matrix, l_row) in self.labels[curr_sect].items():
                        # Only look for labels within the same section/matrix we are currently playing.
                        if l_matrix is self.current_matrix and l_row < current_ip:
                            if l_row > prev_label_row:
                                prev_label_name = label_name
                                prev_label_row = l_row

                    if prev_label_row != -1:
                        self.instruction_pointer = prev_label_row - 1
                        msg = f"jumped to previous label '{prev_label_name}'"
                    else:
                        msg = f"no previous label found in this section"

                    if p:
                        print(f"{note_prefix} ({display_v}, {display_d}): {msg}")

                    # Exit early as we handled the IP change.
                    return 0.0

            elif v_type == 3:
                # Staccato: Jump if top two are equal | Tenuto: Jump if unequal
                if self.act_stk.size() >= 2:
                    a, b = self.act_stk.pop(), self.act_stk.pop()
                    should_jump = a == b if not is_long else a != b
                    jump_type = "equality" if not is_long else "inequality"
                else:
                    # Exit early on underflow.
                    msg = "ignored (underflow)"
                    if p:
                        print(f"{note_prefix} ({display_v}, {display_d}): {msg}")
                    return 0.0

            elif v_type == 4:
                # Staccato: Jump if a > b | Tenuto: Jump if a < b.
                if self.act_stk.size() >= 2:
                    a, b = self.act_stk.pop(), self.act_stk.pop()
                    should_jump = a > b if not is_long else a < b
                    jump_type = f"comparison: {a} {'greater than' if not is_long else 'less than'} {b}"
                else:
                    # Exit early on underflow.
                    msg = "ignored (underflow)"
                    if p:
                        print(f"{note_prefix} ({display_v}, {display_d}): {msg}")
                    return 0.0

            # --- Execution of Targeted Jumps ---
            if target in self.labels[curr_sect]:
                if should_jump:
                    target_matrix, target_row = self.labels[curr_sect][target]

                    # Switch the active matrix context and the pointer.
                    self.current_matrix = target_matrix
                    self.instruction_pointer = target_row - 1

                status = "jumped" if should_jump else "skipped"
                msg = f"jump to '{target}' ({jump_type}), result: {status}"
            else:
                msg = (
                    "no target label specified"
                    if target is None
                    else f"label '{target}' not found"
                )

        # --- NOTE B: THE RANGER (Ranges, Proximity, Equality) ---
        # Note B handles range-based comparisons, proximity checks, and equality.
        # It pushes 1.0 (True) or 0.0 (False) onto the stack based on the result.
        elif isinstance(token, B_Note_Token):
            # Initialize result.
            res = -1

            if v_type == 0:
                # Staccato: Less than.
                if self.act_stk.size() >= 2:
                    a, b = self.act_stk.pop(), self.act_stk.pop()
                    if not is_long:
                        res = 1.0 if a < b else 0.0
                        op = "<"
                    else:
                        # Tenuto: Less than or equal.
                        res = 1.0 if a <= b else 0.0
                        op = "<="
                    msg = f"logic {a} {op} {b}, result: {res}"
                else:
                    msg = "ignored (underflow)"

            elif v_type == 1:
                # Staccato: Greater than.
                if self.act_stk.size() >= 2:
                    a, b = self.act_stk.pop(), self.act_stk.pop()
                    if not is_long:
                        res = 1.0 if a > b else 0.0
                        op = ">"
                    else:
                        # Tenuto: Greater than or equal.
                        res = 1.0 if a >= b else 0.0
                        op = ">="
                    msg = f"logic {a} {op} {b}, result: {res}"
                else:
                    msg = "ignored (underflow)"

            elif v_type == 2:
                # Staccato: Equality (a == b).
                if not is_long:
                    if self.act_stk.size() >= 2:
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = 1.0 if a == b else 0.0
                        msg = f"logic {a} == {b}, result: {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: All values in the stack are equal.
                    if not self.act_stk.is_empty():
                        items = self.act_stk.pop_all()
                        res = 1.0 if all(val == items[0] for val in items) else 0.0
                        msg = f"logic all equal, result: {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 3:
                # Staccato: Inequality (a != b).
                if not is_long:
                    if self.act_stk.size() >= 2:
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        res = 1.0 if a != b else 0
                        msg = f"logic {a} != {b}, result: {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: All values in the stack are unequal.
                    if not self.act_stk.is_empty():
                        items = self.act_stk.pop_all()
                        res = 1.0 if len(set(items)) == len(items) else 0.0
                        msg = f"logic all unequal, result: {res}"
                    else:
                        msg = "ignored (empty stack)"

            elif v_type == 4:
                # Staccato: Proximity (within a range defined by the top value).
                if not is_long:
                    if self.act_stk.size() >= 3:
                        proximity = self.act_stk.pop()
                        a, b = self.act_stk.pop(), self.act_stk.pop()
                        diff = abs(a - b)
                        res = 1.0 if diff <= proximity else 0.0
                        msg = f"logic {a} and {b} within {proximity}, result: {res}"
                    else:
                        msg = "ignored (underflow)"
                else:
                    # Tenuto: All values are within the range defined by the top value.
                    if self.act_stk.size() >= 2:
                        proximity = self.act_stk.pop()
                        items = self.act_stk.pop_all()
                        min_val, max_val = min(items), max(items)
                        diff = max_val - min_val
                        res = 1.0 if diff <= proximity else 0.0
                        msg = f"logic all values within {proximity}, result: {res}"
                    else:
                        msg = "ignored (underflow)"

            # Push the result onto the stack (1.0 for True, 0.0 for False).
            if res != -1:
                self.act_stk.push(res)

        # Print note execution summary.
        if p:
            print(f"{note_prefix} ({display_v}, {display_d}): {msg}")

        # Return any input time taken.
        return input_end_time - input_start_time

    def _process_percussion_instruction(self, token: Percussion_Token):
        """
        Logic for percussion tokens based on note number.
        """

        # --- DRUMS: PERCUSSION ---
        # Percussion tokens control stack pointer movement.

        # Odd note numbers: Move left (decrement array pointer).
        if token.note_number % 2 != 0:
            try:
                self.move_left()
                msg = "moved array pointer left"
            except IndexError:
                msg = "ignored (already at leftmost stack)"
        else:
            # Even note numbers: Move right (increment array pointer).
            self.move_right()
            msg = "moved array pointer right"

        p = self.print_config.instructions
        note_prefix = f"Percussion Note {token.note_number}"

        if p:
            print(f"{note_prefix}: {msg}")

    def refresh_audio_player(self) -> None:
        """Refreshes audio resources (e.g., after a device change)."""
        self.audio_player.refresh_audio_player()

    def close_audio_player(self) -> None:
        """Cleans up audio resources."""
        self.audio_player.close_audio_player()
