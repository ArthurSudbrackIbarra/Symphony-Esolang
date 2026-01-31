# 🎼 Symphony Esolang

**Where Code is Performance.**

Symphony is an interpreted stack-based esoteric programming language where the source code is a musical score. Instead of writing logic that executes instantly, you write a performance. As the audio plays, each note triggers its mapped instruction, meaning your programming logic flows at the exact same pace as the music.

<br />
<br />
<p align="center">
  <img src="assets/symphony-logo.png" alt="Scripts Creator Showcase" width="40%" />
</p>
<br />
<br />

https://github.com/user-attachments/assets/ef0c9db4-040a-47b2-8059-744720652fa9

**Full Demo Video:** https://youtu.be/jPbStUA1cMo

(The video is in portuguese, but YouTube auto-captions should help you understand most parts).

## 📊 Spectrum Memory (The Data Structure)

In most stack-based languages, you work with a single "bucket" of data. In Symphony, data is a **landscape**.

The language utilizes an **Array of Stacks**. Instead of one stack, you have a sequence of multiple stacks positioned side-by-side. This structure was specifically chosen to resemble the **bars you see in equalizers or spectrum analyzers** in musical contexts, such as DJ setups or music production software:

<p align="center">
<img src="assets/data-structure-vs-equalizer-comparison.gif" alt="Comparison Between Symphony Stacks And Equalizer Bars" width="70%" />
</p>

### 📍 The Pointer

To interact with this memory, Symphony uses a **Pointer**.

- The pointer `P` selects which stack you want to perform operations on.
- Only **one stack is active** at any given time.
- You can use specific instructions to move the pointer left or right across the array.
- When you execute a logic command (like adding a number or performing math), it only affects the stack currently highlighted by the pointer.

<p align="center">
<img src="assets/pointer.gif" alt="Pointer Moving Across Stacks" width="20%" />
</p>

### 🧱 Stack Logic: The "Top-Down" Rule

Each individual bar in the spectrum follows standard **LIFO (Last-In, First-Out)** stack behavior.

- **Push:** Adding data makes the bar grow taller.
- **Pop/Peek:** Operations are always performed on the **most recent element(s)** (the top of the stack).

```text
       [9]          <- Top (Most Recent)
[0]    [2]    [5]
[1]    [3]    [2]   <- Bottom (Oldest)
---    ---    ---
S0     S1     S2
       ^^
    (Pointer)
```

_In the example above, the pointer is on **S1**, so any instructions executed will only impact that stack. For instance, operations like copying or rounding (ceil/floor) will apply to the value `[9]`. Later on, we'll explore instructions that work with multiple elements or even interact across stacks, but for now, let's keep things simple._

<p align="center">
<img src="assets/stack-add-operations.gif" alt="ADD Instruction Examples (Stack)" width="20%" />
</p>

_The image above showcases two examples: the first demonstrates the add instruction (which adds the top two elements of the stack), and the second shows the sum all instruction (which consumes the entire stack to produce a single value)._

## 🪅 Fun Fact

When I was designing Symphony, I actually thought about making stacks lose elements every few instructions — kind of like how bars keep bouncing up and down in equalizers. That would mean you’d have to constantly "refresh" your data to keep it alive.

I also considered limiting how many elements each stack could hold, which would force people to spread data across more stacks, making the overall stack layout resemble a real audio spectrum even more.

In the end, I figured that was a little too evil (and would probably drive everyone crazy), so I dropped it.....

## 🎹 The Symphony "Score"

A `.symphony` (or `.sypy`) file works like a simplified, text-based version of a MIDI file. It lets you define the pitch, octave, velocity, and duration of each note. While it doesn't offer the full range of MIDI features, you can convert MIDI files into Symphony scores with minimal detail loss, often resulting in surprisingly great music.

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

