import os

# Suppress the pygame support prompt for cleaner console output.
# (It wouldn't be shown anyway because of the clear_screen calls).
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "hide"

import sys
import json
from datetime import datetime
import pygame.midi
from engine.tokens import C_Note_Token
from engine.parser import Symphony_Parser
from engine.stack import Symphony_Stack, Symphony_Stack_Print_Config
from engine.midi import Symphony_Midi_Manager
from engine.writer import Symphony_Writer
from engine.merger import Symphony_Merger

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


def print_header():
    print("🎼 SYMPHONY ESOLANG ENGINE")
    print("Where code is a performance.\n")


def ensure_pygame_midi_initialized():
    """Ensures that pygame.midi is initialized."""
    if not pygame.midi.get_init():
        pygame.midi.init()


def load_user_config():
    """Loads or creates the user configuration file."""
    os.makedirs(os.path.dirname(USER_CONFIG_FILE), exist_ok=True)

    if not os.path.exists(USER_CONFIG_FILE):
        default_config = {
            "stack_printing": {
                "tokens": False,
                "instructions": False,
                "stack": False,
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
    directory_path, extension=".symphony", no_files_message="No files found."
):
    """
    Helper to list files in a directory and let the user pick one.
    Returns the full path of the selected file or None if canceled/empty.
    """
    if not os.path.exists(directory_path):
        os.makedirs(directory_path, exist_ok=True)

    files = [
        f for f in os.listdir(directory_path) if f.lower().endswith(extension.lower())
    ]

    if not files:
        print(f"\n[!] {no_files_message}")
        input("\nPress enter to go back...")
        return None

    clear_screen()
    print(f"AVAILABLE {extension.upper()} FILES:\n")

    for idx, f in enumerate(files):
        print(f"{idx + 1}. {f}")

    while True:
        selection = input(f"\nEnter the number (or 'c' to cancel): ").strip()

        if selection.lower() == "c":
            return None

        try:
            index = int(selection) - 1
            if 0 <= index < len(files):
                return os.path.join(directory_path, files[index])
            else:
                print(f"Error: Please choose a number between 1 and {len(files)}.")
        except ValueError:
            print("Invalid input. Please enter a valid number.")


def execute_symphony_file(
    parser: Symphony_Parser, stack: Symphony_Stack, file_path: str
):
    """Parses and runs a symphony file."""
    clear_screen()
    print(f"🎵 Loading score: {file_path}\n")
    try:
        score, sections = parser.parse_file(file_path)
    except FileNotFoundError:
        print(f"Parser Error: The file '{file_path}' was not found.")
        return
    except Exception as e:
        print(f"Parser Error: {e}")
        return

    stack.reset()

    # ! Remove later... Print final score and final sections.
    # print("Final Score:")
    # for row in score:
    #     print(" ".join(str(token) for token in row))
    # print("\nFinal Sections:")
    # for section_name, section_matrix in sections.items():
    #     print(f"Section: {section_name}")
    #     for row in section_matrix:
    #         print(" ".join(str(token) for token in row))
    #     print()
    # input("Press enter to start execution...")

    try:
        stack.run_score(score, sections)
    except Exception as e:
        print(f"Execution Error: {e}")


import os
from engine.merger import MergeMode  # Ensure this is imported

def merge_workflow(
    parser: Symphony_Parser, merger: Symphony_Merger, writer: Symphony_Writer
):
    """Handles the UI flow for merging two files with mode selection."""
    clear_screen()
    print("┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓")
    print("┃            MERGE LOGIC INTO MUSIC SCORE              ┃")
    print("┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n")
    print("Combine a musical performance with algorithmic instructions.\n")

    # 1. Select Music File.
    input("Step 1: Press Enter to select the MUSICAL base (the audio track)...")
    music_path = list_files(
        USER_SYMPHONY_DIR, ".symphony", "No files found in User Symphony Dir."
    )
    if not music_path:
        return

    # 2. Select Logic File.
    clear_screen()
    print(f"🎻 Musical Base: {os.path.basename(music_path)}\n")
    input("Step 2: Press Enter to select the LOGICAL code (the instructions)...")
    logic_path = list_files(
        USER_SYMPHONY_DIR, ".symphony", "No files found in User Symphony Dir."
    )
    if not logic_path:
        return

    # 3. Select Merge Mode.
    clear_screen()
    print(f"🎻 Musical Base: {os.path.basename(music_path)}")
    print(f"📜 Logical Code: {os.path.basename(logic_path)}\n")
    print("Step 3: Choose Merge Strategy")
    print("1. REPLACE MODE (Performance Alteration)")
    print("   The logic notes will REWRITE the velocity and duration of the")
    print("   original musical notes. ")
    print("   - PRO: It is realistic; the notes you hear are the ones executing code.")
    print("   - CON: The original musical feel is affected as parameters change.")
    print("\n2. APPEND MODE (Silent Instruction Illusion)")
    print("   The musical notes remain untouched. The logic is inserted as")
    print("   muted 'ghost' notes immediately following the audible ones.")
    print("   - PRO: The musical performance remains 100% authentic/original.")
    print("   - CON: It is an illusion; the audible notes aren't actually the ones")
    print("          triggering the instructions — the silent ones are.")

    choice = input("\nSelect mode (1 or 2): ").strip()
    selected_mode = MergeMode.APPEND_MUTED if choice == "2" else MergeMode.REPLACE

    # 4. Output Filename.
    clear_screen()
    print(f"🎻 Musical Base: {os.path.basename(music_path)}")
    print(f"📜 Logical Code: {os.path.basename(logic_path)}")
    print(f"⚙️  Strategy:     {'Append Muted' if choice == '2' else 'Replace'}\n")

    output_name = input("Enter a name for the new merged file: ").strip()
    if not output_name:
        output_name = "merged_output"
    if not output_name.endswith(".symphony"):
        output_name += ".symphony"

    output_path = os.path.join(USER_SYMPHONY_DIR, output_name)

    # 5. Perform Merge.
    try:
        print("\n[1/3] Parsing scores...")
        music_matrix, _ = parser.parse_file(music_path)
        logic_matrix, _ = parser.parse_file(logic_path)

        print("[2/3] Executing merge logic...")
        # Now passing the selected_mode to the merger.
        result_matrix = merger.merge(music_matrix, logic_matrix, mode=selected_mode)

        print("[3/3] Saving merged symphony...")
        writer.write_file(result_matrix, output_path)

        print("\n✅ Merge successful!")
        print(f"Saved to: {output_path}")
        input("\nPress Enter to return to menu...")
        
    except Exception as e:
        print(f"\n❌ [!] Merge Failed: {e}")
        input("\nPress Enter to return...")


def main():
    # --- Initialization ---
    ensure_pygame_midi_initialized()

    user_config = load_user_config()
    stack_config = user_config.get("stack_printing", {})

    parser = Symphony_Parser()
    stack = Symphony_Stack(
        Symphony_Stack_Print_Config(
            tokens=stack_config.get("tokens", False),
            instructions=stack_config.get("instructions", True),
            stack=stack_config.get("stack", False),
        )
    )
    midi_manager = Symphony_Midi_Manager()
    writer = Symphony_Writer()
    merger = Symphony_Merger()

    try:
        while True:
            clear_screen()
            print_header()

            print("1. Run your .symphony files")
            print("2. Run sample files (music / programs)")
            print("3. Run a recording")
            print("4. Convert MIDI to Symphony")
            print("5. Real-time MIDI input (live performance)")
            print("6. Merge logic into music")
            print("7. Configure stack printing")
            print("0. Exit")

            choice = input("\nSelect an option: ").strip()

            # --- Option 1: Run local user file ---
            if choice == "1":
                ensure_pygame_midi_initialized()

                selected_file = list_files(
                    USER_SYMPHONY_DIR,
                    ".symphony",
                    f"No .symphony files found. Please create your own in the '{USER_SYMPHONY_DIR}' folder.",
                )
                if selected_file:
                    execute_symphony_file(parser, stack, selected_file)
                    input("\nPress enter to return to menu...")

            # --- Option 2: Run samples ---
            elif choice == "2":
                ensure_pygame_midi_initialized()

                clear_screen()
                print("SAMPLE CATEGORIES:\n")
                print("1. Music Examples")
                print("2. Demo Examples")
                print("3. Program Examples")
                sub_choice = input("\nSelect category (or 'c' to cancel): ").strip()

                target_dir = None
                if sub_choice == "1":
                    target_dir = MUSIC_SAMPLES_DIR
                elif sub_choice == "2":
                    target_dir = DEMO_SAMPLES_DIR
                elif sub_choice == "3":
                    target_dir = PROGRAM_SAMPLES_DIR

                if target_dir:
                    selected_file = list_files(
                        target_dir,
                        ".symphony",
                        f"No samples found in the '{target_dir}' folder.",
                    )
                    if selected_file:
                        execute_symphony_file(parser, stack, selected_file)
                        input("\nPress enter to return to menu...")

            # --- Option 3: Run recording ---
            elif choice == "3":
                ensure_pygame_midi_initialized()

                selected_file = list_files(
                    USER_RECORDINGS_DIR,
                    ".symphony",
                    "No recordings found. Use Option 5 to create one!",
                )
                if selected_file:
                    execute_symphony_file(parser, stack, selected_file)
                    input("\nPress enter to return to menu...")

            # --- Option 4: MIDI to symphony ---
            elif choice == "4":
                ensure_pygame_midi_initialized()

                selected_midi = list_files(
                    USER_MIDI_INPUT_DIR,
                    ".mid",
                    f"No MIDI files found. Please add .mid files to the '{USER_MIDI_INPUT_DIR}' folder.",
                )

                if selected_midi:
                    output_name = input(
                        "Enter a name for the output .symphony file: "
                    ).strip()
                    if not output_name.endswith(".symphony"):
                        output_name += ".symphony"

                    output_path = os.path.join(USER_SYMPHONY_DIR, output_name)

                    try:
                        os.makedirs(USER_SYMPHONY_DIR, exist_ok=True)
                        midi_manager.convert_file(selected_midi, output_path)
                    except Exception as e:
                        print(f"[Error] Conversion failed: {e}")

                    input("\nPress enter to return to menu...")

            # --- Option 5: Real-time MIDI ---
            elif choice == "5":
                ensure_pygame_midi_initialized()

                try:
                    devices = midi_manager.list_midi_inputs()

                    if not devices:
                        print("\n[!] No MIDI input devices found.")
                        input("\nPress enter to return to menu...")
                        # The 'finally' block will run automatically here.
                        continue

                    clear_screen()
                    print("AVAILABLE DEVICES:\n")

                    for idx, name in devices:
                        print(f"ID: {idx} - {name}")

                    device_id_input = input(
                        "\nEnter the device ID (or 'c' to cancel): "
                    ).strip()
                    if device_id_input.lower() == "c":
                        # The 'finally' block will run automatically here.
                        continue

                    valid_ids = [d[0] for d in devices]
                    try:
                        device_id = int(device_id_input)
                    except ValueError:
                        device_id = None

                    if device_id not in valid_ids:
                        print("Invalid device ID.")
                        input("\nPress enter to return to menu...")
                        continue

                    def on_instruction(instr):
                        token = parser.parse_single_instruction(instr)
                        if token is not None:
                            # Special helper note: reset stack on high C (C8).
                            if isinstance(token, C_Note_Token) and token.octave == 8:
                                stack.reset()
                                print("\n[C8 Played - Stack Reset]\n")
                            else:
                                # Extra safe try-except to avoid breaking the listening loop.
                                # (Should not be needed normally, as the stack already handles errors).
                                try:
                                    stack.run_single_instruction(token)
                                except Exception as e:
                                    print(f"[Runtime Error]: {e}")

                    # Prepare paths.
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    save_filename = f"live_{timestamp}.symphony"
                    save_path = os.path.join(USER_RECORDINGS_DIR, save_filename)
                    os.makedirs(USER_RECORDINGS_DIR, exist_ok=True)

                    clear_screen()
                    print(f"🔴 Listening on device {device_id}...\n")
                    print(
                        "Play C8 to reset the stack if you mess up during the performance (it happens to all musicians!)."
                    )
                    print("Press Ctrl + C to stop.")

                    # Reset the stack before starting.
                    stack.reset()

                    # Start listening.
                    midi_manager.listen(
                        device_id=device_id,
                        on_instruction=on_instruction,
                        save_path=save_path,
                    )

                    input("\nPress enter to return to menu...")

                except Exception as e:
                    if isinstance(e, (KeyboardInterrupt, EOFError)):
                        print("\n[!] Stopped listening to MIDI input.")
                    else:
                        print(f"\nMIDI Error: {e}")

                finally:
                    # Always quit MIDI when leaving this block.
                    # This avoids "PortMidi: Invalid device ID" errors later.
                    pygame.midi.quit()

                    # Always refresh the stack's audio player after quitting MIDI.
                    # This avoids "PortMidi: Bad pointer" or "Invalid device ID" errors later.
                    pygame.midi.init()
                    stack.refresh_audio_player()

            # --- OPTION 6: MERGE LOGIC ---
            elif choice == "6":
                merge_workflow(parser, merger, writer)

            # --- OPTION 7: STACK PRINTING CONFIG ---
            elif choice == "7":
                user_config = load_user_config()
                cfg = user_config.setdefault(
                    "stack_printing",
                    {"tokens": False, "instructions": False, "stack": False},
                )

                while True:
                    clear_screen()
                    print("STACK PRINTING CONFIGURATION:\n")
                    print(f"1. Tokens:         {'ON' if cfg['tokens'] else 'OFF'}")
                    print(
                        f"2. Instructions:   {'ON' if cfg['instructions'] else 'OFF'}"
                    )
                    print(f"3. Stack State:    {'ON' if cfg['stack'] else 'OFF'}")
                    print("4. Enable all")
                    print("5. Disable all")
                    print("0. Back")

                    opt = input("\nSelect an option: ").strip()

                    if opt == "1":
                        cfg["tokens"] = not cfg["tokens"]
                    elif opt == "2":
                        cfg["instructions"] = not cfg["instructions"]
                    elif opt == "3":
                        cfg["stack"] = not cfg["stack"]
                    elif opt == "4":
                        cfg.update(
                            {"tokens": True, "instructions": True, "stack": True}
                        )
                    elif opt == "5":
                        cfg.update(
                            {"tokens": False, "instructions": False, "stack": False}
                        )
                    elif opt == "0":
                        break
                    else:
                        continue

                    save_user_config(user_config)
                    stack.set_print_config(
                        Symphony_Stack_Print_Config(
                            tokens=cfg["tokens"],
                            instructions=cfg["instructions"],
                            stack=cfg["stack"],
                        )
                    )

            # --- EXIT ---
            elif choice == "0":
                print("\nExiting Symphony. Goodbye!")
                break

            else:
                print("Invalid option. Please try again.")
                input("\nPress enter to continue...")
    except (KeyboardInterrupt, EOFError):
        print("\n\nExiting Symphony. Goodbye!")
    finally:
        # Cleanup.
        stack.close_audio_player()
        pygame.midi.quit()
        sys.exit(0)


if __name__ == "__main__":
    main()
