import os
import sys
from datetime import datetime
import pygame.midi
from engine.tokens import Start_Token
from engine.parser import Symphony_Parser
from engine.stack import Symphony_Stack, Symphony_Stack_Print_Config
from engine.midi import Symphony_Midi_Manager

# --- Path constants ---
# Get the directory of this python file to anchor our relative paths.
script_dir = os.path.dirname(os.path.abspath(__file__))

# Get current working directory for user file resolution.
user_cwd = os.getcwd()

# Define standard directories.
MUSIC_SAMPLES_DIR = os.path.abspath(os.path.join(script_dir, "..", "..", "samples", "musics"))
PROGRAM_SAMPLES_DIR = os.path.abspath(os.path.join(script_dir, "..", "..", "samples", "programs"))

# dedicated user directories.
USER_MIDI_INPUT_DIR = os.path.abspath(os.path.join(script_dir, "..", "..", "user", "midi"))
USER_SYMPHONY_DIR = os.path.abspath(os.path.join(script_dir, "..", "..", "user", "symphony"))
USER_RECORDINGS_DIR = os.path.abspath(os.path.join(script_dir, "..", "..", "user", "recordings"))


def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')


def print_header():
    print("🎼 SYMPHONY ESOLANG ENGINE")
    print("Where Code is a Performance\n")


def list_files(directory_path, extension=".symphony", no_files_message="No files found."):
    """
    Helper to list files in a directory and let the user pick one.
    Returns the full path of the selected file or None if canceled/empty.
    """
    if not os.path.exists(directory_path):
        os.makedirs(directory_path, exist_ok=True)

    files = [f for f in os.listdir(directory_path) if f.endswith(extension)]

    if not files:
        print(f"\n[!] {no_files_message}")
        input("\nPress enter to go back...")
        return None

    print(f"\n--- Available {extension} Files ---")
    for idx, f in enumerate(files):
        print(f"{idx + 1}. {f}")

    while True:
        selection = input(
            f"\nEnter the number (or 'c' to cancel): ").strip()
        
        if selection == 'c':
            return None

        try:
            index = int(selection) - 1
            if 0 <= index < len(files):
                return os.path.join(directory_path, files[index])
            else:
                print(f"Error: Please choose a number between 1 and {len(files)}.")
        except ValueError:
            print("Invalid input. Please enter a valid number.")


def execute_symphony_file(parser: Symphony_Parser, stack: Symphony_Stack, file_path: str):
    """Parses and runs a symphony file."""
    try:
        print(f"\n🎵 Loading score: {file_path}\n")
        score_matrix = parser.parse_file(file_path)
        stack.reset()
        stack.run(score_matrix)
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' was not found.")
    except Exception as e:
        print(f"Error during execution: {e}")


