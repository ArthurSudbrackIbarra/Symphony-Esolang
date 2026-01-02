# 🎼 Symphony Esolang

**Where Code is Performance.**

Symphony is an interpreted stack-based esoteric programming language where the source code is a musical score. Instead of writing logic that executes instantly, you write a performance. As the audio plays, each note triggers its mapped instruction, meaning your programming logic flows at the exact same pace as the music.

<p align="center">
  <!-- Add your app screenshot or logo here -->
  <img src="readme/symphony-logo.png" alt="Scripts Creator Showcase" width="70%" />
</p>

## 🎹 The Symphony "Score"

A `.symphony` file functions similarly to a text-based MIDI file. It allows you to specify the pitch, octave, velocity, and duration of every note. While it is more limited than a full MIDI environment, MIDI files can be converted into Symphony scores to create complex programs that sound like real music.

### Basic Syntax & Prefixes

Each line represents a musical event. You can control how a note is treated using prefixes:

```text
// This is a .symphony file!

[start]      // Macro: The execution start point.

a            // Plays Note A (default octave, velocity, and duration).
a2           // Plays Note A in the 2nd octave.
f#           // F-Sharp.
Bb           // B-Flat (Note: Flats 'b' must be lowercase).

_c           // Music Only: Plays the note C, but skips the instruction logic.
!d           // Logic Only: Mutes the audio, but executes the instruction for D.
_!e          // Music & Logic Muted: Neither plays audio nor executes logic for E.

c5 v105 d500 // Full Specification: Note C, Octave 5, Velocity 105, Duration 500ms.
```

**Default Parameters:**
If parameters are not explicitly defined, Symphony assumes the following:

- **Default Velocity:** `110` (Mezzo-Forte / Level 4).
- **Default Duration:** `500ms` (Staccato).

## 🎵 Performance Parameters

Your logic is determined by the **3D Mapping** of a note: its **Pitch**, **Velocity**, and **Duration**.

### 1. Velocity (Volume & Dynamics)

Velocity (0–127) represents how hard a note is struck. In Symphony, this directly affects the **audio volume** and determines which of the 5 instruction categories is used.

| Level | Label                | MIDI Range   | Description                   |
| ----- | -------------------- | ------------ | ----------------------------- |
| **1** | **Pianissimo (pp)**  | 0 - 30       | Very Soft Volume              |
| **2** | **Piano (p)**        | 31 - 60      | Soft Volume                   |
| **3** | **Mezzo-Piano (mp)** | 61 - 90      | Moderate Volume               |
| **4** | **Mezzo-Forte (mf)** | **91 - 120** | **Standard Volume (Default)** |
| **5** | **Fortissimo (ff)**  | 121 - 127    | Maximum Volume                |

### 2. Duration (Articulation)

The duration of a note determines its "Articulation," splitting every velocity level into two possible instructions:

- **Staccato (Short):** Any note with a duration `< 1000ms` **(Default)**.
- **Tenuto (Long):** Any note with a duration `≥ 1000ms`.

## ⏳ Rhythm & Simultaneity

### The Beat System

Symphony uses a line-based rhythmic system based on the **BPM** (Beats Per Minute) of the performance.

- **1 Line = 1 Beat:** Each line of code represents one beat of time.
- **Empty Lines:** An empty line counts as a silent beat (a "rest"), allowing you to space out your logic and music.

```text
a  // Beat 1: Play A.
b  // Beat 2: Play B.
   // Beat 3: Rest (Silence).
c  // Beat 4: Play C.
```

### Chords & Multi-Layering (Simultaneous Execution)

To play multiple notes at the same time and execute their instructions simultaneously, use the **semicolon (`;`)**. This is the key to building complex logic and rich musical textures in a single beat.

```text
c; e; g;                  // A C-Major chord (3 notes played and 3 instructions executed).

[set-bpm 140]; e5; g5; b5 // Set tempo and play a chord on the same beat.
```

## 🧭 Labels & Navigation

In a musical score, you often have repeating sections like a Chorus or a Verse. Symphony handles control flow using **Labels** and the **Navigator (Note A)**.

### Defining Labels

Labels are defined by wrapping a name in double colons. They do not execute any logic or play any sound; they simply mark a point in the performance.

```text
:chorus:    // This marks a jump point named "chorus".
c; e; g;    // Some musical logic...
```

### Jumping (The Navigator)

