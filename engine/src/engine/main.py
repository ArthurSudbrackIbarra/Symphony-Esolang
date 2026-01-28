import os

# Suppress the pygame support prompt for cleaner console output.
# (It wouldn't be shown anyway because of the clear_screen calls).
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "hide"

import sys
import json
from datetime import datetime
import pygame.midi
from engine.constants import SYMPHONY_FILE_EXTENSION, SYMPHONY_FILE_EXTENSION_SHORT
from engine.tokens import A_Note_Token, B_Note_Token, C_Note_Token
from engine.parser import Symphony_Parser
from engine.interpreter import Symphony_Interpreter, Symphony_Interpreter_Print_Config
from engine.midi import Symphony_Midi_Manager
from engine.writer import Symphony_Writer
from engine.merger import Symphony_Merger, MergeMode

# --- Path Constants ---

# Get the directory of this python file to anchor our relative paths.
script_dir = os.path.dirname(os.path.abspath(__file__))

# Define standard directories.
DEMO_SAMPLES_DIR = os.path.abspath(
    os.path.join(script_dir, "..", "..", "samples", "demo")
)
MUSIC_SAMPLES_DIR = os.path.abspath(
    os.path.join(script_dir, "..", "..", "samples", "musics")
)
PROGRAM_SAMPLES_DIR = os.path.abspath(
    os.path.join(script_dir, "..", "..", "samples", "programs")
)

# Dedicated user files/directories.
USER_CONFIG_FILE = os.path.abspath(
    os.path.join(script_dir, "..", "..", "user", "config", "config.json")
)
USER_LOGS_DIR = os.path.abspath(os.path.join(script_dir, "..", "..", "user", "logs"))
USER_MIDI_INPUT_DIR = os.path.abspath(
    os.path.join(script_dir, "..", "..", "user", "midi")
)
USER_SYMPHONY_DIR = os.path.abspath(
    os.path.join(script_dir, "..", "..", "user", "symphony")
)
USER_RECORDINGS_DIR = os.path.abspath(
    os.path.join(script_dir, "..", "..", "user", "recordings")
)


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def render_boxed_header(text, width=42):
    """Renders a boxed header with centered text, ensuring borders are aligned."""
    # We subtract 4 to account for the borders and padding: "┃ " and " ┃".
    max_text_width = width - 4

    # Truncate text if it's too long for the box, or it will break the border.
    if len(text) > max_text_width:
        text = text[: max_text_width - 3] + "..."

    padding_total = max_text_width - len(text)
    pad_left = padding_total // 2
    pad_right = padding_total - pad_left

    print("┏" + "━" * (width - 2) + "┓")
    print(f"┃ {' ' * pad_left}{text}{' ' * pad_right} ┃")
    print("┗" + "━" * (width - 2) + "┛\n")


def print_main_header():
    print("┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓")
    print("┃        🎼 SYMPHONY ESOLANG ENGINE        ┃")
    print("┃       Where code is a performance.       ┃")
    print("┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n")


def ensure_pygame_midi_initialized():
    """Ensures that pygame.midi is initialized."""
    if not pygame.midi.get_init():
        pygame.midi.init()


def load_user_config():
    """Loads or creates the user configuration file."""
    os.makedirs(os.path.dirname(USER_CONFIG_FILE), exist_ok=True)

    if not os.path.exists(USER_CONFIG_FILE):
        default_config = {
            "interpreter_printing": {
                "tokens": False,
                "instructions": False,
                "stacks": False,
            }
        }
        with open(USER_CONFIG_FILE, "w") as f:
            json.dump(default_config, f, indent=2)
        return default_config

    with open(USER_CONFIG_FILE, "r") as f:
        return json.load(f)


def save_user_config(config):
    """Saves the user configuration to file."""
    os.makedirs(os.path.dirname(USER_CONFIG_FILE), exist_ok=True)

    with open(USER_CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)


