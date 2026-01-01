import pygame.midi
import threading
import time
import heapq
from typing import List, Union, Tuple, Dict
from engine.tokens import Base_Note_Token, Pitch


PITCH_MAP = {
    Pitch.CF: 11,
    Pitch.C: 0,
    Pitch.CS: 1,
    Pitch.DF: 1,
    Pitch.D: 2,
    Pitch.DS: 3,
    Pitch.EF: 3,
    Pitch.E: 4,
    Pitch.ES: 5,
    Pitch.FF: 4,
    Pitch.F: 5,
    Pitch.FS: 6,
    Pitch.GF: 6,
    Pitch.G: 7,
    Pitch.GS: 8,
    Pitch.AF: 8,
    Pitch.A: 9,
    Pitch.AS: 10,
    Pitch.BF: 10,
    Pitch.B: 11,
    Pitch.BS: 0,
}


class Symphony_Audio:
    """Handles MIDI audio playback using pygame.midi."""

    def __init__(self, instrument_id: int = 0):
        pygame.midi.init()
        port = pygame.midi.get_default_output_id()
        if port == -1:
            raise Exception("No MIDI output device found.")
        self.player = pygame.midi.Output(port)
        self.player.set_instrument(instrument_id)

        self._off_queue: List[Tuple[float, int]] = []
        self._active_notes: Dict[int, int] = {}
        self._lock = threading.Lock()
        self._running = True

        self._scheduler_thread = threading.Thread(
            target=self._scheduler_loop, daemon=True
        )
        self._scheduler_thread.start()

    def _scheduler_loop(self):
        while self._running:
            now = time.perf_counter()
            with self._lock:
                while self._off_queue and self._off_queue[0][0] <= now:
                    _, note_num = heapq.heappop(self._off_queue)

                    # Decrement active count.
                    if note_num in self._active_notes:
                        self._active_notes[note_num] -= 1

                        # ONLY send note_off if no more instances of this note are pending.
                        if self._active_notes[note_num] <= 0:
                            self.player.note_off(note_num, 0)
                            del self._active_notes[note_num]

            time.sleep(0.001)

    def set_instrument(self, instrument_id: int):
        self.player.set_instrument(instrument_id)

    def play(self, input_data: Union[Base_Note_Token, List[Base_Note_Token]]):
        tokens = input_data if isinstance(input_data, list) else [input_data]
        now = time.perf_counter()

        with self._lock:
            for token in tokens:
                # Just for type check (redundant, Stack already ensures this):
                octave = token.octave if token.octave is not None else 3
                velocity = token.velocity if token.velocity is not None else 120
                duration_ms = (
                    token.duration_ms if token.duration_ms is not None else 500
                )

                note_num = (octave + 1) * 12 + PITCH_MAP[token.pitch]

                # Send note_on.
                self.player.note_on(note_num, velocity)

                # Increment active count for this note number.
                self._active_notes[note_num] = self._active_notes.get(
                    note_num, 0) + 1

                # Schedule note_off.
                stop_at = now + (duration_ms / 1000.0)
                heapq.heappush(self._off_queue, (stop_at, note_num))

    def close(self):
        # Before closing, wait until the queue is actually empty.
        # This prevents notes at the end of the song from being cut off.
        # print("Waiting for final notes to fade...")
        while True:
            with self._lock:
                if not self._off_queue:
                    break
            time.sleep(0.1)

        self._running = False
        self._scheduler_thread.join(timeout=1.0)
        self.player.close()
        pygame.midi.quit()
