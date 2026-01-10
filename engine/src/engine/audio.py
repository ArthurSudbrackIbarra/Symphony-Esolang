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
    Supports multiple instruments via MIDI channel mapping.
    """

    def __init__(self, default_instrument_id: int = 0):
        self.player = self._create_audio_player()
        
        # New: Mapping of instrument_id -> MIDI channel (0-15).
        self._instrument_to_channel: Dict[int, int] = {}
        self._next_available_channel = 0
        
        # Initialize default instrument on channel 0.
        self._assign_channel(default_instrument_id)

        # Track (channel, note_num) to allow same note on different instruments.
        # (timestamp, channel, note_num).
        self._off_queue: List[Tuple[float, int, int]] = [] 
        # {(channel, note_num): count}.
        self._active_notes: Dict[Tuple[int, int], int] = {} 
        
        self._lock = threading.Lock()

        # An event flag to wake up the scheduler immediately when needed.
        self._schedule_update = threading.Event()
        self._running = True

        self._scheduler_thread = threading.Thread(
            target=self._scheduler_loop, daemon=True
        )
        self._scheduler_thread.start()

    def _create_audio_player(self) -> pygame.midi.Output:
        port = pygame.midi.get_default_output_id()
        if port == -1:
            raise Exception("No MIDI output device found.")

        player = pygame.midi.Output(port)
        return player

    def _assign_channel(self, instrument_id: int) -> int:
        """Assigns an instrument to a MIDI channel if not already assigned."""
        if instrument_id not in self._instrument_to_channel:
            channel = self._next_available_channel
            self.player.set_instrument(instrument_id, channel)
            self._instrument_to_channel[instrument_id] = channel
            
            # Increment channel for next instrument (MIDI limit is 16 channels).
            # Channel 9 is traditionally reserved for percussion in General MIDI.
            self._next_available_channel = (self._next_available_channel + 1) % 16
            if self._next_available_channel == 9: 
                self._next_available_channel = 10
                
        return self._instrument_to_channel[instrument_id]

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
                    _, channel, note_num = heapq.heappop(self._off_queue)
                    key = (channel, note_num)

                    if key in self._active_notes:
                        self._active_notes[key] -= 1
                        if self._active_notes[key] <= 0:
                            self.player.note_off(note_num, 0, channel)
                            del self._active_notes[key]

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

    def play(self, input_data: Union[Base_Note_Token, List[Base_Note_Token]]):
        tokens = input_data if isinstance(input_data, list) else [input_data]
        now = time.perf_counter()

        with self._lock:
            for token in tokens:
                # Resolve token parameters.
                octave = token.octave if token.octave is not None else 3
                velocity = token.velocity if token.velocity is not None else 85
                duration_ms = token.duration_ms if token.duration_ms is not None else 500
                inst_id = token.instrument_id if token.instrument_id is not None else 0

                # Map instrument to channel.
                channel = self._assign_channel(inst_id)
                note_num = (octave + 1) * 12 + PITCH_MAP[token.pitch]

                # Trigger Note On with channel info.
                self.player.note_on(note_num, velocity, channel)
                
                # Update tracking using (channel, note_num) unique key.
                key = (channel, note_num)
                self._active_notes[key] = self._active_notes.get(key, 0) + 1

                stop_at = now + (duration_ms / 1000.0)
                heapq.heappush(self._off_queue, (stop_at, channel, note_num))

        # Notify scheduler that a new note exists.
        self._schedule_update.set()

    def refresh_audio_player(self):
        with self._lock:
            self.player.close()
            self.player = self._create_audio_player()
            # Re-initialize all previously used instruments on their respective channels.
            for inst_id, channel in self._instrument_to_channel.items():
                self.player.set_instrument(inst_id, channel)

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