// Full Specification: Note C, Octave 5, Velocity 105, Duration 500ms, Instrument 0 (Piano).
c5 v105 d500 i0
```

**Default Parameters:**
If parameters are not explicitly defined, Symphony assumes the following:

- **Default Velocity:** `85` (Mezzo-Piano / Level 3).
- **Default Duration:** `500ms` (Staccato).
- **Default Instrument:** `1` (Bright Acoustic Piano).

## 🎵 Performance Parameters

Instructions are determined by the **3D Mapping** of a note: its **Pitch**, **Velocity**, and **Duration**.

### 1. Velocity (`v`) (Volume & Dynamics)

Velocity (0–127) represents how hard a note is struck. In Symphony, this directly affects the **audio volume** and determines which of the 5 instruction categories is used.

| Level | Label                | MIDI Range | Description                   |
| ----- | -------------------- | ---------- | ----------------------------- |
| **1** | **Pianissimo (pp)**  | 0-40       | Very Soft Volume              |
| **2** | **Piano (p)**        | 41-65      | Soft Volume                   |
| **3** | **Mezzo-Piano (mp)** | **66-90**  | **Standard Volume (Default)** |
| **4** | **Mezzo-Forte (mf)** | 91-110     | Moderately Loud Volume        |
| **5** | **Fortissimo (ff)**  | 111-127    | Very Loud Volume              |

### 2. Duration (`d`) (Articulation)

The duration of a note determines its "Articulation," splitting every velocity level into two possible instructions:

- **Staccato (Short):** Any note with a duration `< 600ms` **(Default)**.
- **Tenuto (Long):** Any note with a duration `≥ 600ms`.

## ⏳ Rhythm & Performance

Symphony treats your source code as a chronological score. To understand how code is executed, imagine a **Vertical Playhead** scanning downward through your file.

The vertical position of a command determines exactly when it occurs in time. As the playhead passes over a line, every note and instruction on that row is triggered simultaneously. You can control the speed at which this playhead moves by adjusting the **BPM (Beats Per Minute)**.

### The Beat System

Symphony uses a strictly linear relationship between your code and the clock:

- **1 Line = 1 Beat:** Each row in your file represents a discrete unit of musical and logical time.
- **Empty Lines (Rests):** An empty line functions as a "Rest." The playhead still passes over it, but because there are no instructions, it creates a moment of silence in the audio and a pause in the logical execution.

```text
[set-bpm 120] // The playhead now moves at 120 beats per minute.
a             // Beat 1: Note A triggers.
b             // Beat 2: Note B triggers.
              // Beat 3: Rest (The playhead moves, but nothing happens).
              // Beat 4: Rest.
c             // Beat 5: Note C triggers.
```

By default, the playhead moves at **120 BPM**, meaning each line lasts exactly **500ms**. You can change this at any time using the `[set-bpm <value>]` macro.

<p align="center">
<img src="assets/playhead-line.gif" alt="Playhead Moving Down The Score" width="100%" />
</p>

_The image above illustrates two examples of the playhead moving down the score at different tempos. (Ignore the BPM values in the code, this is just a visual representation)._

### Simultaneity & Chords

To create complex musical textures — like chords, harmonies, or a melody with accompaniment — you can place multiple notes on the same line, separated by semicolons (`;`). When the playhead reaches that row, all notes on the line are triggered **simultaneously**. However, instructions are always processed from **left to right**.

```text
// Play a C-Major chord.
c; e; g;

// Play melody + accompaniment simultaneously.
e5
f5
g5;     c; e; g

// Combine macros and notes on one beat.
[set-bpm 140]; e5; g5; b5
```

## 🎻 Orchestration

Symphony is a multi-timbral environment, allowing you to assign different "voices" to your logic. You can utilize up to **15 simultaneous melodic instruments** plus a dedicated percussion layer.

### Melodic Instruments (`i`)

The `i` parameter defines the MIDI instrument ID for a note. Using different instruments is the best way to visually and auditorily distinguish different logical components of your program (e.g., using a Bass for counters and a Lead for output).

```text
c4 i1;   // Bright Acoustic Piano (Classical logic).
e4 i24;  // Nylon Guitar (Acoustic logic).
g4 i40;  // Violin (Orchestral logic).
```

Unlike the `v` and `d` parameters, the `i` parameter does **not affect instruction mapping**. It is purely aesthetic for now (maybe future versions will explore instrument-based logic).

Refer to the table below for the full list of general MIDI instrument numbers:

![General MIDI Instrument Numbers](assets/midi-instrument-program-numbers.png)

### Percussion (`p`)

Percussion events are defined using the `p` prefix followed by a general MIDI note number. Unlike melodic notes, percussion events are triggered by a **note number** representing a specific instrument or hit, rather than a pitch/octave combination.

```text
p36 v120; // Heavy Bass Drum hit.
p42 v80;  // Soft Hi-Hat tap.
```

Refer to the table below for common percussion note numbers:

![Common Percussion Map](assets/midi-percussion-key-map.png)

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

To perform an **Unconditional Jump**, use Note A with **Mezzo-Piano (mp) (66-90)** velocity and **Staccato** duration (default settings).

```text
:verse:
c3          // Push 1.
f           // Print as raw number.
[wait 1000] // Wait 1 second.

