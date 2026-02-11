import os
from engine.tokens import (
    Pitch,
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
)

# Get the directory of this python file to anchor our relative paths.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Sample directories.
DEMO_SAMPLES_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "samples", "demo")
)
MUSIC_SAMPLES_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "samples", "musics")
)
PROGRAM_SAMPLES_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "samples", "programs")
)

# Dedicated user files/directories.
USER_CONFIG_FILE = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "user", "config", "config.json")
)
USER_LOGS_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "user", "logs")
)
USER_MIDI_INPUT_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "user", "midi")
)
USER_SYMPHONY_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "user", "symphony")
)
USER_RECORDINGS_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "..", "..", "user", "recordings")
)

# Directory containing built-in Symphony libraries.
SYMPHONY_LIBS_DIR = os.path.abspath(
    os.path.join(SCRIPT_DIR, "libs")
)

# Reserved names for built-in Symphony libraries.
SYMPHONY_LIB_NAMES = [
    "math",
    "mutils",
    "strings",
]

# File extensions for Symphony files.
SYMPHONY_FILE_EXTENSION = ".symphony"
SYMPHONY_FILE_EXTENSION_SHORT = ".sypy"

# Name of the default main section in the interpreter.
# This section is active when not inside any user-defined section.
INTERPRETER_MAIN_SECTION_NAME = "__main__"

# Maps pitch enums to MIDI note numbers.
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

# List of note names for reference.
NOTE_NAMES = ["c", "c#", "d", "d#", "e", "f", "f#", "g", "g#", "a", "a#", "b"]

# Maps pitch enums to their corresponding Note Token classes.
NOTE_CLASSES_BY_PITCH = {
    # Flats.
    Pitch.CF: B_Note_Token,
    Pitch.DF: C_Sharp_Note_Token,
    Pitch.EF: D_Sharp_Note_Token,
    Pitch.FF: E_Note_Token,
    Pitch.GF: F_Sharp_Note_Token,
    Pitch.AF: G_Sharp_Note_Token,
    Pitch.BF: A_Sharp_Note_Token,

    # Naturals.
    Pitch.C: C_Note_Token,
    Pitch.D: D_Note_Token,
    Pitch.E: E_Note_Token,
    Pitch.F: F_Note_Token,
    Pitch.G: G_Note_Token,
    Pitch.A: A_Note_Token,
    Pitch.B: B_Note_Token,

    # Sharps.
    Pitch.CS: C_Sharp_Note_Token,
    Pitch.DS: D_Sharp_Note_Token,
    Pitch.ES: F_Note_Token,
    Pitch.FS: F_Sharp_Note_Token,
    Pitch.GS: G_Sharp_Note_Token,
    Pitch.AS: A_Sharp_Note_Token,
    Pitch.BS: C_Note_Token,
}

# Maps pitch enums to their string representations.
NOTE_NAMES_BY_PITCH = {
    Pitch.CF: "cb",
    Pitch.C: "c",
    Pitch.CS: "c#",
    Pitch.DF: "db",
    Pitch.D: "d",
    Pitch.DS: "d#",
    Pitch.EF: "eb",
    Pitch.E: "e",
    Pitch.ES: "e#",
    Pitch.FF: "fb",
    Pitch.F: "f",
    Pitch.FS: "f#",
    Pitch.GF: "gb",
    Pitch.G: "g",
    Pitch.GS: "g#",
    Pitch.AF: "ab",
    Pitch.A: "a",
    Pitch.AS: "a#",
    Pitch.BF: "bb",
    Pitch.B: "b",
    Pitch.BS: "b#",
}

# Mapping of natural pitches to their sharp counterparts for fallback matching.
# Used in the merger when a natural note in logic needs to match a sharp note in music.
SHARP_FALLBACK_MAP = {
    Pitch.C: Pitch.CS,
    Pitch.D: Pitch.DS,
    Pitch.F: Pitch.FS,
    Pitch.G: Pitch.GS,
    Pitch.A: Pitch.AS,
}

# Standard General MIDI percussion channel.
MIDI_PERCUSSION_CHANNEL = 9
