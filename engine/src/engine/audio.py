import threading
import time
import heapq
import pygame.midi
from typing import List, Union, Tuple, Dict
from engine.constants import PITCH_MAP, MIDI_PERCUSSION_CHANNEL
from engine.tokens import Base_Note_Token, Percussion_Token

# ! Requires pygame.midi.init() to be called beforehand.


class Symphony_Audio:
    """
    Handles MIDI audio playback with an optimized Event-Based Scheduler.
    Supports multiple instruments via MIDI channel mapping, with Channel 9
    strictly reserved for Percussion_Token objects.
    """

    def __init__(self, default_instrument_id: int = 0):
        self.player = self._create_audio_player()

        # Mapping of melodic instrument_id -> MIDI channel (0-15, excluding 9).
        self._instrument_to_channel: Dict[int, int] = {}
        self._next_available_channel = 0

        # Track (channel, note_num) to allow the same note on different instruments.
        # Format: (timestamp, channel, note_num)
        self._off_queue: List[Tuple[float, int, int]] = []

        # Reference counting for active notes to handle overlapping durations:
        # {(channel, note_num): count}
        self._active_notes: Dict[Tuple[int, int], int] = {}

        self._lock = threading.Lock()

        # Event flag to wake up the scheduler immediately when a new note is added.
        self._schedule_update = threading.Event()

        # --- Thread Control State ---
        self._running = False
        self._scheduler_thread = None

        # Initialize default melodic instrument.
        self._assign_channel(default_instrument_id)

    def start_scheduler(self) -> None:
        """
        Starts the background thread responsible for handling note durations.
        If the thread is already running, this does nothing.
        """
        with self._lock:
            if self._scheduler_thread is not None and self._scheduler_thread.is_alive():
                # Already running.
                return

            self._running = True
            self._scheduler_thread = threading.Thread(
                target=self._scheduler_loop, daemon=True
            )
            self._scheduler_thread.start()

    def stop_scheduler(self) -> None:
        """
        Signals the background thread to stop after all notes have finished,
        and waits for it to exit.
        """
        # Wait for all scheduled notes to finish before stopping the thread.
        while True:
            with self._lock:
                if not self._off_queue and not self._active_notes:
                    break
            time.sleep(0.05)

        self._running = False

        # Wake it up so it can exit the loop.
        self._schedule_update.set()

        if self._scheduler_thread is not None:
            if self._scheduler_thread.is_alive():
                self._scheduler_thread.join(timeout=1.0)
            self._scheduler_thread = None

    def _create_audio_player(self) -> pygame.midi.Output:
        port = pygame.midi.get_default_output_id()
        if port == -1:
            raise Exception("No MIDI output device found.")

        player = pygame.midi.Output(port)
        return player

    def _assign_channel(self, instrument_id: int) -> int:
        """
        Assigns melodic instruments to MIDI channels.
        Automatically skips Channel 9 (drums channel).
        """
        if instrument_id not in self._instrument_to_channel:
            # If the current pointer is at the drum channel, skip it.
            if self._next_available_channel == MIDI_PERCUSSION_CHANNEL:
                self._next_available_channel = (self._next_available_channel + 1) % 16

            channel = self._next_available_channel
            self.player.set_instrument(instrument_id, channel)
            self._instrument_to_channel[instrument_id] = channel

            # Prepare next channel pointer and skip 9 again if needed.
            self._next_available_channel = (self._next_available_channel + 1) % 16
            if self._next_available_channel == MIDI_PERCUSSION_CHANNEL:
                self._next_available_channel = (self._next_available_channel + 1) % 16

        return self._instrument_to_channel[instrument_id]

    def _scheduler_loop(self):
        """
        Precise timing loop: Sleeps until the next note is due to turn off.
        """
        while self._running:
            now = time.perf_counter()
            next_wake_time = None

            with self._lock:
                # Turn off any notes whose time has passed.
                while self._off_queue and self._off_queue[0][0] <= now:
                    _, channel, note_num = heapq.heappop(self._off_queue)
                    key = (channel, note_num)

                    if key in self._active_notes:
                        self._active_notes[key] -= 1
                        # Only stop the sound if all instances of this note on this channel are done.
                        if self._active_notes[key] <= 0:
                            # Check to ensure player isn't closed mid-execution.
                            if self.player:
                                self.player.note_off(note_num, 0, channel)
                            del self._active_notes[key]

                # Check the next event time to determine sleep duration.
                if self._off_queue:
                    next_wake_time = self._off_queue[0][0]

            if next_wake_time:
                wait_seconds = next_wake_time - time.perf_counter()
                if wait_seconds > 0:
                    # Wait for timeout OR until self.play() triggers the event flag.
                    self._schedule_update.wait(timeout=wait_seconds)
            else:
                # Added timeout to prevent deadlock on exit.
                self._schedule_update.wait(timeout=0.1)

            self._schedule_update.clear()

    def play(
        self,
        input_data: Union[
            Base_Note_Token,
            Percussion_Token,
            List[Union[Base_Note_Token, Percussion_Token]],
        ],
    ):
        tokens = input_data if isinstance(input_data, list) else [input_data]
        if not tokens:
            return

        now = time.perf_counter()

        # Buffer to store prepared MIDI data: (note_num, velocity, channel, duration_sec).
        prepared_notes = []

        # --- STAGE 1: CALCULATION (No Lock) ---
        # Do all the math here so we don't block the scheduler thread.
        for token in tokens:
            # Skip muted notes early.
            if token.mute:
                continue

            if isinstance(token, Percussion_Token):
                channel = MIDI_PERCUSSION_CHANNEL
                note_num = token.note_number
                velocity = token.velocity if token.velocity is not None else 100
                duration_ms = (
                    token.duration_ms if token.duration_ms is not None else 200
                )
                prepared_notes.append(
                    (note_num, velocity, channel, duration_ms / 1000.0)
                )
            else:
                # Note: We access self._instrument_to_channel here.
                # This is technically shared state, but usually safe for reading.
                # To be purely thread-safe, channel assignment logic might need the lock,
                # but calculating pitch/octave does not.

                inst_id = token.instrument_id if token.instrument_id is not None else 1
                octave = token.octave if token.octave is not None else 3

                # Pre-calculate pitch.
                note_num = (octave + 1) * 12 + PITCH_MAP[token.pitch]
                velocity = token.velocity if token.velocity is not None else 85
                duration_ms = (
                    token.duration_ms if token.duration_ms is not None else 500
                )

                # We defer channel assignment slightly or assume optimistically,
                # but for simplicity, let's keep assignment in the lock
                # OR move the purely mathematical part (note_num) out.
                prepared_notes.append(
                    (note_num, velocity, inst_id, duration_ms / 1000.0)
                )

        # --- STAGE 2: EXECUTION (With Lock) ---
        # Now we lock just for the critical I/O operations.
        with self._lock:
            for p_note in prepared_notes:
                # Check if it is percussion (channel is explicit) or melodic (inst_id).
                # We can distinguish by checking if the 3rd element is 9 (percussion)
                # or an arbitrary instrument ID.

                # Re-implementing logic safely:
                if isinstance(tokens[prepared_notes.index(p_note)], Percussion_Token):
                    note_num, velocity, channel, duration_sec = p_note
                else:
                    note_num, velocity, inst_id, duration_sec = p_note
                    # Only this needs locking.
                    channel = self._assign_channel(inst_id)

                # Send MIDI.
                self.player.note_on(note_num, velocity, channel)

                # Scheduler Heap Push.
                key = (channel, note_num)
                self._active_notes[key] = self._active_notes.get(key, 0) + 1
                stop_at = now + duration_sec
                heapq.heappush(self._off_queue, (stop_at, channel, note_num))

        # Wake up scheduler.
        self._schedule_update.set()

    def refresh_audio_player(self):
        """Closes and re-opens the MIDI device, also clearing channel mappings."""
        # Stop scheduler during refresh to prevent thread from accessing a closed player.
        was_running = self._running
        if was_running:
            self.stop_scheduler()

        with self._lock:
            if self.player:
                self.player.close()

            # Re-create the audio player.
            self.player = self._create_audio_player()

            # Clear pending notes.
            self._off_queue.clear()
            self._active_notes.clear()

        # Restart scheduler if it was previously active.
        if was_running:
            self.start_scheduler()

    def close_audio_player(self):
        """Waits for all pending notes to finish, then shuts down the thread and device."""
        while True:
            with self._lock:
                if not self._off_queue:
                    break
            time.sleep(0.1)

        self.stop_scheduler()
        if self.player:
            self.player.close()
