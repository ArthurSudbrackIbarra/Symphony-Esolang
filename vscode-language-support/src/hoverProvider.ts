import * as vscode from "vscode";

export class SymphonyHoverProvider implements vscode.HoverProvider {
  provideHover(
    document: vscode.TextDocument,
    position: vscode.Position,
    token: vscode.CancellationToken,
  ): vscode.ProviderResult<vscode.Hover> {
    const lineText = document.lineAt(position).text;

    // 1. Skip if the position is inside a comment.
    const commentIndex = lineText.indexOf("//");
    if (commentIndex !== -1 && position.character > commentIndex) {
      return null;
    }

    // 2. Get the word range at the current position.
    const wordRange = document.getWordRangeAtPosition(position);
    if (!wordRange) {
      return null;
    }

    // Raw word from VS Code (might include prefixes like _c4).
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
    // B. PREFIX DETECTION (Stripping from word + Backward Scan)
    // ---------------------------------------------------------
    let isLogicMuted = false;
    let isMusicMuted = false;
    let cleanWord = rawWord;

    // 1. Strip prefixes that VS Code included in the "word" (common with _).
    while (cleanWord.startsWith("!") || cleanWord.startsWith("_")) {
      if (cleanWord.startsWith("!")) {
        isLogicMuted = true;
      }
      if (cleanWord.startsWith("_")) {
        isMusicMuted = true;
      }
      cleanWord = cleanWord.substring(1);
    }

    // 2. Look backward from the word start for separated prefixes (e.g. "! c4").
    // Or prefixes VS Code considered separators (common with !).
    let searchIdx = wordRange.start.character - 1;
    while (searchIdx >= 0) {
      const char = lineText[searchIdx];
      if (char === "!") {
        isLogicMuted = true;
      } else if (char === "_") {
        isMusicMuted = true;
      } else if (char === " " || char === "\t") {
        // Continue searching past whitespace.
      } else {
        // Hit a different character (like a semicolon), stop searching.
        break;
      }
      searchIdx--;
    }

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
    // D. HANDLE LABELS (:label:)
    // ---------------------------------------------------------
    // Check if the raw word (or surrounding text) is a label.
    const labelRegex = /^:([a-zA-Z0-9_-]+):$/;
    // We check rawWord because cleanWord might have stripped a colon if parsed oddly.
    if (labelRegex.test(rawWord)) {
      return new vscode.Hover(
        new vscode.MarkdownString(
          `**Label** (\`${rawWord}\`)\n\nA destination marker for the Navigator (Note A). \n\nUse \`a ${rawWord}\` to jump here.`,
        ),
      );
    }

    // ---------------------------------------------------------
    // E. DISTINGUISH NOTES VS PARAMETERS
    // ---------------------------------------------------------
    // Calculate if this is the start of a statement to disambiguate params
    // We use the original wordRange start to determine position in line
    const textBeforeWord = lineText
      .substring(0, wordRange.start.character) // don't subtract prefix offset here, just use range
      .trimEnd();

    // It is start of statement if empty or ends with semicolon (ignoring prefixes we already parsed)
    // However, strictly speaking, params (v, d, i) shouldn't appear at start anyway.
    const isStartOfStatement =
      textBeforeWord.length === 0 || textBeforeWord.endsWith(";");

    // 1. Check for Duration Parameter (d + digits)
    if (!isStartOfStatement && /^d\d+$/.test(cleanWord)) {
      const ms = parseInt(cleanWord.substring(1));
      const type = ms < 600 ? "Staccato (Short)" : "Tenuto (Long)";
      return new vscode.Hover(
        new vscode.MarkdownString(
          `**Duration Parameter** (\`${cleanWord}\`)\n\n` +
            `Sets the note length to **${ms}ms**.\n\n` +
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
    // Uses cleanWord (so "_c4" becomes "c4")
    const noteRegex = /^([a-gA-G])([#b])?(\d*)$/;
    const noteMatch = cleanWord.match(noteRegex);

    if (noteMatch) {
      const root = noteMatch[1].toLowerCase();
      const acc = noteMatch[2] || "";
      const octave = noteMatch[3];
      const noteKey = root + acc;

      return this.getNoteHover(
        noteKey,
        cleanWord, // Pass the clean token for display
        octave,
        isLogicMuted,
        isMusicMuted,
      );
    }

    return null;
  }

  private getPercussionHover(
    word: string,
    isLogicMuted: boolean,
    isMusicMuted: boolean,
  ): vscode.Hover {
    let statusDesc = "";
    if (isLogicMuted && isMusicMuted) {
      statusDesc = "🔇 *(Full Mute: No Audio, No Logic)*";
    } else if (isLogicMuted) {
      statusDesc = "🧠 *(Logic Only: Audio Muted)*";
    } else if (isMusicMuted) {
      statusDesc = "🎵 *(Music Only: Logic Skipped)*";
    }

    return new vscode.Hover(
      new vscode.MarkdownString(
        `**Percussion** (\`${word}\`)\n\n` +
          `Triggers MIDI Drum Note **${word.substring(1)}**.\n\n` +
          statusDesc,
      ),
    );
  }

  private getNoteHover(
    noteKey: string,
    token: string,
    octave: string,
    isLogicMuted: boolean,
    isMusicMuted: boolean,
  ): vscode.Hover | null {
    let title = "";
    let category = "";
    let alteration = "";
    let rows: string[][] = [];

    // Identify Accidental details.
    if (noteKey.includes("#")) {
      alteration = " (Sharp #)";
    }
    if (noteKey.includes("b")) {
      alteration = " (Flat ♭)";
    }

    const displayNote = token.toUpperCase().replace("B", "♭").substring(0, 2);

    switch (noteKey) {
      case "c":
      case "b#":
        title = "Note C / B#";
        category = "Constants";
        rows = [
          ["0-40", "pp", "Push -1.0", "Push -0.1"],
          ["41-65", "p", "Push 0.1", "Push 0.01"],
          ["66-90", "mp", "Push 1.0", "Push 0.0"],
          ["91-110", "mf", "Push 10.0", "Push 100.0"],
          ["111-127", "ff", "Push PI", "Push Euler"],
        ];
        break;

      case "c#":
      case "db":
      case "d":
      case "d#":
      case "eb":
        title = `Note ${displayNote}`;
        category = "Arithmetic (a operator b)";
        rows = [
          ["0-40", "pp", "Increment (+ 1)", "Decrement (- 1)"],
          ["41-65", "p", "Multiply (a * b)", "Divide (a / b)"],
          ["66-90", "mp", "Add (a + b)", "Subtract (a - b)"],
          ["91-110", "mf", "Root (a ^ 1 / b)", "Power (a ^ b)"],
          ["111-127", "ff", "Modulo (a % b)", "Floor Div (a // b)"],
        ];
        break;

      case "e":
      case "fb":
        title = "Note E / F♭";
        category = "Transformers (Unary / Bitwise)";
        rows = [
          ["0-40", "pp", "Floor", "Ceil"],
          ["41-65", "p", "Bitwise AND", "Bitwise OR"],
          ["66-90", "mp", "Abs Value", "Negate"],
          ["91-110", "mf", "Bitwise XOR", "Bitwise NOT"],
          ["111-127", "ff", "Sqrt", "Natural Log (ln)"],
        ];
        break;

      case "f":
      case "e#":
      case "f#":
      case "gb":
        title = `Note ${displayNote}`;
        category = "Voice (Input / Output)";
        rows = [
          ["0-40", "pp", "Read Digit (0 - 9)", "Read Char (ASCII)"],
          ["41-65", "p", "Read Float", "Print Fixed (2 dec)"],
          ["66-90", "mp", "Print (ASCII)", "Print (Raw Num)"],
          ["91-110", "mf", 'Print Space (" ")', 'Print Newline ("\\n")'],
          ["111-127", "ff", "Print Hex", "Print Binary"],
        ];
        break;

      case "g":
      case "g#":
      case "ab":
        title = `Note ${displayNote}`;
        category = "Conductor (Stack Ops)";
        rows = [
          ["0-40", "pp", "Clear Stack", "Drop Top 2"],
          ["41-65", "p", "Rotate (Top 3)", "Nip (Drop 2nd)"],
          ["66-90", "mp", "Duplicate", "Drop Top"],
          ["91-110", "mf", "Swap", "Over (Copy 2nd)"],
          ["111-127", "ff", "Tuck", "Roll"],
        ];
        break;

      case "a":
      case "a#":
      case "bb":
        title = `Note ${displayNote}`;
        category = "Navigator (Flow Control)";
        rows = [
          ["0-40", "pp", "Jump if Zero", "Jump if ! Zero"],
          ["41-65", "p", "Jump if Positive (> 0)", "Jump if Negative (< 0)"],
          ["66-90", "mp", "Unconditional Jump", "Jump Prev Label"],
          ["91-110", "mf", "Jump Equal (a == b)", "Jump ! Equal (a != b)"],
          ["111-127", "ff", "Jump > (a > b)", "Jump < (a < b)"],
        ];
        break;

      case "b":
      case "cb":
        title = "Note B / C♭";
        category = "Critic (Logic / Comparison)";
        rows = [
          ["0-40", "pp", "Proximity (~ 1.0)", "Precision (~ 0.01)"],
          ["41-65", "p", "Less Than (a < b)", "Less / Eq (a <= b)"],
          ["66-90", "mp", "Equal (a == b)", "Not Equal (a != b)"],
          ["91-110", "mf", "Greater Than (a > b)", "Greater / Eq (a >= b)"],
          ["111-127", "ff", "Logical AND", "Logical OR"],
        ];
        break;

      default:
        return null;
    }

    const md = new vscode.MarkdownString();
    let headerIcon = "🎼";
    let statusDesc = "";

    if (isLogicMuted && isMusicMuted) {
      headerIcon = "🔇";
      statusDesc = "*(Full Mute: No Audio, No Logic)*";
    } else if (isLogicMuted) {
      headerIcon = "🧠";
      statusDesc = "*(Logic Only: Audio Muted)*";
    } else if (isMusicMuted) {
      headerIcon = "🎵";
      statusDesc = "*(Music Only: Logic Skipped)*";
    }

    md.appendMarkdown(`### ${headerIcon} ${title}${alteration}`);
    if (octave) {
      md.appendMarkdown(` (Octave ${octave})`);
    }
    md.appendMarkdown(`\n**Category**: ${category}\n\n`);
    if (statusDesc) {
      md.appendMarkdown(`${statusDesc}\n\n`);
    }

    md.appendMarkdown(
      `| Vel Range | Dynamics | Staccato (< 600ms) | Tenuto (>= 600ms) |\n`,
    );
    md.appendMarkdown(`| :--- | :--- | :--- | :--- |\n`);

    rows.forEach((row, index) => {
      const isDefault = index === 2;
      const marker = isDefault ? "★ " : "";
      const boldWrap = (s: string) => (isDefault ? `**${s}**` : s);

      md.appendMarkdown(
        `| ${boldWrap(row[0])} | ${boldWrap(row[1])} | ${marker}${boldWrap(
          row[2],
        )} | ${marker}${boldWrap(row[3])} |\n`,
      );
    });

    md.isTrusted = true;
    return new vscode.Hover(md);
  }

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
        `**Velocity Parameter** (\`${token}\`)\n\n` +
          `Value: **${val}**\n\n` +
          `Dynamics: **${dynamics}**`,
      ),
    );
  }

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
          "The entry point. The interpreter skips every note until this macro is reached.";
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
    md.appendMarkdown(`### ${title}\n`);
    md.appendCodeblock(fullToken, "symphony");
    md.appendMarkdown(`**Type**: ${type}\n\n`);
    md.appendMarkdown(desc);
    return new vscode.Hover(md);
  }
}
