from enum import Enum
from typing import Union


# Enum for musical pitches.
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

    def to_symphony_syntax(self) -> str:
        """Converts the token back to Symphony syntax representation."""
        raise NotImplementedError(
            "to_symphony_syntax method must be implemented in subclasses."
        )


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

        # Flags.
        self.ignore_instruction = ignore_instruction
        self.mute = mute


class Base_Note_Token(Base_Token):
    """Base class for all played notes."""

    def __init__(self, pitch: Pitch, config: Base_Note_Token_Config):
        super().__init__(is_macro=False)
        self.pitch = pitch
        self.duration_ms = config.duration_ms
        self.octave = config.octave

        velocity = config.velocity
        if velocity is not None and (velocity < 0 or velocity > 127):
            raise ValueError(f"Invalid velocity {velocity}. Must be between 0 and 127.")
        self.velocity = velocity

        instrument_id = config.instrument_id
        if instrument_id is not None and (instrument_id < 0 or instrument_id > 127):
            raise ValueError(
                f"Invalid instrument_id {instrument_id}. Must be between 0 and 127."
            )
        self.instrument_id = instrument_id

        self.ignore_instruction = config.ignore_instruction
        self.mute = config.mute

    def to_symphony_syntax(self) -> str:
        parts = []

        # Note head with mute/ignore indicators.
        # Inline import to avoid circular dependency.
        from engine.constants import NOTE_NAMES_BY_PITCH

        head = NOTE_NAMES_BY_PITCH[self.pitch]
        if self.mute:
            head = "!" + head
        if self.ignore_instruction:
            head = "_" + head
        parts.append(head)

        # Optional parameters.
        if self.octave is not None:
            parts[0] += str(self.octave)
        if self.velocity is not None:
            parts.append(f"v{self.velocity}")
        if self.duration_ms is not None:
            parts.append(f"d{self.duration_ms}")
        if self.instrument_id is not None:
            parts.append(f"i{self.instrument_id}")

        return " ".join(parts)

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

    def to_symphony_syntax(self) -> str:
        base_syntax = super().to_symphony_syntax()
        if self.target_label is not None:
            return f"{base_syntax} :{self.target_label}:"
        return base_syntax

    def __repr__(self):
        return f"{self.__class__.__name__}(Pitch={self.pitch}, Octave={self.octave}, Duration={self.duration_ms}, Velocity={self.velocity}, InstrumentID={self.instrument_id}, Mute={self.mute}, Ignore={self.ignore_instruction}, Label={self.target_label})"


class A_Sharp_Note_Token(Base_Note_Token):
    """Jump Instruction."""

    def __init__(self, config: Base_Note_Token_Config, target_label: Union[str, None]):
        super().__init__(Pitch.AS, config)
        self.target_label = target_label

    def to_symphony_syntax(self) -> str:
        base_syntax = super().to_symphony_syntax()
        if self.target_label is not None:
            return f"{base_syntax} :{self.target_label}:"
        return base_syntax

    def __repr__(self):
        return f"{self.__class__.__name__}(Pitch={self.pitch}, Octave={self.octave}, Duration={self.duration_ms}, Velocity={self.velocity}, InstrumentID={self.instrument_id}, Mute={self.mute}, Ignore={self.ignore_instruction}, Label={self.target_label})"


class B_Note_Token(Base_Note_Token):
    """Logical Comparison Instruction."""

    def __init__(self, config: Base_Note_Token_Config):
        super().__init__(Pitch.B, config)


# === Percussion Token ===


class Percussion_Token_Config:
    """Configuration class for percussion notes."""

    def __init__(
        self,
        note_number: int,
        velocity: Union[int, None],
        duration_ms: Union[int, None],
        ignore_instruction: bool = False,
        mute: bool = False,
    ):
        # Note Number: ranges from 0 to 127, as per General MIDI standard.
        self.note_number = note_number

        self.duration_ms = duration_ms

        # Velocity: ranges from 0 (silent) to 127 (max).
        self.velocity = velocity

        # Flags.
        self.ignore_instruction = ignore_instruction
        self.mute = mute


