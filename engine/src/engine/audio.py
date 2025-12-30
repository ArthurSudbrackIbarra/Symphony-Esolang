import pygame.midi
import threading
import time
from typing import List, Union
from engine.token import Base_Note_Token, Velocity, Pitch


class Symphony_Audio:
    PITCH_MAP = {
        Pitch.C: 0, Pitch.CS: 1, Pitch.D: 2, Pitch.DS: 3,
        Pitch.E: 4, Pitch.F: 5, Pitch.FS: 6, Pitch.G: 7,
        Pitch.GS: 8, Pitch.A: 9, Pitch.AS: 10, Pitch.B: 11
    }

    VELOCITY_MAP = {
        Velocity.PIANO: 45,
        Velocity.MEZZO: 80,
        Velocity.FORTE: 120
    }

    def __init__(self, instrument_id: int = 0):
        pygame.midi.init()
        port = pygame.midi.get_default_output_id()
        if port == -1:
            raise Exception("No MIDI output device found.")
        self.player = pygame.midi.Output(port)
        self.player.set_instrument(instrument_id)

    def _token_to_midi(self, token: Base_Note_Token):
        note_num = (token.octave + 1) * 12 + self.PITCH_MAP[token.pitch]
        vel_num = self.VELOCITY_MAP[token.velocity]
        return note_num, vel_num

    def _play_note_thread(self, note_num: int, vel_num: int, duration_ms: int):
        """Worker for a single specific note's lifecycle."""
        self.player.note_on(note_num, vel_num)

        # Wait for this specific note's unique duration.
        time.sleep(duration_ms / 1000.0)

        self.player.note_off(note_num, vel_num)

    def play(self, input_data: Union[Base_Note_Token, List[Base_Note_Token]]):
        """
        Accepts one or more tokens and triggers them all.
        Each note handles its own duration independently.
        """
        tokens = input_data if isinstance(input_data, list) else [input_data]

        for token in tokens:
            note_num, vel_num = self._token_to_midi(token)

            # Spawn a dedicated thread for this specific note.
            threading.Thread(
                target=self._play_note_thread,
                args=(note_num, vel_num, token.duration_ms),
                daemon=True
            ).start()

    def close(self):
        self.player.close()
        pygame.midi.quit()
