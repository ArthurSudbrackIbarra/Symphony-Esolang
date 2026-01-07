import threading
import time
import heapq
import pygame.midi
from typing import List, Union, Tuple, Dict, Optional
from engine.constants import PITCH_MAP
from engine.tokens import Base_Note_Token

# ! Requires pygame.midi.init() to be called beforehand.


class Symphony_Audio:
    """
    Handles MIDI audio playback with an optimized Event-Based Scheduler.
    """

    def __init__(self, instrument_id: int = 0):
        self.instrument_id = instrument_id
        self.player = self._create_audio_player(instrument_id)

        self._off_queue: List[Tuple[float, int]] = []
        self._active_notes: Dict[int, int] = {}
        self._lock = threading.Lock()

        # New: An event flag to wake up the scheduler immediately when needed.
        self._schedule_update = threading.Event()
        self._running = True

        self._scheduler_thread = threading.Thread(
            target=self._scheduler_loop, daemon=True
        )
        self._scheduler_thread.start()

    def _create_audio_player(self, instrument_id: int) -> pygame.midi.Output:
        port = pygame.midi.get_default_output_id()
        if port == -1:
            raise Exception("No MIDI output device found.")

        player = pygame.midi.Output(port)
        player.set_instrument(instrument_id)
        return player

    def _scheduler_loop(self):
        """
        Smart loop: Sleeps exactly until the next note needs to turn off.
        """
        while self._running:
            now = time.perf_counter()
            next_wake_time = None

            with self._lock:
                # 1. Process all notes that are due to turn off now.
                while self._off_queue and self._off_queue[0][0] <= now:
                    _, note_num = heapq.heappop(self._off_queue)

                    if note_num in self._active_notes:
                        self._active_notes[note_num] -= 1
                        if self._active_notes[note_num] <= 0:
                            self.player.note_off(note_num, 0)
                            del self._active_notes[note_num]

                # 2. Check when the next note is due.
                if self._off_queue:
                    next_wake_time = self._off_queue[0][0]

            # 3. Sleep efficiently.
            if next_wake_time:
                wait_seconds = next_wake_time - time.perf_counter()
                if wait_seconds > 0:
                    # Wait for the timeout OR until a new note is played (flag set).
                    self._schedule_update.wait(timeout=wait_seconds)
            else:
                # No notes pending? Sleep until notified.
                self._schedule_update.wait()

            # Reset the flag so we can wait again next loop.
            self._schedule_update.clear()

    def set_instrument(self, instrument_id: int):
        with self._lock:
            self.player.set_instrument(instrument_id)

    def play(self, input_data: Union[Base_Note_Token, List[Base_Note_Token]]):
        tokens = input_data if isinstance(input_data, list) else [input_data]
        now = time.perf_counter()

        with self._lock:
            for token in tokens:
                octave = token.octave if token.octave is not None else 3
                velocity = token.velocity if token.velocity is not None else 120
                duration_ms = (
                    token.duration_ms if token.duration_ms is not None else 500
                )

                note_num = (octave + 1) * 12 + PITCH_MAP[token.pitch]

                self.player.note_on(note_num, velocity)
                self._active_notes[note_num] = self._active_notes.get(note_num, 0) + 1

                stop_at = now + (duration_ms / 1000.0)
                heapq.heappush(self._off_queue, (stop_at, note_num))

        # Notify scheduler that a new note exists (it might need to end sooner than the previous head).
        self._schedule_update.set()

    def refresh_audio_player(self):
        with self._lock:
            self.player.close()
            self.player = self._create_audio_player(self.instrument_id)

    def close_audio_player(self):
        # Wait for queue to empty.
        while True:
            with self._lock:
                if not self._off_queue:
                    break
            time.sleep(0.1)

        self._running = False

        # Wake up thread so it can exit.
        self._schedule_update.set()

        self._scheduler_thread.join(timeout=1.0)
        self.player.close()
