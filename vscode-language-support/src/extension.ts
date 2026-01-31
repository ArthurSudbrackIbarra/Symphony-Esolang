import * as vscode from "vscode";
import { join } from "path";
import { existsSync } from "fs";
import { exec } from "child_process";
import { SymphonyHoverProvider } from "./hoverProvider";
import { SymphonyDefinitionProvider } from "./definitionProvider";

// Keep a reference to the terminal so we can reuse it.
let symphonyTerminal: vscode.Terminal | undefined;

export function activate(context: vscode.ExtensionContext) {
  console.log("Symphony extension is now active!");

  // The Run Symphony File Command
  const runSymphonyDisposable = vscode.commands.registerCommand(
    "symphony-esolang.runSymphonyFile",
    async () => {
      // Get the Active Editor
      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        vscode.window.showErrorMessage("No active Symphony file detected.");
        return;
      }

      const document = editor.document;

      // Ensure we save the file before running.
      await document.save();

      const filePath = document.fileName;

      // Get Configuration.
      const config = vscode.workspace.getConfiguration("symphony");
      const symphonyRepoPath = config.get<string>("symphonyPath");

      // Validation: Is path configured?
      if (!symphonyRepoPath || symphonyRepoPath.trim() === "") {
        const selection = await vscode.window.showErrorMessage(
          "Symphony Directory Path is not configured.",
          "Open Settings",
        );
        if (selection === "Open Settings") {
          vscode.commands.executeCommand(
            "workbench.action.openSettings",
            "symphony.symphonyPath",
          );
        }
        return;
      }

      // Validation: Does directory exist?
      const enginePath = join(symphonyRepoPath, "engine");
      if (!existsSync(enginePath)) {
        vscode.window.showErrorMessage(
          `Could not find 'engine' folder at: ${enginePath}. Please check your path.`,
        );
        return;
      }

      // Check for Prerequisites (Python & UV).
      if (!(await checkPrerequisites())) {
        return;
      }

      // Create or Reuse Terminal.
      if (!symphonyTerminal || symphonyTerminal.exitStatus !== undefined) {
        symphonyTerminal = vscode.window.createTerminal("Symphony Run");
      }
      symphonyTerminal.show();

      // Send Commands.
      // We wrap path in quotes to handle spaces in folder names.
      const quotedEnginePath = `"${enginePath}"`;
      const quotedFilePath = `"${filePath}"`;

      // Navigate to engine folder.
      symphonyTerminal.sendText(`cd ${quotedEnginePath}`);

      // Run the UV command.
      symphonyTerminal.sendText(
        `uv run ./src/engine/main.py ${quotedFilePath}`,
      );
    },
  );

  // Register Hover Provider.
  const hoverProvider = vscode.languages.registerHoverProvider(
    "symphony",
    new SymphonyHoverProvider(),
  );

  // Register Definition Provider.
  const definitionProvider = vscode.languages.registerDefinitionProvider(
    "symphony",
    new SymphonyDefinitionProvider(),
  );

  context.subscriptions.push(
    hoverProvider,
    definitionProvider,
    runSymphonyDisposable,
  );
}

export function deactivate() {
  if (symphonyTerminal) {
    symphonyTerminal.dispose();
  }
}

/**
 * Checks if 'python' and 'uv' are available in the system path.
 */
async function checkPrerequisites(): Promise<boolean> {
  try {
    await execShell("python --version");
  } catch (e) {
    try {
      // Try python3 fallback.
      await execShell("python3 --version");
    } catch (e2) {
      vscode.window.showErrorMessage(
        "Python is not installed or not found in PATH.",
      );
      return false;
    }
  }

  try {
    await execShell("uv --version");
  } catch (e) {
    vscode.window.showErrorMessage(
      "The 'uv' package manager is not installed or not found in PATH.",
    );
    return false;
  }

  return true;
}

/**
 * Helper to execute shell commands as a promise.
 */
function execShell(cmd: string): Promise<string> {
  return new Promise((resolve, reject) => {
    exec(cmd, (err, out) => {
      if (err) {
        return reject(err);
      }
      return resolve(out);
    });
  });
}
