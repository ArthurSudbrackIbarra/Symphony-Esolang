from enum import Enum
from typing import Union


class Pitch(Enum):
    CF = "Cb"
    C = "C"
    CS = "C#"
    DF = "Db"
    D = "D"
    DS = "D#"
    EF = "Eb"
    E = "E"
    ES = "E#"
    FF = "Fb"
    F = "F"
    FS = "F#"
    GF = "Gb"
    G = "G"
    GS = "G#"
    AF = "Ab"
    A = "A"
    AS = "A#"
    BF = "Bb"
    B = "B"
    BS = "B#"


class Base_Token:
    """Base class for all tokens."""

    def __init__(self, is_macro: bool = False):
        self.is_macro = is_macro

    def __repr__(self):
        return f"{self.__class__.__name__}()"


class Base_Note_Token_Config:
    """Base configuration class for all played notes."""

    def __init__(
        self,
        octave: Union[int, None],
        duration_ms: Union[int, None],
        velocity: Union[int, None],
        instrument_id: Union[int, None],
        ignore_instruction: bool = False,
        mute: bool = False,
    ):
        # Octave: ranges from 0 to 8 depending on pitch.
        self.octave = octave
        self.duration_ms = duration_ms

        # Velocity: ranges from 0 (silent) to 127 (max).
        self.velocity = velocity

        # Instrument ID: MIDI instrument number (0-127).
        self.instrument_id = instrument_id

        self.ignore_instruction = ignore_instruction
        self.mute = mute


class Base_Note_Token(Base_Token):
    """Base class for all played notes."""

    def __init__(self, pitch: Pitch, config: Base_Note_Token_Config):
        super().__init__(is_macro=False)
        self.pitch = pitch
        self.duration_ms = config.duration_ms

        octave = config.octave
        if octave is not None and (octave < 0 or octave > 8):
            raise ValueError(
                f"Invalid octave {octave} for pitch {pitch}. Must be between 0 and 8."
            )
        self.octave = octave

        velocity = config.velocity
        if velocity is not None and (velocity < 0 or velocity > 127):
            raise ValueError(f"Invalid velocity {velocity}. Must be between 0 and 127.")
        self.velocity = velocity

        instrument_id = config.instrument_id
        # if instrument_id is not None and (instrument_id < 0 or instrument_id > 127):
        #     raise ValueError(f"Invalid instrument_id {instrument_id}. Must be between 0 and 127.")
        self.instrument_id = instrument_id

        self.ignore_instruction = config.ignore_instruction
        self.mute = config.mute

    def __repr__(self):
        return f"{self.__class__.__name__}(Pitch={self.pitch}, Octave={self.octave}, Duration={self.duration_ms}, Velocity={self.velocity}, InstrumentID={self.instrument_id}, Mute={self.mute}, Ignore={self.ignore_instruction})"


# === Specific Note Tokens ===


class C_Note_Token(Base_Note_Token):
    """Push Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.C, config)


class C_Sharp_Note_Token(Base_Note_Token):
    """Push Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.CS, config)


class D_Note_Token(Base_Note_Token):
    """Arithmetic Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.D, config)


class D_Sharp_Note_Token(Base_Note_Token):
    """Arithmetic Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.DS, config)


class E_Note_Token(Base_Note_Token):
    """Transform Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.E, config)


class F_Note_Token(Base_Note_Token):
    """Input/Output Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.F, config)


class F_Sharp_Note_Token(Base_Note_Token):
    """Input/Output Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.FS, config)


class G_Note_Token(Base_Note_Token):
    """Manipulate Stack Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.G, config)


class G_Sharp_Note_Token(Base_Note_Token):
    """Manipulate Stack Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.GS, config)


class A_Note_Token(Base_Note_Token):
    """Jump Instruction."""

    def __init__(self, config: Base_Note_Token_Config, target_label: Union[str, None]):
        super().__init__(Pitch.A, config)
        self.target_label = target_label

    def __repr__(self):
        return f"{self.__class__.__name__}(Pitch={self.pitch}, Octave={self.octave}, Duration={self.duration_ms}, Velocity={self.velocity}, InstrumentID={self.instrument_id}, Mute={self.mute}, Ignore={self.ignore_instruction}, Label={self.target_label})"


class A_Sharp_Note_Token(Base_Note_Token):
    """Jump Instruction."""

    def __init__(self, config: Base_Note_Token_Config, target_label: Union[str, None]):
        super().__init__(Pitch.AS, config)
        self.target_label = target_label

    def __repr__(self):
        return f"{self.__class__.__name__}(Pitch={self.pitch}, Octave={self.octave}, Duration={self.duration_ms}, Velocity={self.velocity}, InstrumentID={self.instrument_id}, Mute={self.mute}, Ignore={self.ignore_instruction}, Label={self.target_label})"


class B_Note_Token(Base_Note_Token):
    """Logical Comparison Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.B, config)


class Drums_Note_Token(Base_Note_Token):
    """Drums Note Instruction."""

    def __init__(self, note_number: int, config: Base_Note_Token_Config):
        # Pitch, octave and instrument_id are irrelevant for drums.
        super().__init__(Pitch.C, config)
        self.note_number = note_number

    def __repr__(self):
        return f"{self.__class__.__name__}(NoteNumber={self.note_number}, Velocity={self.velocity}, Duration={self.duration_ms}, Mute={self.mute}, Ignore={self.ignore_instruction})"


# Empty Token.
class Empty_Token(Base_Token):
    """Empty Instruction, Does Nothing."""

    def __init__(self):
        super().__init__(is_macro=False)


