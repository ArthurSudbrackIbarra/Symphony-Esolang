import * as path from "path";
import * as fs from "fs";

// File extensions for Symphony files.
export const SYMPHONY_FILE_EXTENSION = ".symphony";
export const SYMPHONY_FILE_EXTENSION_SHORT = ".sypy";

// Resolves the absolute path of an import, trying extensions if needed.
export function resolveImportPath(
  currentFilePath: string,
  relativePath: string,
): string | null {
  const baseDir = path.dirname(currentFilePath);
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