def list_files(
    directory_path=USER_SYMPHONY_DIR,
    extensions=[SYMPHONY_FILE_EXTENSION, SYMPHONY_FILE_EXTENSION_SHORT],
    no_files_message=f"No files found in '{USER_SYMPHONY_DIR}'.",
):
    """
    Helper to list files in a directory and let the user pick one.
    Returns the full path of the selected file or None if canceled/empty.
    """
    if not os.path.exists(directory_path):
        os.makedirs(directory_path, exist_ok=True)

    files = [
        f
        for f in os.listdir(directory_path)
        if any(f.lower().endswith(ext.lower()) for ext in extensions)
    ]

    if not files:
        print(f"\n[!] {no_files_message}")
        input("\nPress enter to go back...")
        return None

    clear_screen()
    possible_exts = "/".join(ext.upper() for ext in extensions)
    render_boxed_header(f"SELECT {possible_exts} FILE")

    for idx, f in enumerate(files):
        print(f"{idx + 1:2}. 📄 {f}")

    while True:
        selection = input(f"\nSelection (or 'c' to cancel): ").strip()

        if selection.lower() == "c":
            return None

        try:
            index = int(selection) - 1
            if 0 <= index < len(files):
                return os.path.join(directory_path, files[index])
            else:
                print(f"[!] Please choose a number between 1 and {len(files)}.")
        except ValueError:
            print("[!] Invalid input. Please enter a number.")


def execute_symphony_file(
    parser: Symphony_Parser, interpreter: Symphony_Interpreter, file_path: str
) -> int:
    """Parses and runs a symphony file, returning the exit code."""
    clear_screen()

    try:
        score, sections = parser.parse_file(file_path)
    except FileNotFoundError:
        print(f"❌ Error: File {file_path} not found.")
        return 1
    except Exception as e:
        # Add a period to the error message if not present.
        if hasattr(e, "args") and e.args and isinstance(e.args[0], str):
            if not e.args[0].endswith("."):
                e.args = (e.args[0] + ".",) + e.args[1:]
        print(f"❌ Parser Error: {e}")
        return 1

    interpreter.reset()

    print(f"✨ Initializing performance...")
    print(f"🎵 Score: {os.path.basename(file_path)}\n")

    try:
        interpreter.run_score(score, sections)
        print("\n✅ Performance finished.")
    except Exception as e:
        # Add a period to the error message if not present.
        if hasattr(e, "args") and e.args and isinstance(e.args[0], str):
            if not e.args[0].endswith("."):
                e.args = (e.args[0] + ".",) + e.args[1:]
        print(f"\n❌ Execution Error: {e}")
        return 1

    return 0


def merge_workflow(
    parser: Symphony_Parser, merger: Symphony_Merger, writer: Symphony_Writer
):
    """Handles the UI flow for merging two files with mode selection."""
    clear_screen()
    render_boxed_header("MERGE LOGIC INTO MUSIC")

    # 1. Select Music File.
    input("Step 1: Press Enter to select the MUSICAL base... ")
    music_path = list_files()
    if not music_path:
        return

    # 2. Select Logic File.
    clear_screen()
    print(f"🎻 Musical Base: {os.path.basename(music_path)}\n")
    input("Step 2: Press Enter to select the LOGICAL code... ")
    logic_path = list_files()
    if not logic_path:
        return

    # 3. Select Merge Mode.
    clear_screen()
    print(f"🎻 Musical Base: {os.path.basename(music_path)}")
    print(f"📜 Logical Code: {os.path.basename(logic_path)}\n")
    print("━━━━━━━━━━━━━━━━━━━━ STRATEGY ━━━━━━━━━━━━━━━━━━━━")
    print("1. REPLACE MODE (Realistic)")
    print("  Logic notes REWRITE musical velocity/duration.")
    print("  The notes you hear ARE the instructions.")
    print("  Note: Performance feel will be altered.")
    print("\n2. APPEND MODE (Illusion)")
    print("  Logic is added as silent 'ghost' notes.")
    print("  Music remains 100% original.")
    print("  Note: What you hear is an illusion of code.")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    choice = input("\nSelect mode (1 or 2): ").strip()
    selected_mode = MergeMode.APPEND_MUTED if choice == "2" else MergeMode.REPLACE

    # 4. Output Filename.
    clear_screen()
    print(f"🎻 Musical Base: {os.path.basename(music_path)}")
    print(f"📜 Logical Code: {os.path.basename(logic_path)}")
    print(
        f"⚙️  Strategy: {'APPEND (Illusion)' if choice == '2' else 'REPLACE (Realistic)'}"
    )
    output_name = input("\nNew file name: ").strip()
    if not output_name:
        output_name = "merged_output"
    if not output_name.lower().endswith(
        SYMPHONY_FILE_EXTENSION
    ) and not output_name.lower().endswith(SYMPHONY_FILE_EXTENSION_SHORT):
        output_name += SYMPHONY_FILE_EXTENSION

    output_path = os.path.join(USER_SYMPHONY_DIR, output_name)

    # 5. Perform Merge.
    try:
        print("\n[1/3] Parsing scores...")
        music_matrix, _ = parser.parse_file(music_path)
        logic_matrix, _ = parser.parse_file(logic_path)

        print("[2/3] Weaving logic into music...")
        result_matrix = merger.merge(music_matrix, logic_matrix, mode=selected_mode)

        print("[3/3] Saving final symphony...")
        writer.write_file(result_matrix, output_path)

        print("\n✅ Merge successful!")
        print(f"📂 Path: {output_path}")
        input("\nPress Enter to return to menu...")

    except Exception as e:
        print(f"\n❌ [!] Merge Failed: {e}")
        input("\nPress Enter to return...")


