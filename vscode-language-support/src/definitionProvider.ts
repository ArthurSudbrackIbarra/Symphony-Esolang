import * as vscode from "vscode";
import { resolveImportPath } from "./shared";

export class SymphonyDefinitionProvider implements vscode.DefinitionProvider {
  public provideDefinition(
    document: vscode.TextDocument,
    position: vscode.Position,
    token: vscode.CancellationToken,
  ): vscode.ProviderResult<vscode.Definition> {
    const lineText = document.lineAt(position).text;

    // Only process if line is an import.
    if (!lineText.trim().startsWith("import")) {
      return null;
    }

    // Regex to extract the path string inside quotes.
    const pathRegex = /import\s+"([^"]+)"/;
    const match = pathRegex.exec(lineText);

    if (match) {
      const importPath = match[1];
      const startCol = lineText.indexOf(importPath);
      const endCol = startCol + importPath.length;

      // Ensure click is happening on the path string.
      if (position.character >= startCol && position.character <= endCol) {
        // Reuse the resolution logic (you can make it static or utility to share code).
        const resolvedPath = resolveImportPath(document.fileName, importPath);

        if (resolvedPath) {
          const targetUri = vscode.Uri.file(resolvedPath);
          // Return the location (File URI + Position 0,0).
          return new vscode.Location(targetUri, new vscode.Position(0, 0));
        }
      }
    }
    return null;
  }
}