def main():
    # --- Initialization ---
    pygame.midi.init()

    parser = Symphony_Parser()

    # Configure stack printing preferences.
    # [ADJUST THESE SETTINGS TO YOUR PREFERENCE]
    stack = Symphony_Stack(
        Symphony_Stack_Print_Config(
            tokens=False,       # Show individual tokens being processed.
            instructions=True,  # Show executed instructions (e.g., "PUSH 1.0").
            stack=False         # Show the stack state after every step.
        )
    )

    midi_manager = Symphony_Midi_Manager()

    try:
        while True:
            clear_screen()
            print_header()
            
            print("MAIN MENU:")
            print("1. Run your .symphony files")
            print("2. Run sample files (music / programs)")
            print("3. Run a recording")
            print("4. Convert MIDI to Symphony")
            print("5. Real-time MIDI input (live performance)")
            print("0. Exit")

            choice = input("\nSelect an option: ").strip()

            # --- Option 1: Run local user file ---
            if choice == "1":
                selected_file = list_files(
                    USER_SYMPHONY_DIR, 
                    ".symphony", 
                    f"No .symphony files found. Please create your own in the '{USER_SYMPHONY_DIR}' folder."
                )
                if selected_file:
                    execute_symphony_file(parser, stack, selected_file)
                    input("\nPress Enter to continue...")

            # --- Option 2: Run samples ---
            elif choice == "2":
                print("\n--- Sample Categories ---")
                print("1. Music Examples")
                print("2. Program Examples")
                sub_choice = input("\nSelect category (or 'c' to cancel): ").strip()

                target_dir = None
                if sub_choice == "1":
                    target_dir = MUSIC_SAMPLES_DIR
                elif sub_choice == "2":
                    target_dir = PROGRAM_SAMPLES_DIR
                
                if target_dir:
                    selected_file = list_files(target_dir, ".symphony", f"No samples found in the '{target_dir}' folder.")
                    if selected_file:
                        execute_symphony_file(parser, stack, selected_file)
                        input("\nPress Enter to continue...")

            # --- Option 3: Run recording ---
            elif choice == "3":
                selected_file = list_files(
                    USER_RECORDINGS_DIR, 
                    ".symphony", 
                    "No recordings found. Use Option 5 to create one!"
                )
                if selected_file:
                    execute_symphony_file(parser, stack, selected_file)
                    input("\nPress Enter to continue...")

            # --- Option 4: MIDI to symphony ---
            elif choice == "4":
                selected_midi = list_files(
                    USER_MIDI_INPUT_DIR, 
                    ".mid", 
                    f"No MIDI files found. Please add .mid files to the '{USER_MIDI_INPUT_DIR}' folder."
                )
                
                if selected_midi:
                    output_name = input("\nEnter a name for the output .symphony file: ").strip()
                    if not output_name.endswith(".symphony"):
                        output_name += ".symphony"
                    
                    output_path = os.path.join(USER_SYMPHONY_DIR, output_name)
                    
                    try:
                        os.makedirs(USER_SYMPHONY_DIR, exist_ok=True)
                        midi_manager.convert_file(selected_midi, output_path)
                        print(f"\n[Success] Converted to: {output_path}")
                    except Exception as e:
                        print(f"\n[Error] Conversion failed: {e}")
                    
                    input("\nPress Enter to continue...")

            # --- Option 5: Real-time MIDI ---
            elif choice == "5":
                devices = midi_manager.list_midi_inputs()

                if not devices:
                    print("\n[!] No MIDI input devices found.")
                    input("\nPress Enter to return...")
                    continue

                print("\n--- Available Devices: ---")
                for idx, name in devices:
                    print(f"{idx}: {name}")

                try:
                    device_id_input = input("\nEnter Device ID (or 'c' to cancel): ").strip()
                    if device_id_input == 'c':
                        continue
                    device_id = int(device_id_input)
                    if device_id <= 0 or device_id > len(devices):
                        raise ValueError
                except ValueError:
                    print("Invalid ID.")
                    input("\nPress Enter to return...")
                    continue

                def on_instruction(instr):
                    token = parser.parse_single_instruction(instr)
                    if token is not None:
                        try:
                            # Always add a Start_Token before the instruction token.
                            # This sets the entry point for the stack.
                            stack.run([[Start_Token()], [token]])
                        except Exception as e:
                            print(f"[Runtime Error]: {e}")

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                save_filename = f"live_{timestamp}.symphony"
                save_path = os.path.join(USER_RECORDINGS_DIR, save_filename)

                os.makedirs(USER_RECORDINGS_DIR, exist_ok=True)

                print(f"\n🔴 Listening on device {device_id}...")
                print("Press Ctrl + C to stop and save.\n")

                # Reset stack before starting.
                stack.reset()

                try:
                    midi_manager.listen(
                        device_id=device_id,
                        on_instruction=on_instruction,
                        save_path=save_path,
                    )
                except KeyboardInterrupt:
                    print(f"\nPerformance stopped. Saved as {save_filename}")

                input("\nPress Enter to return...")

            # --- Exit ---
            elif choice == "0":
                print("\nExiting Symphony. Goodbye!")
                break

            else:
                print("Invalid option. Please try again.")
                input("\nPress Enter to continue...")

    except KeyboardInterrupt:
        print("\n\nSymphony Engine terminated by user. Goodbye!")
        
    finally:
        # Cleanup.
        stack.close_audio()
        pygame.midi.quit()

        sys.exit(0)


if __name__ == "__main__":
    main()