class Percussion_Token(Base_Token):
    """Percussion Token."""

    def __init__(self, config: Percussion_Token_Config):
        super().__init__(is_macro=False)
        self.note_number = config.note_number
        self.velocity = config.velocity
        self.duration_ms = config.duration_ms
        self.ignore_instruction = config.ignore_instruction
        self.mute = config.mute

    def to_symphony_syntax(self) -> str:
        parts = []

        # Note head with mute/ignore indicators.
        head = f"p{self.note_number}"
        if self.mute:
            head = "!" + head
        if self.ignore_instruction:
            head = "_" + head
        parts.append(head)

        # Optional parameters.
        if self.velocity is not None:
            parts.append(f"v{self.velocity}")
        if self.duration_ms is not None:
            parts.append(f"d{self.duration_ms}")

        return " ".join(parts)

    def __repr__(self):
        return f"{self.__class__.__name__}(NoteNumber={self.note_number}, Velocity={self.velocity}, Duration={self.duration_ms}, Mute={self.mute}, Ignore={self.ignore_instruction})"


# Empty Token.
class Empty_Token(Base_Token):
    """Empty Instruction, Does Nothing."""

    def __init__(self):
        super().__init__(is_macro=False)

    def to_symphony_syntax(self) -> str:
        return ""


# Label Token.
class Label_Token(Base_Token):
    """Label Instruction."""

    def __init__(self, label_name: str):
        super().__init__(is_macro=False)
        self.label_name = label_name

    def to_symphony_syntax(self) -> str:
        return f":{self.label_name}:"

    def __repr__(self):
        return f"{self.__class__.__name__}(Label={self.label_name})"


# === (Macros) ===


def macro_to_symphony_syntax(macro_name, *args) -> str:
    """Helper function to convert macro tokens to Symphony syntax."""
    args_str = " ".join(str(arg) for arg in args)
    if args_str:
        return f"[{macro_name} {args_str}]"
    return f"[{macro_name}]"


class Start_Token(Base_Token):
    """Start Instruction."""

    def __init__(self):
        super().__init__(is_macro=True)

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("start")


class Set_Default_Octave_Token(Base_Token):
    """Set Default Octave Instruction."""

    def __init__(self, octave: int):
        super().__init__(is_macro=True)
        self.octave = octave

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("set-default-octave", self.octave)

    def __repr__(self):
        return f"{self.__class__.__name__}(Octave={self.octave})"


class Force_Octave_Token(Base_Token):
    """Force Octave Instruction."""

    def __init__(self, enable: bool, octave: Union[int, None]):
        super().__init__(is_macro=True)
        self.enable = enable
        self.octave = octave

    def to_symphony_syntax(self) -> str:
        status = "on" if self.enable else "off"
        if self.enable:
            return macro_to_symphony_syntax("force-octave", status, self.octave)
        else:
            return macro_to_symphony_syntax("force-octave", status)

    def __repr__(self):
        return f"{self.__class__.__name__}(Enable={self.enable}, Octave={self.octave})"


class Add_Octave_Token(Base_Token):
    """Add Octave Offset Instruction."""

    def __init__(self, offset: int):
        super().__init__(is_macro=True)
        self.offset = offset

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("add-octave", self.offset)

    def __repr__(self):
        return f"{self.__class__.__name__}(Offset={self.offset})"


class Set_BPM_Token(Base_Token):
    """Set BPM Instruction."""

    def __init__(self, bpm: Union[int, None]):
        super().__init__(is_macro=True)
        # If bpm is None, it means that the timing between notes
        # will not be automatically managed by the engine.
        # Instead, the user must explicitly control spacing
        # using [wait] or [wait-beat] instructions.
        self.bpm = bpm

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("set-bpm", self.bpm)

    def __repr__(self):
        return f"{self.__class__.__name__}(BPM={self.bpm})"


class Wait_Token(Base_Token):
    """Wait Instruction."""

    def __init__(self, duration_ms: int):
        super().__init__(is_macro=True)
        self.duration_ms = duration_ms

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("wait", self.duration_ms)

    def __repr__(self):
        return f"{self.__class__.__name__}(Duration={self.duration_ms})"


class Wait_Beat_Token(Base_Token):
    """Wait N Beat(s) Instruction."""

    def __init__(self, beat_count: int):
        super().__init__(is_macro=True)
        self.beat_count = beat_count

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("wait-beat", self.beat_count)

    def __repr__(self):
        return f"{self.__class__.__name__}(Beats={self.beat_count})"


