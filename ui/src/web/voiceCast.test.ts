import { expect, test } from "bun:test";
import type { Choice } from "./api";
import { autoCastVoices } from "./voiceCast";

const ENGLISH_VOICES: Choice[] = [
  { value: "christopher", label: "Christopher", gender: "male", age: "older", description: "male, older, Deep, mysterious, authoritative" },
  { value: "andrew", label: "Andrew", gender: "male", age: "adult", description: "male, adult, Warm, friendly, natural dad or host" },
  { value: "guy", label: "Guy", gender: "male", age: "young", description: "male, young, Energetic, engaging, conversational" },
  { value: "aria", label: "Aria", gender: "female", age: "adult", description: "female, adult, Clear, professional, articulate" },
  { value: "emma", label: "Emma", gender: "female", age: "adult", description: "female, adult, Warm, caring, expressive mother or narrator" },
  { value: "jenny", label: "Jenny", gender: "female", age: "young", description: "female, young, Natural, youthful, friendly" },
  { value: "ana", label: "Ana", gender: "female", age: "child", description: "female, child, Cute, curious, lively child voice" },
];

test("autoCastVoices matches gender, age, and role without duplicating voices", () => {
  const result = autoCastVoices(
    ["Mom", "Little Girl", "Grandpa", "Narrator"],
    {
      Mom: "warm adult female, caring mother",
      "Little Girl": "curious 6-year-old girl, playful child",
      Grandpa: "wise older man, deep storyteller",
      Narrator: "clear documentary narrator",
    },
    ENGLISH_VOICES,
    "christopher",
  );

  expect(result.Mom).toBe("emma");
  expect(result["Little Girl"]).toBe("ana");
  expect(result.Grandpa).toBe("christopher");
  expect(result.Narrator).toBe("aria");
  // All 4 characters receive distinct voices
  expect(new Set(Object.values(result)).size).toBe(4);
});

test("autoCastVoices avoids assigning child voice to adult narrator", () => {
  const result = autoCastVoices(["Narrator"], { Narrator: "neutral storyteller" }, ENGLISH_VOICES, "christopher");
  expect(result.Narrator).not.toBe("ana");
});
