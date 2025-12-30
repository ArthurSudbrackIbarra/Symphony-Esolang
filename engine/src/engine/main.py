from engine.parser import Symphony_Parser
from engine.stack import Symphony_Stack


def main():
    parser = Symphony_Parser()
    score_matrix = parser.parse_file('samples/do-re-mi.symphony')
    stack = Symphony_Stack()
    stack.run(score_matrix)


if __name__ == "__main__":
    main()
