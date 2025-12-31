from engine.parser import Symphony_Parser
from engine.stack import Symphony_Stack, Symphony_Stack_Print_Config


def main():
    parser = Symphony_Parser()
    score_matrix = parser.parse_file('samples/stardrew-valley.symphony')

    input()
    print("Parsed Score Matrix:")
    for row in score_matrix:
        print(row)
    input()

    stack = Symphony_Stack(
        Symphony_Stack_Print_Config(
            tokens=False,
            instructions=True,
            stack=False
        )
    )
    stack.run(score_matrix)


if __name__ == "__main__":
    main()
