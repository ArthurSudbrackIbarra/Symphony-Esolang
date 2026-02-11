import * as vscode from "vscode";
import * as path from "path";
import * as fs from "fs";

// File extensions for Symphony files.
export const SYMPHONY_FILE_EXTENSION = ".symphony";
export const SYMPHONY_FILE_EXTENSION_SHORT = ".sypy";

// Reserved names for built-in Symphony libraries.
export const SYMPHONY_LIB_NAMES = ["math", "mutils", "strings"];

export function getSymphonyLibPath(libName: string): string {
  const config = vscode.workspace.getConfiguration("symphony");
  const symphonyRepoPath = config.get<string>("symphonyPath");
  if (!symphonyRepoPath || symphonyRepoPath.trim() === "") {
    throw new Error("Symphony path is not configured.");
  }
  const libPath = path.join(
    symphonyRepoPath,
    "engine",
    "src",
    "engine",
    "libs",
    `${libName}${SYMPHONY_FILE_EXTENSION}`,
  );
  if (!fs.existsSync(libPath)) {
    throw new Error(`Library file not found: ${libPath}`);
  }
  return libPath;
}

export function resolveImportPath(
  currentFilePath: string,
  relativePath: string,
): string | null {
  const baseDir = path.dirname(currentFilePath);

  // Check if the relative path is a reserved library name.
  if (SYMPHONY_LIB_NAMES.includes(relativePath)) {
    try {
      return getSymphonyLibPath(relativePath);
    } catch (err) {
      return null;
    }
  }

  const exactPath = path.join(baseDir, relativePath);

  // Only accept the exact path if it already has a Symphony extension.
  if (
    (exactPath.endsWith(SYMPHONY_FILE_EXTENSION) ||
      exactPath.endsWith(SYMPHONY_FILE_EXTENSION_SHORT)) &&
    fs.existsSync(exactPath) &&
    fs.statSync(exactPath).isFile()
  ) {
    return exactPath;
  }

  // Try appending '.symphony'.
  const longPath = exactPath + SYMPHONY_FILE_EXTENSION;
  if (fs.existsSync(longPath) && fs.statSync(longPath).isFile()) {
    return longPath;
  }

  // Try appending '.sypy'.
  const shortPath = exactPath + SYMPHONY_FILE_EXTENSION_SHORT;
  if (fs.existsSync(shortPath) && fs.statSync(shortPath).isFile()) {
    return shortPath;
  }

  return null;
}