// Unconditional jump back to the :verse: label.
a :verse:
```

### How Jumps Work

1. **Audio Flow:** When a jump occurs, the audio engine immediately moves to the time-marker of the label.
2. **Targeting:** The label name must follow the Note A definition on the same line.
3. **Logical Flow:** If the jump condition is met (or is unconditional), the "performer" moves back or forward to that line in the score and continues playing from there.

> **Note:** **A#** and **B♭** notes can also be used for jumps.

> **Note:** Jumps are scoped to their current context. If you are inside a section, you can only jump to labels defined within that same section. Attempting to jump to a label outside the current section will not work.

## 🏗 Sections (Reusable Sequences)

Unlike **Labels**, which simply mark a point in time for the execution pointer to jump to, **Sections** are inert templates. A section is **not played** when it is defined; it only exists in memory until you explicitly invoke it.

Think of a section as a "blueprint" or a "function definition" that stays dormant until you choose to manifest it in your score.

### Invoking a Section

There are three ways to utilize a section:

- **`[call <name>]`** This is a **true function call**. When the playhead hits this macro, it pauses the current context, jumps to the section to execute its logic/music, and then **returns** to the exact point it left off.
  - Sections called with **[call]** have their own local labels and jumps, independent of the main score.
  - You can exit a section early using the `[exit]` macro.
- **`(inject <name>)`** A pre-processor command that physically "copy-pastes" the section’s content into your score before the performance begins.
- **`(overlay <name>)`** A pre-processor command that layers the section’s notes on top of your main timeline.

### Why Use Sections?

1. **Code Decoupling:** You no longer need to pollute your main logic lines with endless semicolons (e.g., `c4; e4; g4; p36; p42`). You can keep your drums in one section and your lead synth in another, maintaining a clean and readable workspace.
2. **DRY (Don't Repeat Yourself):** Define a drum loop or a complex mathematical routine once and reuse it throughout the score.
3. **Unlimited Layering:** You can overlay as many sections as you want simultaneously. You could have one section for a kick drum, one for a hi-hat, and three different sections for parallel bass harmonies, all playing alongside your main melody.

### Example: Using `(overlay)` to Layer Sections

```text
section kick_drum {
  p36 v110
  p36 v90; p49
}

section simple_bass {
  c2 i33 v60
  g1 i33 v60 d800
}

// === Main Performance ===

(overlay kick_drum on); (overlay simple_bass on) // Overlay both sections.
c // Will play c (from main) + p36 v110 (from kick_drum) + c2 i33 v60 (from simple_bass).
d // Will play d + p36 v90 + p49 + g1 i33 v60 d800.
e // Will play e + p36 v110 + c2 i33 v60 (the section content loops)...
```

## 📦 Imports

As your Symphony projects grow from simple melodies into complex orchestral pieces, you may want to organize your code into multiple files. Imports allow you to build a library of reusable sections — like a repertoire of drum patterns or math routines—that can be shared across different scores.

### Import Syntax

There are two ways to bring external sections into your current file:

#### **A. Selective Import**

Use this when you only need specific "blueprints" from a library. This keeps your namespace clean.

```text
import "cymbals.symphony" {
    heavy_crash,
    soft_ride
}