def main():
    # --- Initialization ---
    ensure_pygame_midi_initialized()

    user_config = load_user_config()
    print_config = user_config.get("interpreter_printing", {})

    parser = Symphony_Parser()
    interpreter = Symphony_Interpreter(
        Symphony_Interpreter_Print_Config(
            tokens=print_config.get("tokens", False),
            instructions=print_config.get("instructions", True),
            stacks=print_config.get("stacks", False),
        )
    )
    midi_manager = Symphony_Midi_Manager()
    writer = Symphony_Writer()
    merger = Symphony_Merger()

    # CLI workflow:
    # For now, only single file execution is supported via CLI args.
    args = sys.argv
    if len(args) > 1:
        file_path_arg = args[1]
        # Ensure the file has the correct extension.
        if not file_path_arg.lower().endswith(
            SYMPHONY_FILE_EXTENSION
        ) and not file_path_arg.lower().endswith(SYMPHONY_FILE_EXTENSION_SHORT):
            file_path_arg += SYMPHONY_FILE_EXTENSION

        # Resolve the absolute path relative to the user's current working directory.
        abs_file_path = os.path.abspath(os.path.join(os.getcwd(), file_path_arg))

        # Execute the file and exit.
        exit_code = execute_symphony_file(parser, interpreter, abs_file_path)
        interpreter.close_audio_player()
        pygame.midi.quit()
        sys.exit(exit_code)

    # Interactive menu loop workflow:
    try:
        while True:
            clear_screen()
            print_main_header()

            print("[1] 🎵 Run Your Symphony")
            print("[2] 📚 Sample Library")
            print("[3] 📻 Play a Recording")
            print("[4] 🎹 MIDI to Symphony Converter")
            print("[5] 🎙️  Live MIDI Performance")
            print("[6] 🛠️  Merge Logic into Music")
            print("[7] ⚙️  Configure Printing")
            print("[8] 🪲  Debugging Tools")
            print("[0] 🚪 Exit")

            choice = input("\nSelect an option: ").strip()

            # --- Option 1: Run local user file ---
            if choice == "1":
                ensure_pygame_midi_initialized()
                selected_file = list_files()
                if selected_file:
                    execute_symphony_file(parser, interpreter, selected_file)
                    input("\nPress enter to return to menu...")

            # --- Option 2: Run samples ---
            elif choice == "2":
                ensure_pygame_midi_initialized()
                clear_screen()
                render_boxed_header("SAMPLE CATEGORIES")
                print("1. 🎼 Music Examples")
                print("2. 🧪 Demo Examples")
                print("3. 💻 Program Examples")
                sub_choice = input("\nSelect category (or 'c' to cancel): ").strip()

                target_dir = None
                if sub_choice == "1":
                    target_dir = MUSIC_SAMPLES_DIR
                elif sub_choice == "2":
                    target_dir = DEMO_SAMPLES_DIR
                elif sub_choice == "3":
                    target_dir = PROGRAM_SAMPLES_DIR

                if target_dir:
                    selected_file = list_files(directory_path=target_dir)
                    if selected_file:
                        execute_symphony_file(parser, interpreter, selected_file)
                        input("\nPress enter to return to menu...")

            # --- Option 3: Run recording ---
            elif choice == "3":
                ensure_pygame_midi_initialized()
                selected_file = list_files(
                    directory_path=USER_RECORDINGS_DIR,
                    no_files_message="No recordings found. Use Option 5 to record!",
                )
                if selected_file:
                    execute_symphony_file(parser, interpreter, selected_file)
                    input("\nPress enter to return to menu...")

            # --- Option 4: MIDI to symphony ---
            elif choice == "4":
                ensure_pygame_midi_initialized()
                selected_midi = list_files(
                    directory_path=USER_MIDI_INPUT_DIR,
                    extensions=[".mid"],
                    no_files_message=f"No MIDI files found in '{USER_MIDI_INPUT_DIR}'.",
                )

                if selected_midi:
                    output_name = input("Output filename: ").strip()
                    if not output_name.lower().endswith(
                        SYMPHONY_FILE_EXTENSION
                    ) and not output_name.lower().endswith(
                        SYMPHONY_FILE_EXTENSION_SHORT
                    ):
                        output_name += SYMPHONY_FILE_EXTENSION

                    output_path = os.path.join(USER_SYMPHONY_DIR, output_name)

                    try:
                        print("\n⚙️  Converting...")
                        os.makedirs(USER_SYMPHONY_DIR, exist_ok=True)
                        midi_manager.convert_file(selected_midi, output_path)
                        print(f"✅ Conversion complete! Saved to {output_path}")
                    except Exception as e:
                        print(f"❌ [Error] Conversion failed: {e}")

                    input("\nPress enter to return to menu...")

            # --- Option 5: Real-time MIDI ---
            elif choice == "5":
                ensure_pygame_midi_initialized()
                try:
                    devices = midi_manager.list_midi_inputs()
                    if not devices:
                        print("\n[!] No MIDI input devices found.")
                        input("\nPress enter to return to menu...")
                        continue

                    clear_screen()
                    render_boxed_header("AVAILABLE MIDI INPUT DEVICES")
                    for idx, name in devices:
                        print(f"ID: {idx:2} - {name}")

                    device_id_input = input("\nDevice ID (or 'c' to cancel): ").strip()
                    if device_id_input.lower() == "c":
                        continue

                    try:
                        device_id = int(device_id_input)
                    except ValueError:
                        device_id = -1

                    if device_id not in [d[0] for d in devices]:
                        print("[!] Invalid device ID.")
                        input("\nPress enter...")
                        continue

                    # Select mode.
                    mode = input(
                        "Select mode - [1] Live Process Instructions, [2] Record Only: "
                    ).strip()
                    if mode not in ["1", "2"]:
                        print("[!] Invalid mode selection.")
                        input("\nPress enter...")
                        continue

                    def on_instruction(instr):
                        token = parser.parse_single_instruction(instr)
                        if token is not None:
                            if isinstance(token, A_Note_Token) and token.octave == 0:
                                try:
                                    interpreter.move_left()
                                    print("⬅️  [A0 Played - Pointer Left]")
                                except IndexError:
                                    # If already at the leftmost position, do nothing.
                                    pass
                            elif isinstance(token, C_Note_Token) and token.octave == 8:
                                interpreter.move_right()
                                print("➡️  [C8 Played - Pointer Right]")
                            elif isinstance(token, B_Note_Token) and token.octave == 7:
                                interpreter.reset()
                                print("🔄 [B7 Played - Stacks Reset]")
                            else:
                                try:
                                    if mode == "1":
                                        interpreter.run_single_instruction(token)
                                except Exception as e:
                                    print(f"❌ [Runtime Error]: {e}")

                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    save_path = os.path.join(
                        USER_RECORDINGS_DIR,
                        f"live_{timestamp}{SYMPHONY_FILE_EXTENSION}",
                    )
                    os.makedirs(USER_RECORDINGS_DIR, exist_ok=True)

                    clear_screen()
                    print(f"🔴 RECORDING ON DEVICE {device_id}\n")
                    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                    if mode == "1":
                        print("- Play A0 (Lowest A) to move pointer left (Special).")
                        print("- Play C8 (Highest C) to move pointer right (Special).")
                        print("- Play B7 (Highest B) to reset all stacks (Special).")
                    print("- Press Ctrl + C to stop and save.")
                    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

                    interpreter.reset()
                    midi_manager.listen(
                        device_id=device_id,
                        on_instruction=on_instruction,
                        save_path=save_path,
                    )
                    input("\nPress enter to return to menu...")

                except Exception as e:
                    if not isinstance(e, (KeyboardInterrupt, EOFError)):
                        print(f"\n❌ MIDI Error: {e}")
                finally:
                    pygame.midi.quit()
                    pygame.midi.init()
                    interpreter.refresh_audio_player()

            # --- Option 6: Merge Logic ---
            elif choice == "6":
                merge_workflow(parser, merger, writer)

            # --- Option 7: Printing Config ---
            elif choice == "7":
                user_config = load_user_config()
                cfg = user_config.setdefault(
                    "interpreter_printing",
                    {"tokens": False, "instructions": False, "stacks": False},
                )

                while True:
                    clear_screen()
                    render_boxed_header("PRINTING CONFIGURATION")
                    print(f"[1] Tokens:        {'[ON]' if cfg['tokens'] else '[OFF]'}")
                    print(
                        f"[2] Instructions:  {'[ON]' if cfg['instructions'] else '[OFF]'}"
                    )
                    print(f"[3] Stack States:  {'[ON]' if cfg['stacks'] else '[OFF]'}")
                    print(f"[4] Enable All")
                    print(f"[5] Disable All")
                    print(f"[0] Save & Back")

                    opt = input("\nToggle Option: ").strip()

                    if opt == "1":
                        cfg["tokens"] = not cfg["tokens"]
                    elif opt == "2":
                        cfg["instructions"] = not cfg["instructions"]
                    elif opt == "3":
                        cfg["stacks"] = not cfg["stacks"]
                    elif opt == "4":
                        cfg.update(
                            {"tokens": True, "instructions": True, "stacks": True}
                        )
                    elif opt == "5":
                        cfg.update(
                            {"tokens": False, "instructions": False, "stacks": False}
                        )
                    elif opt == "0":
                        break
                    else:
                        continue

                    save_user_config(user_config)
                    interpreter.set_print_config(
                        Symphony_Interpreter_Print_Config(
                            tokens=cfg["tokens"],
                            instructions=cfg["instructions"],
                            stacks=cfg["stacks"],
                        )
                    )

            # --- Option 8: Debugging Tools ---
            elif choice == "8":
                clear_screen()
                render_boxed_header("DEBUGGING TOOLS")
                print("[1] 📝 Export Parser Token Log")

                dbg_choice = input("\nSelect option (or 'c' to cancel): ").strip()

                if dbg_choice == "1":
                    selected_file = list_files()

                    if selected_file:
                        try:
                            # Parse the file to get the matrix (score) and sections.
                            score, sections = parser.parse_file(selected_file)

                            # Generate unique filename.
                            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                            base_name = (
                                os.path.basename(selected_file)
                                .replace(SYMPHONY_FILE_EXTENSION, "")
                                .replace(SYMPHONY_FILE_EXTENSION_SHORT, "")
                            )
                            log_filename = f"log_{base_name}_{timestamp}.txt"
                            log_path = os.path.join(USER_LOGS_DIR, log_filename)

                            os.makedirs(USER_LOGS_DIR, exist_ok=True)

                            # Write tokens to file.
                            with open(log_path, "w", encoding="utf-8") as f:
                                f.write(f"[SYMPHONY PARSER DEBUG LOG]\n\n")
                                f.write(f"Source:    {selected_file}\n")
                                f.write(f"Generated: {datetime.now()}\n\n")

                                f.write("--- SCORE MATRIX (Main Performance) ---\n\n")
                                for i, row in enumerate(score):
                                    f.write(f"Line {i:05}: {row}\n")

                                f.write("\n--- SECTIONS (Named Logic Blocks) ---\n")
                                for section_name, tokens in sections.items():
                                    f.write(f'\nSection "{section_name}":\n')
                                    for i, row in enumerate(tokens):
                                        f.write(f"Line {i:05}: {row}\n")

                                f.write("\n--- FINAL SYMPHONY PROGRAM ---\n")
                                for row in score:
                                    line_syntax = "; ".join(
                                        token.to_symphony_syntax() for token in row
                                    )
                                    f.write(f"{line_syntax}\n")

                            print(f"\n✅ Debug log created successfully!")
                            print(f"📂 Location: {log_path}")
                        except Exception as e:
                            print(f"\n❌ Debugger Error: {e}")

                        input("\nPress enter to return...")

            # --- EXIT ---
            elif choice == "0":
                print("\nExiting Symphony. Goodbye! 👋")
                break

            else:
                print("[!] Invalid option.")
                input("\nPress enter...")

    except (KeyboardInterrupt, EOFError):
        print("\n\nExiting Symphony. Goodbye! 👋")
    finally:
        # Cleanup.
        interpreter.close_audio_player()
        pygame.midi.quit()
        sys.exit(0)


if __name__ == "__main__":
    main()
