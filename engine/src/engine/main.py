from engine.score import Symphony_Parser


def main():
    parser = Symphony_Parser()
    score_matrix = parser.parse_file('example.symphony')
    print(score_matrix)


if __name__ == "__main__":
    main()
