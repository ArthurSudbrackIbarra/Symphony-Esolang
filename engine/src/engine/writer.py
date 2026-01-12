from typing import List
from engine.tokens import Base_Token, Empty_Token


class Symphony_Writer:
    """Converts a matrix of tokens back into Symphony source code."""

    def write_file(self, matrix: List[List[Base_Token]], output_path: str):
        lines = []

        # Add header.
        lines.append("// Auto-generated Symphony file.")
        lines.append("")

        for row in matrix:
            line_parts = []
            for token in row:
                if isinstance(token, Empty_Token):
                    continue

                syntax = token.to_symphony_syntax()
                if syntax:
                    line_parts.append(syntax)

            # Join instructions with semicolons.
            if line_parts:
                lines.append("; ".join(line_parts))
            else:
                # Preserve timing for empty beats.
                lines.append("")

        with open(output_path, "w") as f:
            f.write("\n".join(lines))

        print(f"File saved successfully: {output_path}")