# === (Macros) ===


class Start_Token(Base_Token):
    """Start Instruction."""

    def __init__(self):
        super().__init__(is_macro=True)


class Label_Token(Base_Token):
    """Label Instruction."""

    def __init__(self, label_name: str):
        super().__init__(is_macro=True)
        self.label_name = label_name

    def __repr__(self):
        return f"{self.__class__.__name__}(Label={self.label_name})"


class Set_Default_Octave_Token(Base_Token):
    """Set Default Octave Instruction."""

    def __init__(self, octave: int):
        super().__init__(is_macro=True)
        self.octave = octave

    def __repr__(self):
        return f"{self.__class__.__name__}(Octave={self.octave})"


class Force_Octave_Token(Base_Token):
    """Force Octave Instruction."""

    def __init__(self, enable: bool, octave: Union[int, None]):
        super().__init__(is_macro=True)
        self.enable = enable
        self.octave = octave

    def __repr__(self):
        return f"{self.__class__.__name__}(Enable={self.enable}, Octave={self.octave})"


class Add_Octave_Token(Base_Token):
    """Add Octave Offset Instruction."""

    def __init__(self, offset: int):
        super().__init__(is_macro=True)
        self.offset = offset

    def __repr__(self):
        return f"{self.__class__.__name__}(Offset={self.offset})"


class Set_BPM_Token(Base_Token):
    """Set BPM Instruction."""

    def __init__(self, bpm: int):
        super().__init__(is_macro=True)
        self.bpm = bpm

    def __repr__(self):
        return f"{self.__class__.__name__}(BPM={self.bpm})"


class Wait_Token(Base_Token):
    """Wait Instruction."""

    def __init__(self, duration_ms: int):
        super().__init__(is_macro=True)
        self.duration_ms = duration_ms

    def __repr__(self):
        return f"{self.__class__.__name__}(Duration={self.duration_ms})"


class Wait_Beat_Token(Base_Token):
    """Wait N Beat(s) Instruction."""

    def __init__(self, beat_count: int):
        super().__init__(is_macro=True)
        self.beat_count = beat_count

    def __repr__(self):
        return f"{self.__class__.__name__}(Beats={self.beat_count})"


class Set_Resolution_Token(Base_Token):
    """Set Resolution Instruction."""

    def __init__(self, resolution: int):
        super().__init__(is_macro=True)
        self.resolution = resolution

    def __repr__(self):
        return f"{self.__class__.__name__}(Resolution={self.resolution})"


class Set_Default_Duration_Token(Base_Token):
    """Set Default Duration Instruction."""

    def __init__(self, duration_ms: int):
        super().__init__(is_macro=True)
        self.duration_ms = duration_ms

    def __repr__(self):
        return f"{self.__class__.__name__}(Duration={self.duration_ms})"


class Force_Duration_Token(Base_Token):
    """Force Duration Instruction."""

    def __init__(self, enable: bool, duration_ms: Union[int, None]):
        super().__init__(is_macro=True)
        self.enable = enable
        self.duration_ms = duration_ms

    def __repr__(self):
        return f"{self.__class__.__name__}(Enable={self.enable}, Duration={self.duration_ms})"


class Add_Duration_Token(Base_Token):
    """Add Duration Offset Instruction."""

    def __init__(self, offset: int):
        super().__init__(is_macro=True)
        self.offset = offset

    def __repr__(self):
        return f"{self.__class__.__name__}(Offset={self.offset})"


class Set_Default_Velocity_Token(Base_Token):
    """Set Default Velocity Instruction."""

    def __init__(self, velocity: int):
        super().__init__(is_macro=True)

        if velocity < 0 or velocity > 127:
            raise ValueError(f"Invalid velocity {velocity}. Must be between 0 and 127.")

        self.velocity = velocity

    def __repr__(self):
        return f"{self.__class__.__name__}(Velocity={self.velocity})"


class Force_Velocity_Token(Base_Token):
    """Force Velocity Instruction."""

    def __init__(self, enable: bool, velocity: Union[int, None]):
        super().__init__(is_macro=True)
        self.enable = enable

        if velocity is not None and (velocity < 0 or velocity > 127):
            raise ValueError(f"Invalid velocity {velocity}. Must be between 0 and 127.")

        self.velocity = velocity

    def __repr__(self):
        return (
            f"{self.__class__.__name__}(Enable={self.enable}, Velocity={self.velocity})"
        )


class Add_Velocity_Token(Base_Token):
    """Add Velocity Offset Instruction."""

    def __init__(self, offset: int):
        super().__init__(is_macro=True)
        self.offset = offset

    def __repr__(self):
        return f"{self.__class__.__name__}(Offset={self.offset})"


class Set_Default_Instrument_Token(Base_Token):
    """Set Default Instrument Instruction."""

    def __init__(self, instrument_id: int):
        super().__init__(is_macro=True)
        self.instrument_id = instrument_id

    def __repr__(self):
        return f"{self.__class__.__name__}(InstrumentID={self.instrument_id})"


class Force_Instrument_Token(Base_Token):
    """Force Instrument Instruction."""

    def __init__(self, enable: bool, instrument_id: Union[int, None]):
        super().__init__(is_macro=True)
        self.enable = enable
        self.instrument_id = instrument_id

    def __repr__(self):
        return f"{self.__class__.__name__}(Enable={self.enable}, InstrumentID={self.instrument_id})"


class End_Token(Base_Token):
    """End Instruction."""

    def __init__(self):
        super().__init__(is_macro=True)
