import * as vscode from "vscode";
import {
  SYMPHONY_FILE_EXTENSION,
  SYMPHONY_FILE_EXTENSION_SHORT,
  resolveImportPath,
} from "./shared";

export class SymphonyHoverProvider implements vscode.HoverProvider {
  provideHover(
    document: vscode.TextDocument,
    position: vscode.Position,
    token: vscode.CancellationToken,
  ): vscode.ProviderResult<vscode.Hover> {
    const lineText = document.lineAt(position).text;

    // Skip if the position is inside a comment.
    const commentIndex = lineText.indexOf("//");
    if (commentIndex !== -1 && position.character > commentIndex) {
      return null;
    }

    // Get the word range at the current position using the custom regex.
    const wordRange = document.getWordRangeAtPosition(
      position,
      /[\w\[\]\(\):!_#b\d-]+/,
    );
    if (!wordRange) {
      return null;
    }

    // Raw word from VS Code (includes prefixes like _!c4).
    const rawWord = document.getText(wordRange);

    // ---------------------------------------------------------
    // A. HANDLE MACROS (Start with [ or ())
    // ---------------------------------------------------------

    const macroRange = document.getWordRangeAtPosition(
      position,
      /\[[\w\s-]+\]|\([\w\s-]+\)/,
    );
    if (macroRange) {
      const fullMacro = document.getText(macroRange);
      const macroNameMatch = fullMacro.match(/^[\(\[]([a-zA-Z0-9_-]+)/);
      if (macroNameMatch) {
        return this.getMacroHover(macroNameMatch[1], fullMacro);
      }
    }

    // ---------------------------------------------------------
    // B. PREFIX DETECTION
    // ---------------------------------------------------------

    // Check if prefix exists anywhere in the raw word.
    // "_" means Logic is Muted, "!" means Music is Muted.
    const isLogicMuted = rawWord.includes("_");
    const isMusicMuted = rawWord.includes("!");

    // Remove the prefixes to get the core instruction.
    const cleanWord = rawWord.replace(/[!_]/g, "");

    // ---------------------------------------------------------
    // C. HANDLE SECTIONS
    // ---------------------------------------------------------

    if (lineText.trim().startsWith("section")) {
      if (cleanWord === "section") {
        return new vscode.Hover(
          new vscode.MarkdownString(
            `**Section Keyword**\n\nDefines a reusable block of music. Sections are inert (not played) until triggered via \`[call]\` or \`(inject)\`.`,
          ),
        );
      } else {
        return new vscode.Hover(
          new vscode.MarkdownString(
            `**Section Definition** (\`${cleanWord}\`)\n\nName of the section. Reference this name in Macros.`,
          ),
        );
      }
    }

    // ---------------------------------------------------------
    // D. HANDLE IMPORTS
    // ---------------------------------------------------------

    if (lineText.trim().startsWith("import")) {
      // Handle the keyword "import".
      if (cleanWord === "import") {
        return new vscode.Hover(
          new vscode.MarkdownString(
            `**Import Keyword**\n\nBrings in external Symphony files and their sections.`,
          ),
        );
      }

      // Handle the Path String (e.g. "cymbals").
      // Matches: import "something" OR import "something" { ... }
      const pathRegex = /import\s+"([^"]+)"/;
      const match = pathRegex.exec(lineText);

      if (match) {
        const importPath = match[1];
        // Calculate start and end positions of the quote content.
        const startCol = lineText.indexOf(importPath);
        const endCol = startCol + importPath.length;

        // Check if cursor is inside the quotes.
        if (position.character >= startCol && position.character <= endCol) {
          const resolvedPath = resolveImportPath(document.fileName, importPath);

          if (resolvedPath) {
            const md = new vscode.MarkdownString();
            md.appendMarkdown(`**Import Path**\n\n`);
            // Creates a clickable file link in the hover tooltip.
            md.appendMarkdown(
              `Path: [${resolvedPath}](${vscode.Uri.file(resolvedPath)})`,
            );
            return new vscode.Hover(md);
          } else {
            return new vscode.Hover(
              new vscode.MarkdownString(
                `**Import Error**: File not found.\n\nTried: \`${importPath}${SYMPHONY_FILE_EXTENSION}\`, \`${importPath}${SYMPHONY_FILE_EXTENSION_SHORT}\``,
              ),
            );
          }
        }
      }
    }

    // ---------------------------------------------------------
    // E. HANDLE LABELS (:label:)
    // ---------------------------------------------------------

    // Check if the raw word (or surrounding text) is a label.
    const labelRegex = /^:([a-zA-Z0-9_-]+):$/;
    if (labelRegex.test(rawWord)) {
      return new vscode.Hover(
        new vscode.MarkdownString(
          `**Label** (\`${rawWord}\`)\n\nA destination marker for the Navigator (Note A). \n\nUse \`a ${rawWord}\` to jump here.`,
        ),
      );
    }

    // ---------------------------------------------------------
    // F. DISTINGUISH NOTES VS PARAMETERS
    // ---------------------------------------------------------

    const textBeforeWord = lineText
      .substring(0, wordRange.start.character)
      .trimEnd();

    // Determine if we are at the start of a statement (after a semicolon or start of line).
    const isStartOfStatement =
      textBeforeWord.length === 0 || textBeforeWord.endsWith(";");

    // 1. Check for Duration Parameter (d + digits).
    if (!isStartOfStatement && /^d\d+$/.test(cleanWord)) {
      const ms = parseInt(cleanWord.substring(1));
      const type = ms < 600 ? "Staccato (Short)" : "Tenuto (Long)";
      return new vscode.Hover(
        new vscode.MarkdownString(
          `**Duration Parameter**\n\n` +
            `Value: **${ms}ms**\n\n` +
            `Articulation: **${type}**`,
        ),
      );
    }

    // 2. Check for Velocity Parameter.
    if (!isStartOfStatement && /^v\d+$/.test(cleanWord)) {
      return this.getVelocityHover(cleanWord);
    }

    // 3. Check for Instrument Parameter.
    if (!isStartOfStatement && /^i\d+$/.test(cleanWord)) {
      return new vscode.Hover(
        new vscode.MarkdownString(
          `**Instrument Parameter** (\`${cleanWord}\`)\n\nMIDI Instrument ID.`,
        ),
      );
    }

    // 4. Check for Percussion (p + digits).
    if (/^p\d+$/i.test(cleanWord)) {
      return this.getPercussionHover(cleanWord, isLogicMuted, isMusicMuted);
    }

    // 5. Check for NOTES (A-G).
    const noteRegex = /^([a-gA-G])([#b])?(\d*)$/;
    const noteMatch = cleanWord.match(noteRegex);

    if (noteMatch) {
      const root = noteMatch[1].toLowerCase();
      const acc = noteMatch[2] || "";
      const octave = noteMatch[3];
      const noteKey = root + acc;

      return this.getNoteHover(
        noteKey,
        cleanWord,
        octave,
        isLogicMuted,
        isMusicMuted,
        root,
        acc,
      );
    }

    return null;
  }

  // Generates the hover for percussion notes with status icons.
  private getPercussionHover(
    word: string,
    isLogicMuted: boolean,
    isMusicMuted: boolean,
  ): vscode.Hover {
    let statusDesc = "";
    if (isLogicMuted && isMusicMuted) {
      statusDesc = "*( Full Mute: No Audio, No Logic) *";
    } else if (isLogicMuted) {
      statusDesc = "*( Music Only: Logic Skipped )*";
    } else if (isMusicMuted) {
      statusDesc = "*( Logic Only: Audio Muted )*";
    }

    // const noteNum = word.substring(1);

    const md = new vscode.MarkdownString();

    // Title and category.
    md.appendMarkdown(`### 🥁 Percussion\n\n`);
    md.appendMarkdown(`**Category**: Stack Pointer Movement  \n`);
    if (statusDesc) {
      md.appendMarkdown(`${statusDesc}\n`);
    }

    // Table.
    md.appendMarkdown(
      `| Note Number | Action |\n| :--- | :--- |\n` +
        `| Odd ( e.g., **p49** ) | \`Move pointer left\` |\n` +
        `| Even ( e.g., **p36** ) | \`Move pointer right\` |\n\n`,
    );

    md.isTrusted = true;
    return new vscode.Hover(md);
  }

  // Generates the detailed table for Instructions based on Velocity and Duration.
  private getNoteHover(
    noteKey: string,
    token: string,
    octave: string,
    isLogicMuted: boolean,
    isMusicMuted: boolean,
    root: string,
    acc: string,
  ): vscode.Hover | null {
    let category = "";
    let rows: string[][] = [];

    // Identify Accidental details and format the note correctly (e.g., B♭).
    const displayAcc = acc === "b" ? "♭" : acc;
    const displayNote = root.toUpperCase() + displayAcc;

    switch (noteKey) {
      case "b#":
      case "c":
      case "c#":
      case "db":
        category = "Constants";
        rows = [
          ["0-40 (pp)", "Push -1.0", "Push -0.1"],
          ["41-65 (p)", "Push 0.1", "Push 0.01"],
          ["66-90 (mp)", "Push 1.0", "Push 0.0"],
          ["91-110 (mf)", "Push 10.0", "Push stack size (before this push)"],
          ["111-127 (ff)", "Push PI (3.14159)", "Push Euler (2.71828)"],
        ];
        break;

      case "d":
      case "d#":
      case "eb":
        category = "Arithmetic";
        rows = [
          ["0-40 (pp)", "Subtract (a - b)", "Subtract entire stack"],
          ["41-65 (p)", "Multiply (a * b)", "Multiply entire stack"],
          ["66-90 (mp)", "Add (a + b)", "Sum entire stack"],
          ["91-110 (mf)", "Power (a ** b)", "Divide (a / b)"],
          ["111-127 (ff)", "Modulo (a % b)", "Floor division (a // b)"],
        ];
        break;

      case "e":
      case "fb":
        category = "Transformers (Logical & Unary)";
        rows = [
          ["0-40 (pp)", "Floor (round down)", "Ceil (round up)"],
          ["41-65 (p)", "Logical OR (a OR b)", "Logical OR (entire stack)"],
          ["66-90 (mp)", "Logical AND (a AND b)", "Logical AND (entire stack)"],
          ["91-110 (mf)", "Logical NOT (a)", "Logical NOT (entire stack)"],
          ["111-127 (ff)", "Negate sign (val * -1)", "Absolute value"],
        ];
        break;

      case "e#":
      case "f":
      case "f#":
      case "gb":
        category = "Voice (Input / Output)";
        rows = [
          ["0-40 (pp)", "Read number", "Read multiple numbers"],
          ["41-65 (p)", "Read char", "Read string"],
          ["66-90 (mp)", "Print number", "Print entire stack (numbers)"],
          ["91-110 (mf)", "Print char", "Print entire stack (string)"],
          ["111-127 (ff)", 'Print space (" ")', 'Print newline ("\\n")'],
        ];
        break;

      case "g":
      case "g#":
      case "ab":
        category = "Conductor (Stack Management)";
        rows = [
          [
            "0-40 (pp)",
            "Move top element to next stack",
            "Move top element to previous stack",
          ],
          ["41-65 (p)", "Pop top element", "Clear entire stack"],
          [
            "66-90 (mp)",
            "Duplicate top element",
            "Make the next stack equal to the current stack",
          ],
          [
            "91-110 (mf)",
            "Reverse first and last elements",
            "Reverse entire stack",
          ],
          ["111-127 (ff)", "Swap top two elements", "Over (copy 2nd to top)"],
        ];
        break;

      case "a":
      case "a#":
      case "bb":
        category = "Navigator (Control Flow)";
        rows = [
          ["0-40 (pp)", "Jump if zero", "Jump if not zero"],
          ["41-65 (p)", "Jump if positive (> 0)", "Jump if negative (< 0)"],
          ["66-90 (mp)", "Unconditional jump", "Jump to previous label"],
          [
            "91-110 (mf)",
            "Jump if equal (a == b)",
            "Jump if not equal (a != b)",
          ],
          ["111-127 (ff)", "Jump if a > b", "Jump if a < b"],
        ];
        break;

      case "b":
      case "cb":
        category = "Ranger (Ranges, Proximity, Equality)";
        rows = [
          ["0-40 (pp)", "Less than (a < b)", "Less or equal (a <= b)"],
          ["41-65 (p)", "Greater than (a > b)", "Greater or equal (a >= b)"],
          ["66-90 (mp)", "Equality (a == b)", "All equal"],
          ["91-110 (mf)", "Inequality (a != b)", "All unequal"],
          ["111-127 (ff)", "Proximity check", "Proximity range check"],
        ];
        break;

      default:
        return null;
    }

    const md = new vscode.MarkdownString();
    let statusDesc = "";

    // Determine the status description based on mute flags.
    if (isLogicMuted && isMusicMuted) {
      statusDesc = "*( Full Mute: No Audio, No Logic )*";
    } else if (isLogicMuted) {
      statusDesc = "*( Music Only: Logic Skipped )*";
    } else if (isMusicMuted) {
      statusDesc = "*( Logic Only: Audio Muted )*";
    }

    // Header section.
    md.appendMarkdown(`### 🎼 Note ${displayNote}`);
    if (octave) {
      md.appendMarkdown(octave);
    }
    md.appendMarkdown(`\n\n**Category**: ${category}  \n`);

    if (statusDesc) {
      md.appendMarkdown(`${statusDesc}\n`);
    }

    // Table Header with consistent spacing.
    md.appendMarkdown(
      `| Velocity Range | Staccato (<600ms) | Tenuto (≥600ms) |\n`,
    );
    md.appendMarkdown(`| :--- | :--- | :--- |\n`);

    rows.forEach((row, index) => {
      // Index 2 represents the default mp dynamics.
      const isDefault = index === 2;

      // We use code spans for the instruction names to make them "pop" visually.
      const formatCell = (s: string) =>
        isDefault ? `**\`${s}\`**` : `\`${s}\``;
      const formatLabel = (s: string) => (isDefault ? `**${s}**` : s);

      md.appendMarkdown(
        `| ${formatLabel(row[0])} | ${formatCell(row[1])} | ${formatCell(row[2])} |\n`,
      );
    });

    md.isTrusted = true;
    return new vscode.Hover(md);
  }

  // Generates hover for velocity values.
  private getVelocityHover(token: string): vscode.Hover {
    const val = parseInt(token.substring(1));
    let dynamics = "";

    if (val <= 40) {
      dynamics = "pp (Pianissimo)";
    } else if (val <= 65) {
      dynamics = "p (Piano)";
    } else if (val <= 90) {
      dynamics = "mp (Mezzo-Piano) [Default]";
    } else if (val <= 110) {
      dynamics = "mf (Mezzo-Forte)";
    } else {
      dynamics = "ff (Fortissimo)";
    }

    return new vscode.Hover(
      new vscode.MarkdownString(
        `**Velocity Parameter**\n\n` +
          `Value: **${val}**\n\n` +
          `Dynamics: **${dynamics}**`,
      ),
    );
  }

  // Generates hover for macros like [start] or (inject).
  private getMacroHover(
    macroName: string,
    fullToken: string,
  ): vscode.Hover | null {
    let title = "";
    let desc = "";
    let type = "Performance Macro (Runtime)";

    switch (macroName) {
      case "start":
        title = "Start Execution";
        desc =
          "The entry point. The interpreter skips every instruction until this macro is reached.";
        break;
      case "end":
        title = "End Execution";
        desc = "Immediately stops the music and terminates the program.";
        break;
      case "wait":
        title = "Wait (Milliseconds)";
        desc =
          "Pauses the performance for the specified milliseconds (e.g., `[wait 1000]`).";
        break;
      case "wait-beat":
        title = "Wait (Beats)";
        desc = "Pauses the performance for a number of beats based on BPM.";
        break;
      case "set-bpm":
        title = "Set BPM";
        desc =
          "Sets the tempo (Beats Per Minute). Default is 120. Use `[set-bpm off]` for manual timing.";
        break;
      case "set-resolution":
        title = "Set Resolution";
        desc =
          "Sets lines per beat. e.g. `[set-resolution 24]` means 1 line = 1/24th beat.";
        break;
      case "call":
        title = "Function Call";
        desc =
          "Jumps to a section, performs it, and returns. Can repeat `n` times: `[call section_name 2]`.";
        break;
      case "set-default-octave":
        title = "Set Default Octave";
        desc = "Sets the octave used when a note implies none.";
        break;
      case "force-octave":
        title = "Force Octave";
        desc =
          "Locks ALL notes to this octave. Use `[force-octave off]` to disable.";
        break;
      case "add-octave":
        title = "Add Octave";
        desc = "Adds an offset to every note's octave (unless forced).";
        break;
      case "set-default-velocity":
        title = "Set Default Velocity";
        desc = "Sets the velocity used when a note implies none.";
        break;
      case "force-velocity":
        title = "Force Velocity";
        desc =
          "Locks ALL notes to this velocity. Use `[force-velocity off]` to disable.";
        break;
      case "add-velocity":
        title = "Add Velocity";
        desc = "Adds an offset to every note's velocity.";
        break;
      case "set-default-duration":
        title = "Set Default Duration";
        desc = "Sets the duration used when a note implies none.";
        break;
      case "force-duration":
        title = "Force Duration";
        desc =
          "Locks ALL notes to this duration. Use `[force-duration off]` to disable.";
        break;
      case "add-duration":
        title = "Add Duration";
        desc = "Adds an offset to every note's duration.";
        break;
      case "set-default-instrument":
        title = "Set Default Instrument";
        desc = "Sets the instrument used when a note implies none.";
        break;
      case "force-instrument":
        title = "Force Instrument";
        desc =
          "Locks ALL notes to this instrument. Use `[force-instrument off]` to disable.";
        break;
      case "empty-lines":
        type = "Generation Macro (Pre-Processor)";
        title = "Insert Empty Lines";
        desc = "Inserts `n` silent beats into the track before playing.";
        break;
      case "inject":
        type = "Generation Macro (Pre-Processor)";
        title = "Inject Section";
        desc =
          "Physically copy-pastes a section's lines into this spot before playing.";
        break;
      case "overlay":
        type = "Generation Macro (Pre-Processor)";
        title = "Overlay Section";
        desc =
          "Multitracking: Layers a section on top of the main track without moving the playhead.";
        break;
      default:
        if (fullToken.includes("off")) {
          desc = "Disables the forced parameter.";
        } else {
          return null;
        }
    }

    const md = new vscode.MarkdownString();
    md.appendMarkdown(`#### ${title}\n`);
    md.appendCodeblock(fullToken, "symphony");
    md.appendMarkdown(`Type: ${type}\n\n`);
    md.appendMarkdown(desc);
    return new vscode.Hover(md);
  }
}