class Set_Resolution_Token(Base_Token):
    """Set Resolution Instruction."""

    def __init__(self, resolution: int):
        super().__init__(is_macro=True)
        self.resolution = resolution

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("set-resolution", self.resolution)

    def __repr__(self):
        return f"{self.__class__.__name__}(Resolution={self.resolution})"


class Set_Default_Duration_Token(Base_Token):
    """Set Default Duration Instruction."""

    def __init__(self, duration_ms: int):
        super().__init__(is_macro=True)
        self.duration_ms = duration_ms

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("set-default-duration", self.duration_ms)

    def __repr__(self):
        return f"{self.__class__.__name__}(Duration={self.duration_ms})"


class Force_Duration_Token(Base_Token):
    """Force Duration Instruction."""

    def __init__(self, enable: bool, duration_ms: Union[int, None]):
        super().__init__(is_macro=True)
        self.enable = enable
        self.duration_ms = duration_ms

    def to_symphony_syntax(self) -> str:
        status = "on" if self.enable else "off"
        if self.enable:
            return macro_to_symphony_syntax("force-duration", status, self.duration_ms)
        else:
            return macro_to_symphony_syntax("force-duration", status)

    def __repr__(self):
        return f"{self.__class__.__name__}(Enable={self.enable}, Duration={self.duration_ms})"


class Add_Duration_Token(Base_Token):
    """Add Duration Offset Instruction."""

    def __init__(self, offset: int):
        super().__init__(is_macro=True)
        self.offset = offset

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("add-duration", self.offset)

    def __repr__(self):
        return f"{self.__class__.__name__}(Offset={self.offset})"


class Set_Default_Velocity_Token(Base_Token):
    """Set Default Velocity Instruction."""

    def __init__(self, velocity: int):
        super().__init__(is_macro=True)

        if velocity < 0 or velocity > 127:
            raise ValueError(f"Invalid velocity {velocity}. Must be between 0 and 127.")

        self.velocity = velocity

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("set-default-velocity", self.velocity)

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

    def to_symphony_syntax(self) -> str:
        status = "on" if self.enable else "off"
        if self.enable:
            return macro_to_symphony_syntax("force-velocity", status, self.velocity)
        else:
            return macro_to_symphony_syntax("force-velocity", status)

    def __repr__(self):
        return (
            f"{self.__class__.__name__}(Enable={self.enable}, Velocity={self.velocity})"
        )


class Add_Velocity_Token(Base_Token):
    """Add Velocity Offset Instruction."""

    def __init__(self, offset: int):
        super().__init__(is_macro=True)
        self.offset = offset

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("add-velocity", self.offset)

    def __repr__(self):
        return f"{self.__class__.__name__}(Offset={self.offset})"


class Set_Default_Instrument_Token(Base_Token):
    """Set Default Instrument Instruction."""

    def __init__(self, instrument_id: int):
        super().__init__(is_macro=True)
        self.instrument_id = instrument_id

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("set-default-instrument", self.instrument_id)

    def __repr__(self):
        return f"{self.__class__.__name__}(InstrumentID={self.instrument_id})"


class Force_Instrument_Token(Base_Token):
    """Force Instrument Instruction."""

    def __init__(self, enable: bool, instrument_id: Union[int, None]):
        super().__init__(is_macro=True)
        self.enable = enable
        self.instrument_id = instrument_id

    def to_symphony_syntax(self) -> str:
        status = "on" if self.enable else "off"
        if self.enable:
            return macro_to_symphony_syntax(
                "force-instrument", status, self.instrument_id
            )
        else:
            return macro_to_symphony_syntax("force-instrument", status)

    def __repr__(self):
        return f"{self.__class__.__name__}(Enable={self.enable}, InstrumentID={self.instrument_id})"


class Call_Token(Base_Token):
    """Call Instruction."""

    def __init__(self, section_name: str, repeat_count: int):
        super().__init__(is_macro=True)
        self.section_name = section_name
        self.repeat_count = repeat_count

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("call", self.section_name, self.repeat_count)

    def __repr__(self):
        return f"{self.__class__.__name__}(Section={self.section_name}, RepeatCount={self.repeat_count})"


class Exit_Token(Base_Token):
    """Exit Instruction (Exits Current Section)."""

    def __init__(self):
        super().__init__(is_macro=True)

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("exit")


class End_Token(Base_Token):
    """End Instruction."""

    def __init__(self):
        super().__init__(is_macro=True)

    def to_symphony_syntax(self) -> str:
        return macro_to_symphony_syntax("end")