[call heavy_crash]
```

#### **B. Global Import**

Use this to import **every** section defined in the target file.

```text
import "piano_melodies.symphony"

(inject piano_intro)
(inject piano_outro)
```

#### **C. Built-in Libraries Import**

Symphony includes built-in libraries that provide common utilities (_DONE_) and musical patterns (_TO-DO_). You can import these libraries by name, without specifying a file extension or path.

```text
import "math"       // (Built-in) Math utilities.
import "strings"    // (Built-in) String manipulation functions.

c v100              // Push 10 onto the stack.
[call square_root]  // Call a section from the math library.
f                   // Print the square root of 10.
```

You can browse the available built-in libraries in the [`libs`](engine/src/engine/libs/) directory.

### Path Resolution

Symphony looks for files relative to the file currently doing the importing. You can include or omit the file extension; the interpreter will automatically check for `.symphony` and `.sypy`.

```text
import "./utils/helpers"        // Looks for helpers.symphony or helpers.sypy.
import "../drums/snares.sypy"   // Explicit path and extension.
```

> ⚠️ **Note:** If you import a local file **without specifying the extension**, make sure its name **does not conflict with any built-in library names**. To avoid ambiguity, it's recommended to always use the full file name with extension (e.g., `.symphony` or `.sypy`) for local imports.

### Dependency Chains

Symphony supports transitive imports. If your main file imports **Section A** from `file_1`, and **Section A** relies on **Section B** (which is imported from `file_2`), Symphony will automatically resolve the entire chain. You will have access to everything required to perform the requested logic.

### Section Overriding

In the event of a name collision (two sections having the same name), Symphony follows a **"Top-Level Priority"** rule. The section defined in the file "closest" to the main performance takes precedence.

## 🛠 The Instruction Set

In Symphony, the **Pitch** (C-B) determines the category, while **Velocity** and **Duration** determine the specific operation.

With **7 notes**, **5 velocity levels**, and **2 duration types**, the language provides **70 unique instructions** to manipulate the stack.

### Notes C/C#/B#: The Foundation (Constants)

Used to push primitive numbers onto the stack.

| Velocity (MIDI) | Staccato (Short)  | Tenuto (Long)                        |
| --------------- | ----------------- | ------------------------------------ |
| 0-40            | Push -1.0         | Push -0.1                            |
| 41-65           | Push 0.1          | Push 0.01                            |
| **66-90**       | **Push 1.0**      | **Push 0.0**                         |
| 91-110          | Push 10.0         | Push stack size _(before this push)_ |
| 111-127         | Push PI (3.14159) | Push Euler (2.71828)                 |

### Notes D/D#/E♭: The Artisan (Arithmetic)

Performs math between the top two elements (let **a** be the top element and **b** be the second element).

| Velocity (MIDI) | Staccato (Short)  | Tenuto (Long)           |
| --------------- | ----------------- | ----------------------- |
| 0-40            | Subtract (a - b)  | Subtract entire stack   |
| 41-65           | Multiply (a \* b) | Multiply entire stack   |
| **66-90**       | **Add (a + b)**   | **Sum entire stack**    |
| 91-110          | Power (a \*\* b)  | Divide (a / b)          |
| 111-127         | Modulo (a % b)    | Floor division (a // b) |

> **Simple operations** (e.g., add, subtract, multiply, etc.) take the top two elements from the stack (`a` and `b`), perform the calculation, and push the result back onto the stack.

> **Entire stack operations** consume all elements in the stack, apply the operation cumulatively, and push a single result.

### Notes E/F♭: The Transformer (Logical & Unary)

Performs logical operations or unary transformations.

| Velocity (MIDI) | Staccato (Short)          | Tenuto (Long)                  |
| --------------- | ------------------------- | ------------------------------ |
| 0-40            | Floor (round down)        | Ceil (round up)                |
| 41-65           | Logical OR (a OR b)       | Logical OR (entire stack)      |
| **66-90**       | **Logical AND (a AND b)** | **Logical AND (entire stack)** |
| 91-110          | Logical NOT (a)           | Logical NOT (entire stack)     |
| 111-127         | Negate sign (val \* -1)   | Absolute value                 |

> In Symphony, positive numbers are considered `True` and zero or negative numbers are considered `False` for logical operations.

> Logical instructions like **AND/OR/NOT** will push either `1.0` (True) or `0.0` (False) onto the stack.

### Notes F/F#/G♭: The Voice (I/O)

Handles all input and output operations.

| Velocity (MIDI) | Staccato (Short)  | Tenuto (Long)                    |
| --------------- | ----------------- | -------------------------------- |
| 0-40            | Read number       | Read multiple numbers            |
| 41-65           | Read char         | Read string                      |
| **66-90**       | **Print number**  | **Print entire stack (numbers)** |
| 91-110          | Print char        | Print entire stack (string)      |
| 111-127         | Print space (" ") | Print newline ("\n")             |

> Symphony stacks only store numeric values. Characters are represented by their ASCII codes, and strings are stored as sequences of ASCII numbers pushed onto the stack one after another.

### Notes G/G#/A♭: The Conductor (Stack Management)

Manipulates the order and state of the stacks.

| Velocity (MIDI) | Staccato (Short)                | Tenuto (Long)                                      |
| --------------- | ------------------------------- | -------------------------------------------------- |
| 0-40            | Move top element to next stack  | Move top element to previous stack                 |
| 41-65           | Pop top element                 | Clear entire stack                                 |
| **66-90**       | **Duplicate top element**       | **Make the next stack equal to the current stack** |
| 91-110          | Reverse first and last elements | Reverse entire stack                               |
| 111-127         | Swap top two elements           | Over (copy 2nd to top)                             |

### Notes A/A#/B♭: The Navigator (Control Flow)

Handles conditional jumps to labels. Let **a** be the top element and **b** be the second element.

| Velocity (MIDI) | Staccato (Short)       | Tenuto (Long)              |
| --------------- | ---------------------- | -------------------------- |
| 0-40            | Jump if zero           | Jump if not zero           |
| 41-65           | Jump if positive (> 0) | Jump if negative (< 0)     |
| **66-90**       | **Unconditional jump** | **Jump to previous label** |
| 91-110          | Jump if equal (a == b) | Jump if not equal (a != b) |
| 111-127         | Jump if a > b          | Jump if a < b              |

> **Jump Scope:** Jumps are limited to their current context. If you are inside a section, you can only jump to labels defined within that same section. Attempting to jump to a label outside the current section will not work.

### Notes B/C♭: The Ranger (Comparisons)

Handles range-based comparisons, proximity checks, and equality. Pushes **1.0 (True)** or **0.0 (False)** onto the stack. Let **a** be the top element, **b** be the second element, and **c** be the third element (if needed).

| Velocity (MIDI) | Staccato (Short)      | Tenuto (Long)             |
| --------------- | --------------------- | ------------------------- |
| 0-40            | Less than (a < b)     | Less or equal (a <= b)    |
| 41-65           | Greater than (a > b)  | Greater or equal (a >= b) |
| **66-90**       | **Equality (a == b)** | **All equal**             |
| 91-110          | Inequality (a != b)   | All unequal               |
| 111-127         | Proximity check       | Proximity range check     |

> For proximity Staccato, the top value (**a**) defines the proximity threshold. The next two values (**b** and **c**) are compared against this threshold, and the result is pushed onto the stack.

> For proximity Tenuto, the top value on the stack defines the allowed range. All other values on the stack are compared against this range, and the result is pushed onto the stack.

### Percussion Notes: Stack Pointer Movement

Percussion doesn't follow the pitch/velocity rules. It is solely used to move the [pointer](#-the-pointer) across your stacks.

| Note Number        | Action             |
| ------------------ | ------------------ |
| Odd (`e.g., p49`)  | Move pointer left  |
| Even (`e.g., p36`) | Move pointer right |

## Macros

Macros are special high-level instructions that control the environment and structure of your Symphony program. They do not produce sound or manipulate the stack directly but instead modify how the performance is executed or how the score is generated.

There are two distinct types of macros in Symphony:

1. **Performance Macros `[]` (Runtime):** These occur **live** as the music plays. When the playhead hits a bracketed instruction, the engine executes it.
2. **Generation Macros `()` (Parse-time):** These occur **before** the music starts. They are pre-processor commands that physically reshape the score (adding lines, merging tracks) before the first note is ever played.

### Performance Controls

- **`[start]`**: The entry point. The interpreter will skip every note and instruction until this macro is reached.
- **`[end]`**: Immediately stops the music and terminates the program.
- **`[wait <ms>]`**: Pauses the entire performance for a specific amount of milliseconds.
- **`[wait-beat <count>]`**: Pauses the performance for a specific number of beats (relative to the current BPM).
- **`[set-bpm <value>]`**: Sets the tempo of the performance in beats per minute (e.g., **[set-bpm 120]**).
  - To disable automatic timing and control all timing manually, use **[set-bpm off]**. This causes the interpreter to execute lines as quickly as possible, with no automatic delays between them. You are then responsible for all timing using the **[wait]** macro.
- **`[set-resolution <n>]`**: Sets the resolution for the performance. Each line will represent 1/`n` of a beat. For example, **[set-resolution 24]** means each line is 1/24th of a beat. This is especially important for files converted from MIDI, ensuring timing matches the original.

### Octave Macros

- **`[set-default-octave <val>]`**: Sets the default octave used when a note does not specify one.
- **`[force-octave <val>]`**: Forces all notes to use this octave, ignoring any specified value.
- **`[force-octave off]`**: Disables force mode and returns to normal note-based octave.
- **`[add-octave <offset>]`**: Adds an offset to each note's octave (unless force is active).
  - Despite being called **add** macros, you can also use negative values to decrease the octave. For example, **[add-octave -1]** will subtract one from the current octave.

### Velocity Macros

- **`[set-default-velocity <val>]`**: Sets the default velocity used when a note does not specify `v`.
- **`[force-velocity <val>]`**: Forces all notes to use this velocity, ignoring any specified value.
- **`[force-velocity off]`**: Disables force mode and returns to normal note-based velocity.
- **`[add-velocity <offset>]`**: Adds an offset to each note's velocity (unless force is active). For example, if a note is defined with velocity 80 and the offset is 20, the final velocity will be 100.

### Duration Macros

- **`[set-default-duration <ms>]`**: Sets the default duration used when a note does not specify `d`.
- **`[force-duration <ms>]`**: Forces all notes to use this duration, ignoring any specified value.
- **`[force-duration off]`**: Disables force mode and returns to normal note-based duration.
- **`[add-duration <offset>]`**: Adds an offset to each note's duration (unless force is active).

### Instrument Macros

- **`[set-default-instrument <id>]`**: Sets the default instrument used when a note does not specify `i`.
- **`[force-instrument <id>]`**: Forces all notes to use this instrument, ignoring any specified value.
- **`[force-instrument off]`**: Disables force mode and returns to normal note-based instrument.

### General Example

```text
[set-bpm 140]
[set-default-velocity 85]  // Default velocity if not specified.
[add-velocity 20]          // All notes get + 20 velocity (unless forced).
[force-velocity 120]       // All notes now use velocity 120.

