import { expect, test } from "bun:test";
import { nextUntitledName } from "./untitled";

test("nextUntitledName counts past the highest Untitled N", () => {
  expect(nextUntitledName([])).toBe("Untitled 1");
  expect(nextUntitledName(["Fox at dawn", "Untitled 1", "untitled 3", "Untitled 2x"])).toBe("Untitled 4");
});
