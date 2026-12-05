/** Next free "Untitled N" name, so each new project starts with its own name. */
export function nextUntitledName(names: string[]): string {
  let max = 0;
  for (const name of names) {
    const m = /^Untitled (\d+)$/i.exec(name.trim());
    if (m) max = Math.max(max, Number(m[1]));
  }
  return `Untitled ${max + 1}`;
}