c; e; g;                   // These will all play and execute at velocity 120.

[force-velocity off]       // Return to normal note-based behavior (+ offset).

[set-default-duration 500] // Default duration if not specified.
[add-duration 100]         // All notes get + 100ms duration (unless forced).
[force-duration 2000]      // All notes now use duration 2000ms.

[force-duration off]

[set-default-octave 4]     // Default octave if not specified.
[add-octave 1]             // All notes get +1 octave (unless forced).
[force-octave 5]           // All notes now use octave 5.
d; f; a;
[force-octave off]
```

## Generation Macros

**Generation Macros** are pre-processor instructions that dictate how the final music score is constructed. Unlike standard instructions, these macros act as "structural commands" for the parser. They allow you to inject silence, expand sections, or layer multiple tracks, effectively generating the final sequence of notes before the engine begins performance.

### Structural Macros (Single-Line)

The following macros must occupy their **own line**. Because they alter the vertical structure of the file (adding or expanding rows), any other instructions placed on the same line will be ignored during the generation process.

#### `(empty-lines <count>)`

Inserts a specific number of empty beats (rests) into the track. This is the primary tool for managing timing and spacing between musical phrases.

- **How it works:** The parser replaces this macro with `<count>` number of empty lines.
- **Example:**

  ```text
  c4
  (empty-lines 3)
  g4
  ```

  _Result: Plays C4, waits for 3 beats of silence, then plays G4._

#### `(inject <section_name> <count>)`

Acts as a "template expander." It takes the entire body of a defined `section` and injects it directly into the main track at that exact location.

- **How it works:** It is essentially a copy-paste command. If the section contains 8 lines of music, `(inject)` will expand the main file by 8 lines.
- **Example:**

  ```text
  (inject drum_intro)       // Injects the 'drum_intro' section once.
  (inject verse_melody 3)   // Injects the 'verse_melody' section three times.
  ```

  _Result: The parser expands these into the full raw instructions defined in those sections._

### Overlay Macros (Multitracking)

The `(overlay)` macro is the most powerful generation tool in Symphony. It transforms the sequencer from a single-track flow into a **multitrack workstation** by layering section content onto your main timeline without moving the "playhead" forward.

Unlike Structural Macros, `(overlay)` commands **can be placed on the same line as other instructions using the semicolon `;` operator**. This allows you to start multiple overlays simultaneously.

| Parameter     | Function                                                                                                                                                                       |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **`on`**      | Starts merging the section into the main track. The section begins on the **\*next line\*** and will loop until turned off or until the main track ends (program termination). |
| **`off`**     | Immediately stops the generation/merging of that specific section.                                                                                                             |
| **`<digit>`** | Merges the section for a fixed number of cycles (e.g., `(overlay bass 2)` plays the bass section twice then stops).                                                            |

**Key Behavior:**

- **Non-Destructive:** Overlays merge notes into existing lines. If your main track has a `c4` and your overlay has a `g4`, the generated line will become `c4; g4`.
- **Automatic Padding:** If your main track ends but an overlay is set to a specific `count`, the parser will automatically generate "virtual lines" to ensure the overlay completes its cycles.

### Comparison: `[call]` vs. `(inject)` vs. `(overlay)`

| Feature      | `[call <name>]`                          | `(inject <name>)`                               | `(overlay <name>)`                         |
| ------------ | ---------------------------------------- | ----------------------------------------------- | ------------------------------------------ |
| **Type**     | **Runtime**                              | **Generation**                                  | **Generation**                             |
| **Logic**    | **Function Call:** Executes and returns. | **Injection:** Pastes lines between main lines. | **Merging:** Layers lines onto main lines. |
| **Timing**   | Happens "live" during performance.       | Expands the file size before play.              | Stays "on top" of the timeline.            |
| **Playhead** | Jumps away and comes back.               | Moves forward as it expands.                    | Does not move the main playhead.           |
| **Best Use** | Complex logic, loops, or recursion.      | Reusing structural verses/bridges.              | Adding drums or parallel harmonies.        |

## 📚 Learning by Example

If you want to see Symphony in action, check out the **[Demos Directory](engine/samples/demo)**. These files are annotated programs designed to teach you the language from the ground up.

## 🚀 Running Your Symphony

Since Symphony is an interpreted language, you need to set up the engine environment before you can "perform" your code. The engine is built with **Python 3.13** and uses **uv** for high-performance dependency management.

### 1. Prerequisites

Ensure you have the following installed:

- **Python 3.13** (or later).
- **uv** (Python package installer and resolver).

If you don't have `uv` yet, you can install it via pip:

```bash
pip install uv
```

> For more details on uv, visit the [official documentation](https://docs.astral.sh/uv/).

### 2. Environment Setup

Navigate to the engine directory (ensure you are in the **root** engine directory):

```bash
cd ./engine
```

### 3. Executing a Performance

You can run the engine directly using `uv run`. This command will automatically create a virtual environment and install all required dependencies:

```bash
uv run ./src/engine/main.py
```

You'll have access to multiple options, including running a specific Symphony file, converting MIDI files to Symphony format, and additional features.