To move the execution pointer to a label, use **Note A**. As seen in the [instruction set](#-the-instruction-set), Note A provides various conditions for jumping (Jump if Zero, Jump if Positive, etc.).

To perform an **Unconditional Jump**, use Note A with **Mezzo-Forte (mf)** velocity and **Staccato** duration (default settings).

```text
:verse:
c3          // Push 1.
f v35       // Print as raw number.
[wait 1000] // Wait 1 second.

// Unconditional jump back to the :verse: label.
a :verse:
```

### How Jumps Work

1. **Audio Flow:** When a jump occurs, the audio engine immediately moves to the time-marker of the label.
2. **Targeting:** The label name must follow the Note A definition on the same line.
3. **Logical Flow:** If the jump condition is met (or is unconditional), the "performer" moves back or forward to that line in the score and continues playing from there.

### Summary of Instruction Mapping

With **7 notes**, **5 velocity levels**, and **2 duration types**, the language provides **70 unique instructions** to manipulate the stack.

## 🛠 The Instruction Set

In Symphony, the **Pitch** (C-B) determines the category, while **Velocity** and **Duration** determine the specific operation.

### Note C: The Foundation (Constants)

Used to push primitive numbers onto the stack.

| Velocity | Staccato (Short)  | Tenuto (Long)        |
| -------- | ----------------- | -------------------- |
| pp       | Push -1.0         | Push -0.1            |
| p        | Push 0.1          | Push 0.01            |
| mp       | Push 10.0         | Push 100.0           |
| **mf**   | **Push 1.0**      | **Push 0.0**         |
| ff       | Push PI (3.14159) | Push Euler (2.71828) |

### Note D: The Artisan (Arithmetic)

Performs math between the top two elements (let **a** be the second element and **b** be the top element).

| Velocity | Staccato (Short)             | Tenuto (Long)               |
| -------- | ---------------------------- | --------------------------- |
| pp       | Increment (val + 1)          | Decrement (val - 1)         |
| p        | Multiply (a \* b)            | Divide (a / b)              |
| mp       | Root (a to the power of 1/b) | Power (a to the power of b) |
| **mf**   | **Add (a + b)**              | **Subtract (a - b)**        |
| ff       | Modulo (a % b)               | Floor Division (a // b)     |

### Note E: The Transformer (Bitwise & Unary)

Transforms single values or performs integer bitwise operations.

| Velocity | Staccato (Short)   | Tenuto (Long)               |
| -------- | ------------------ | --------------------------- |
| pp       | Floor (Round Down) | Ceil (Round Up)             |
| p        | Bitwise AND        | Bitwise OR                  |
| mp       | Bitwise XOR        | Bitwise NOT                 |
| **mf**   | **Absolute Value** | **Negate Sign (val \* -1)** |
| ff       | Square Root        | Natural Log (ln)            |

### Note F: The Voice (I/O)

Handles all input and output operations.

| Velocity | Staccato (Short)        | Tenuto (Long)                  |
| -------- | ----------------------- | ------------------------------ |
| pp       | Read Digit (0-9)        | Read ASCII Char                |
| p        | Read Floating Point     | Print Fixed-Point (2 decimals) |
| mp       | Print Space (" ")       | Print Newline ("\n")           |
| **mf**   | **Print as ASCII Char** | **Print as Raw Number**        |
| ff       | Print as Hexadecimal    | Print as Binary                |

### Note G: The Conductor (Stack Management)

Manipulates the order and state of the data stack.

| Velocity | Staccato (Short)              | Tenuto (Long)            |
| -------- | ----------------------------- | ------------------------ |
| pp       | Clear Stack                   | Drop Top 2 Elements      |
| p        | Rotate Top 3 (a b c -> b c a) | Nip (Remove 2nd Element) |
| mp       | Swap Top 2 Elements           | Over (Copy 2nd to Top)   |
| **mf**   | **Duplicate Top Element**     | **Drop Top Element**     |
| ff       | Tuck (Copy Top Below 2nd)     | Roll (Bottom to Top)     |

### Note A: The Navigator (Control Flow)

Handles conditional jumps to labels. Let **a** be the second element and **b** be the top element.

| Velocity | Staccato (Short)       | Tenuto (Long)              |
| -------- | ---------------------- | -------------------------- |
| pp       | Jump if Zero           | Jump if Not Zero           |
| p        | Jump if Positive (> 0) | Jump if Negative (< 0)     |
| mp       | Jump if Equal (a == b) | Jump if Not Equal (a != b) |
| **mf**   | **Unconditional Jump** | **Jump to Previous Label** |
| ff       | Jump if a > b          | Jump if a < b              |

### Note B: The Critic (Logic)

Pushes 1.0 (True) or 0.0 (False) onto the stack based on comparisons between **a** (2nd) and **b** (top).

| Velocity | Staccato (Short)       | Tenuto (Long)             |
| -------- | ---------------------- | ------------------------- |
| pp       | Proximity (Within 1.0) | Precision (Within 0.01)   |
| p        | Less Than (a < b)      | Less or Equal (a <= b)    |
| mp       | Greater Than (a > b)   | Greater or Equal (a >= b) |
| **mf**   | **Equality (a == b)**  | **Inequality (a != b)**   |
| ff       | Logical AND            | Logical OR                |

## Macros

Macros are silent instructions enclosed in brackets `[]`. They do not play audio or execute stack logic; instead, they control the environment, performance settings, and "force" specific parameters across the entire score.

### Performance Controls

- **`[start]`**: The entry point. The interpreter will skip every note and instruction until this macro is reached.
- **`[end]`**: Immediately stops the music and terminates the program.
- **`[wait <ms>]`**: Pauses the entire performance for a specific amount of milliseconds.
- **`[wait-beat <count>]`**: Pauses the performance for a specific number of beats (relative to the current BPM).
- **`[set-bpm <value>]`**: Changes the tempo of the performance (e.g., `[set-bpm 120]`).

Understood! I've updated the syntax for the "Force" macros to follow the `on <val>` or `off` pattern. This makes the macros much more readable as toggle switches.

### Instrument & Pitch Settings

- **`[set-instrument <id>]`**: Changes the MIDI instrument (General MIDI ID).
- **`[set-default-octave <val>]`**: Changes the octave used when a note doesn't have one specified (e.g., `c` vs `c5`).
- **`[force-octave on <val>]`**: Forces **all** subsequent notes to play at this octave, ignoring any specific octave markers on the notes themselves.
- **`[force-octave off]`**: Disables the override and returns to standard note-by-note octaves.

### Global Overrides (The "Force" Macros)

Force macros are powerful tools that allow you to change the logic of a song without rewriting the individual notes. Once a "Force" macro is active, **every note that follows** will use that specific value for both its audio volume and its instruction logic.

- **`[set-default-velocity <val>]`**: Sets the velocity used when `v` is not specified.
- **`[force-velocity on <val>]`**: Forces all notes to a specific velocity (0–127). This is useful for keeping a song at a consistent volume or locking the program into a specific logic level (like **mf**).
- **`[force-velocity off]`**: Returns velocity control to the individual notes.
- **`[force-duration on <ms>]`**: Forces all notes to a specific duration. This effectively locks the instruction set into either **Staccato** or **Tenuto** for the entire performance.
- **`[force-duration off]`**: Returns duration control to the individual notes.

```text
[set-bpm 140]
[set-instrument 1]      // Grand Piano.
[force-velocity on 115] // Lock everything to Mezzo-Forte logic.

c; e; g;                // These will all play and execute at velocity 115.
[force-velocity off]    // Return to normal note-based behavior.

[force-duration on 2000] // Lock everything to Tenuto (Long) instructions.
a; b; c;
[force-duration off]
```

This section provides clear instructions for setting up the environment and performing a Symphony score.

## 🚀 Running Your Symphony

Since Symphony is an interpreted language, you need to set up the engine environment before you can "perform" your code. The engine is built with **Python 3.13** and uses **uv** for high-performance dependency management.

### 1. Prerequisites

Ensure you have the following installed:

- **Python 3.13** (or later).
- **uv** (A fast Python package installer and resolver).

If you don't have `uv` yet, you can install it via pip:

```bash
pip install uv
```

> For more details on uv, visit the [official documentation](https://docs.astral.sh/uv/).

### 2. Environment Setup

Navigate to the engine directory. Note that the structure contains a nested engine folder; ensure you are in the **root** engine directory:

```bash
cd ./engine
```

Once inside, synchronize the environment and install all necessary dependencies using:

```bash
uv sync
```

### 3. Executing a Performance

To run the engine and execute a `.symphony` file, use the `uv run` command. You should point it to the main entry script:

```bash
uv run .\src\engine\main.py
```

You'll have access to multiple options, including running a specific Symphony file, converting MIDI files to Symphony format, and additional features.
