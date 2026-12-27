// Where the browser scripts write. Results go to print-files/work, which git ignores. Set TWIST_WORK to use another folder.
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = fileURLToPath(new URL("..", import.meta.url)).replace(/\/$/, "");
const WORK = process.env.TWIST_WORK || join(ROOT, "..", "print-files", "work");

export function work(folder) {
  const path = join(WORK, folder);
  mkdirSync(path, { recursive: true });
  return path;
}
