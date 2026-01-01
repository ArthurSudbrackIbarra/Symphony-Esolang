import pygame.midi
import time
from typing import Union

PITCH_NAMES = ["c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b"]


class Symphony_Live_Listener:
    def __init__(self, device_id: Union[int, None] = None):
        pygame.midi.init()

        # Use provided ID or default to the first input device found.
        if device_id is None:
            device_id = pygame.midi.get_default_input_id()

        if device_id == -1:
            raise IOError(
                "No MIDI input devices found. Check your instrument connection.")

        self.input_device = pygame.midi.Input(device_id)

        # Tracks {note_num: start_time_ms}.
        self.active_notes = {}

        self.last_event_time = time.perf_counter()

        # Symphony settings.
        self.bpm = 120
        self.resolution = 24

    def _get_note_name(self, note_num):
        pitch = PITCH_NAMES[note_num % 12]
        octave = (note_num // 12) - 1
        return f"_{pitch}{octave}"

    def listen(self, callback):
        """
        Polls the MIDI device and triggers the callback with Symphony instructions.
        """
        print(
            f"Listening to MIDI Device ID: {pygame.midi.get_device_info(self.input_device.device_id)}")
        print("Press Ctrl+C to stop.")

        try:
            while True:
                if self.input_device.poll():
                    # Read up to 10 events.
                    midi_events = self.input_device.read(
                        10)

                    for event in midi_events:
                        # Event structure: [[status, data1, data2, data3], timestamp].
                        data, timestamp = event
                        status, note, velocity, _ = data  # type: ignore
                        current_time = time.perf_counter()

                        # Note on.
                        if status == 144 and velocity > 0:
                            # 1. Handle timing gap (wait-beats).
                            delta = current_time - self.last_event_time
                            beats_to_wait = round(
                                delta * (self.bpm / 60) * self.resolution)

                            if beats_to_wait > 0:
                                callback(f"[wait-beat {beats_to_wait}]")

                            # 2. Start tracking the note.
                            self.active_notes[note] = (current_time, velocity)
                            self.last_event_time = current_time

                        # Note off.
                        elif status == 128 or (status == 144 and velocity == 0):
                            if note in self.active_notes:
                                start_time, on_velocity = self.active_notes.pop(
                                    note)

                                duration_ms = round(
                                    (current_time - start_time) * 1000)

                                # 3. Format and send Symphony note.
                                note_name = self._get_note_name(note)
                                instruction = f"{note_name} v{on_velocity} d{duration_ms}"
                                callback(instruction)

                # Small sleep to prevent high CPU usage.
                time.sleep(0.001)

        except KeyboardInterrupt:
            print("\nListener stopped.")
        finally:
            self.input_device.close()
            pygame.midi.quit()
