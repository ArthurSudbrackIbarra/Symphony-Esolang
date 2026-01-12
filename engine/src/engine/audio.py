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
    strictly reserved for Drums_Token objects.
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
        self._running = True

        # Initialize default melodic instrument.
        self._assign_channel(default_instrument_id)

        # Background thread that handles "Note Off" events precisely.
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
                # 1. Turn off any notes whose time has passed.
                while self._off_queue and self._off_queue[0][0] <= now:
                    _, channel, note_num = heapq.heappop(self._off_queue)
                    key = (channel, note_num)

                    if key in self._active_notes:
                        self._active_notes[key] -= 1
                        # Only stop the sound if all instances of this note on this channel are done.
                        if self._active_notes[key] <= 0:
                            self.player.note_off(note_num, 0, channel)
                            del self._active_notes[key]

                # 2. Check the next event time to determine sleep duration.
                if self._off_queue:
                    next_wake_time = self._off_queue[0][0]

            if next_wake_time:
                wait_seconds = next_wake_time - time.perf_counter()
                if wait_seconds > 0:
                    # Wait for timeout OR until self.play() triggers the event flag.
                    self._schedule_update.wait(timeout=wait_seconds)
            else:
                self._schedule_update.wait()

            self._schedule_update.clear()

    def play(
        self,
        input_data: Union[
            Base_Note_Token,
            Percussion_Token,
            List[Union[Base_Note_Token, Percussion_Token]],
        ],
    ):
        """
        Determines note properties based on token type and triggers MIDI output.
        """
        tokens = input_data if isinstance(input_data, list) else [input_data]
        now = time.perf_counter()

        with self._lock:
            for token in tokens:
                # 1. Handle Drum Tokens (Direct Note Access & Channel 9).
                if isinstance(token, Percussion_Token):
                    channel = MIDI_PERCUSSION_CHANNEL

                    # Use direct MIDI note number.
                    note_num = token.note_number

                    velocity = token.velocity if token.velocity is not None else 100
                    duration_ms = (
                        token.duration_ms if token.duration_ms is not None else 200
                    )

                # 2. Handle Melodic Tokens (Calculated Note & Dynamic Channel).
                else:
                    inst_id = (
                        token.instrument_id if token.instrument_id is not None else 1
                    )
                    channel = self._assign_channel(inst_id)

                    octave = token.octave if token.octave is not None else 3
                    note_num = (octave + 1) * 12 + PITCH_MAP[token.pitch]

                    velocity = token.velocity if token.velocity is not None else 85
                    duration_ms = (
                        token.duration_ms if token.duration_ms is not None else 500
                    )

                # Execute MIDI Note On.
                self.player.note_on(note_num, velocity, channel)

                # Register note for the scheduler.
                key = (channel, note_num)
                self._active_notes[key] = self._active_notes.get(key, 0) + 1

                stop_at = now + (duration_ms / 1000.0)
                heapq.heappush(self._off_queue, (stop_at, channel, note_num))

        # Wake up the scheduler thread to update its wait time.
        self._schedule_update.set()

    def clear_channel_mappings(self):
        """Clears all instrument to channel mappings."""
        with self._lock:
            self._instrument_to_channel.clear()
            self._next_available_channel = 0

    def refresh_audio_player(self):
        """Closes and re-opens the MIDI device, also clearing channel mappings."""
        with self._lock:
            self.player.close()
            self.player = self._create_audio_player()
            self.clear_channel_mappings()

    def close_audio_player(self):
        """Waits for all pending notes to finish, then shuts down the thread and device."""
        while True:
            with self._lock:
                if not self._off_queue:
                    break
            time.sleep(0.1)

        self._running = False
        self._schedule_update.set()
        self._scheduler_thread.join(timeout=1.0)
        self.player.close()
