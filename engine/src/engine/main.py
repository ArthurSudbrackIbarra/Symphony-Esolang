from engine.parser import Symphony_Parser
from engine.stack import Symphony_Stack, Symphony_Stack_Print_Config
from engine.midi import Symphony_Midi_Converter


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
        midi_converter = Symphony_Midi_Converter(midi_path)
        midi_converter.convert(output_path)

    else:
        print("Invalid option. Please enter 1 or 2.")


if __name__ == "__main__":
    main()
