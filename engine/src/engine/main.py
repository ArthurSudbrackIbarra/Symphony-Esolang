import os
from engine.tokens import Wait_Beat_Token
from engine.parser import Symphony_Parser
from engine.stack import Symphony_Stack, Symphony_Stack_Print_Config
from engine.midi import Symphony_Midi_Manager


def main():
    option = input(
        "Choose an option:\n1. Parse and run a Symphony file\n2. Convert a MIDI file to Symphony format\nEnter 1 or 2: "
    ).strip()

    if option == "1":
        parser = Symphony_Parser()
        file_name = input(
            "Enter the Symphony file name (without extension): ").strip()
        file_path = f"samples/{file_name}.symphony"
        score_matrix = parser.parse_file(file_path)

        print("Parsed Score Matrix:")
        for row in score_matrix:
            print(row)
        print("")

        stack = Symphony_Stack(
            Symphony_Stack_Print_Config(
                tokens=False, instructions=False, stack=False)
        )

        stack.run(score_matrix)

    elif option == "2":
        midi_name = input(
            "Enter the MIDI file name (without extension): ").strip()
        version = input(
            "Enter the version: ").strip()
        midi_path = f"samples/midi/{midi_name}.mid"
        output_path = f"samples/{midi_name}-{version}.symphony"
        midi_manager = Symphony_Midi_Manager()
        midi_manager.convert_file(midi_path, output_path)

    elif option == "3":
        # Tests...
        parser = Symphony_Parser()

        tokens = parser.parse_line(
            "c4; _d5; e3 v20; !a8 d100; f#2 v10 d10; [force-velocity on 127]; cb5 d50 v60; db2 v80")
        for token in tokens:
            print(token)

        print("")
        token = parser.parse_single_instruction("[set-bpm 145]")
        print(token)

    elif option == "4":
        parser = Symphony_Parser()
        midi_manager = Symphony_Midi_Manager()

        # Matrix to hold rows of instructions.
        recording_matrix = [[]]

        print("\nRecording started... Press Ctrl + C to stop and save.")

        def on_instruction(instr):
            token = parser.parse_single_instruction(instr)

            # Add instruction to the current line.
            recording_matrix[-1].append(instr)

            if isinstance(token, Wait_Beat_Token):
                print(f"Beat recorded: {instr} (moving to next line)")
                recording_matrix.append([])
            else:
                print(f"Instruction recorded: {instr}")

        def save_recording():
            print("\n\nRecording stopped. Saving file...")

            os.makedirs("recordings", exist_ok=True)

            # Generate filename with timestamp to avoid overwriting.
            import datetime
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = f"recordings/session_{timestamp}.symphony"

            with open(file_path, "w") as f:
                f.write(f"// Recorded Live Session: {timestamp}\n[start]\n\n")

                for row in recording_matrix:
                    if row:
                        # Join multiple instructions on the same beat with a semicolon.
                        line_content = "; ".join(row)
                        f.write(line_content + "\n")

                f.write("\n[end]")

            print(f"Successfully saved to: {file_path}")

        # Start listening...
        # The manager handles the internal loop and triggers save_recording on Ctrl + C.
        midi_manager.listen(
            on_instruction=on_instruction,
            on_interrupt=save_recording
        )

    else:
        print("Invalid option. Please enter 1 or 2.")


if __name__ == "__main__":
    main()
