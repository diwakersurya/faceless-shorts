import type { Choice } from "./api";

type Gender = "male" | "female" | null;
type Age = "child" | "young" | "adult" | "older" | null;

const FEMALE_RE =
  /\b(female|woman|lady|girl|mom|mother|mama|mum|daughter|sister|wife|queen|princess|grandma|grandmother|nana|aunt|auntie|she|her|actress|heroine|witch|goddess|mrs|ms|miss)\b/i;
const MALE_RE =
  /\b(male|man|guy|boy|dad|father|papa|son|brother|husband|king|prince|grandpa|grandfather|uncle|he|him|his|actor|hero|sir|mr|gentleman)\b/i;

const CHILD_RE = /\b(child|kid|toddler|little|tiny|baby|boy|girl|schoolboy|schoolgirl|elementary|[3-9]-year-old|1[0-2]-year-old)\b/i;
const YOUNG_RE = /\b(young|youth|youthful|teen|teenager|student|college|lively|playful|energetic|upbeat|bright|1[3-9]-year-old|2[0-4]-year-old)\b/i;
const OLDER_RE = /\b(old|older|elder|elderly|senior|grandpa|grandma|grandfather|grandmother|sage|ancient|wise|veteran|mentor|professor|mature|gravelly|deep)\b/i;

const ROLE_VIBE_KEYWORDS: { pattern: RegExp; matches: RegExp }[] = [
  { pattern: /\b(narrator|documentary|storyteller|host|explainer)\b/i, matches: /authoritative|informative|storytelling|clear|articulate|narrator|cinematic/i },
  { pattern: /\b(villain|dark|scary|horror|mysterious|intense|boss|stern|strict)\b/i, matches: /deep|mysterious|gravelly|firm|authoritative|intense/i },
  { pattern: /\b(warm|caring|kind|gentle|soft|loving|mom|mother|dad|father|wholesome)\b/i, matches: /warm|caring|gentle|soft|friendly|smooth|natural/i },
  { pattern: /\b(energetic|excited|funny|comic|comedy|hyper|enthusiastic|playful)\b/i, matches: /energetic|upbeat|excitable|lively|bright|punchy/i },
  { pattern: /\b(confident|direct|coach|leader|business|boss)\b/i, matches: /confident|direct|firm|punchy|forward/i },
  { pattern: /\b(british|sophisticated|royal|queen|king|refined|scholar)\b/i, matches: /british|sophisticated|refined|mature|knowledgeable/i },
  { pattern: /\b(calm|peaceful|zen|monk|meditat|soothing)\b/i, matches: /calm|smooth|even|gentle|soft|easy-going/i },
];

function inferTraits(speaker: string, description: string): { gender: Gender; age: Age; text: string } {
  const text = `${speaker} ${description}`.trim();
  let gender: Gender = null;
  if (FEMALE_RE.test(text) && !MALE_RE.test(text)) gender = "female";
  else if (MALE_RE.test(text) && !FEMALE_RE.test(text)) gender = "male";
  else if (FEMALE_RE.test(speaker)) gender = "female";
  else if (MALE_RE.test(speaker)) gender = "male";

  let age: Age = null;
  if (CHILD_RE.test(text)) age = "child";
  else if (OLDER_RE.test(text)) age = "older";
  else if (YOUNG_RE.test(text)) age = "young";
  else if (/\b(adult|mom|mother|dad|father|teacher|doctor|boss|detective|narrator)\b/i.test(text)) age = "adult";

  return { gender, age, text };
}

function voiceGender(v: Choice): Gender {
  if (v.gender === "male" || v.gender === "female") return v.gender;
  const d = (v.description ?? "").toLowerCase();
  if (/\bfemale\b/.test(d)) return "female";
  if (/\bmale\b/.test(d)) return "male";
  return null;
}

function voiceAge(v: Choice): Age {
  if (v.age === "child" || v.age === "young" || v.age === "adult" || v.age === "older") return v.age;
  const d = (v.description ?? "").toLowerCase();
  if (/\bchild\b/.test(d)) return "child";
  if (/\byoung|youthful\b/.test(d)) return "young";
  if (/\bolder|mature|gravelly\b/.test(d)) return "older";
  return "adult";
}

function scoreVoice(voice: Choice, traits: { gender: Gender; age: Age; text: string }, used: Set<string>): number {
  let score = 0;
  const vg = voiceGender(voice);
  const va = voiceAge(voice);
  const desc = `${voice.label} ${voice.description ?? ""}`;

  // Gender match is the strongest signal
  if (traits.gender && vg) {
    score += traits.gender === vg ? 14 : -10;
  }

  // Age match
  if (traits.age && va) {
    if (traits.age === va) {
      score += traits.age === "child" ? 14 : 9;
    } else if (traits.age === "child" && va === "young") {
      score += 5;
    } else if (traits.age === "young" && va === "adult") {
      score += 2;
    } else if (traits.age === "older" && va === "adult") {
      score += 2;
    } else if (traits.age === "child" && va === "older") {
      score -= 8;
    } else if (traits.age === "older" && va === "child") {
      score -= 10;
    }
  } else if (va === "child" && traits.age !== "child") {
    // Don't accidentally assign a child voice to an adult narrator
    score -= 8;
  }

  // Role & vibe match
  for (const rule of ROLE_VIBE_KEYWORDS) {
    if (rule.pattern.test(traits.text) && rule.matches.test(desc)) {
      score += 4;
    }
  }

  // Prefer distinct voices for distinct characters in the same reel
  if (used.has(voice.value)) {
    score -= 7;
  }

  return score;
}

/**
 * Automatically picks the best-matching voice for each character based on
 * gender, age, and role/tone clues from the speaker name and cast description.
 */
export function autoCastVoices(
  speakers: string[],
  cast: Record<string, string> | undefined,
  availableVoices: Choice[],
  fallbackVoice: string,
  preserve?: Record<string, string>,
): Record<string, string> {
  if (!availableVoices.length) {
    return Object.fromEntries(speakers.map((sp) => [sp, fallbackVoice]));
  }
  const map: Record<string, string> = {};
  const used = new Set<string>();

  for (const sp of speakers) {
    const kept = preserve?.[sp];
    if (kept && availableVoices.some((v) => v.value === kept)) {
      map[sp] = kept;
      used.add(kept);
      continue;
    }
    const desc = cast?.[sp] ?? "";
    const traits = inferTraits(sp, desc);
    let best = availableVoices[0]!;
    let bestScore = -Infinity;
    for (const v of availableVoices) {
      const sc = scoreVoice(v, traits, used);
      if (sc > bestScore) {
        bestScore = sc;
        best = v;
      }
    }
    map[sp] = best.value;
    used.add(best.value);
  }
  return map;
}
