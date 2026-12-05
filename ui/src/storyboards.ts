// SQLite persistence for storyboards and their variants using Bun's built-in bun:sqlite.
import { Database } from "bun:sqlite";
import { mkdirSync } from "node:fs";
import { dirname } from "node:path";
import type { DraftScript, FlowId, SpeechMode } from "./shared/schema";

export type SavedStoryboard = {
  id: string;
  name: string;
  flow: FlowId;
  /** null = never chosen; the studio falls back to the flow's default. */
  speechMode: SpeechMode | null;
  parentId: string | null;
  variantLabel: string;
  storyBrief: string;
  language: string;
  scriptEngine: string;
  scriptModel: string;
  script: DraftScript;
  createdAt: number;
  updatedAt: number;
};

type Row = {
  id: string;
  name: string;
  flow?: string;
  speech_mode?: string;
  flow_set?: number;
  parent_id: string | null;
  variant_label: string;
  story_brief: string;
  language: string;
  script_engine: string;
  script_model: string;
  script_json: string;
  created_at: number;
  updated_at: number;
};

export type CreateStoryboardInput = {
  name?: string;
  flow?: FlowId;
  speechMode?: SpeechMode;
  parentId?: string | null;
  variantLabel?: string;
  storyBrief?: string;
  language?: string;
  scriptEngine?: string;
  scriptModel?: string;
  script: DraftScript;
};

export type UpdateStoryboardInput = {
  name?: string;
  flow?: FlowId;
  speechMode?: SpeechMode;
  variantLabel?: string;
  storyBrief?: string;
  language?: string;
  scriptEngine?: string;
  scriptModel?: string;
  script?: DraftScript;
};

function normalizeFlow(raw: unknown): FlowId {
  return raw === "ai_video" || raw === "stickman" || raw === "faceless" ? raw : "faceless";
}

function toRecord(row: Row): SavedStoryboard {
  return {
    id: row.id,
    name: row.name,
    flow: normalizeFlow(row.flow),
    speechMode: row.speech_mode === "narrator" || row.speech_mode === "dialogue" ? row.speech_mode : null,
    parentId: row.parent_id,
    variantLabel: row.variant_label,
    storyBrief: row.story_brief,
    language: row.language,
    scriptEngine: row.script_engine,
    scriptModel: row.script_model,
    script: JSON.parse(row.script_json) as DraftScript,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

/** What a storyboard's saved files say about how it was made, newest evidence first. */
export type FlowSignals = {
  manifestEngines: string[]; // video_engine of each scene in the last render (visual_manifest.json)
  exportEngine: string | null; // videoEngine of the newest export of this storyboard
  sceneEngines: string[]; // per-scene video_engine overrides in the script
  hasClipsWithoutImages: boolean; // scene clips but no still images = clips came from a video engine
};

function flowOfEngine(engine: string): FlowId {
  if (engine === "none") return "faceless";
  if (engine === "stickman") return "stickman";
  return "ai_video";
}

function mostCommon(values: string[]): string | null {
  const counts = new Map<string, number>();
  for (const v of values) counts.set(v, (counts.get(v) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
}

/** Infers the flow a storyboard was made in from its creation parameters; faceless when nothing says otherwise. */
export function inferFlow(s: FlowSignals): FlowId {
  const engine = mostCommon(s.manifestEngines) ?? s.exportEngine ?? mostCommon(s.sceneEngines);
  if (engine) return flowOfEngine(engine);
  return s.hasClipsWithoutImages ? "ai_video" : "faceless";
}

export class StoryboardStore {
  private db: Database;

  constructor(dbPath: string) {
    if (dbPath !== ":memory:") mkdirSync(dirname(dbPath), { recursive: true });
    this.db = new Database(dbPath, { create: true });
    this.db.run("PRAGMA journal_mode = WAL;");
    this.db.run(`
      CREATE TABLE IF NOT EXISTS storyboards (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        flow TEXT NOT NULL DEFAULT 'faceless',
        speech_mode TEXT NOT NULL DEFAULT '',
        flow_set INTEGER NOT NULL DEFAULT 0,
        parent_id TEXT,
        variant_label TEXT NOT NULL DEFAULT '',
        story_brief TEXT NOT NULL DEFAULT '',
        language TEXT NOT NULL DEFAULT 'en',
        script_engine TEXT NOT NULL DEFAULT 'auto',
        script_model TEXT NOT NULL DEFAULT '',
        script_json TEXT NOT NULL,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL
      );
      CREATE INDEX IF NOT EXISTS idx_storyboards_updated ON storyboards(updated_at DESC);
      CREATE INDEX IF NOT EXISTS idx_storyboards_parent ON storyboards(parent_id);
    `);
    // Safe migration for existing SQLite databases created before `flow` tagging.
    try {
      this.db.run("ALTER TABLE storyboards ADD COLUMN flow TEXT NOT NULL DEFAULT 'faceless'");
    } catch {
      // Column already exists
    }
    // flow_set = 0: flow was never chosen (rows saved before flows were tracked) and is inferred on start.
    try {
      this.db.run("ALTER TABLE storyboards ADD COLUMN flow_set INTEGER NOT NULL DEFAULT 0");
    } catch {
      // Column already exists
    }
    try {
      this.db.run("ALTER TABLE storyboards ADD COLUMN speech_mode TEXT NOT NULL DEFAULT ''");
    } catch {
      // Column already exists
    }
  }

  list(): SavedStoryboard[] {
    const rows = this.db.query<Row, []>("SELECT * FROM storyboards ORDER BY updated_at DESC").all();
    return rows.map(toRecord);
  }

  get(id: string): SavedStoryboard | null {
    const row = this.db.query<Row, [string]>("SELECT * FROM storyboards WHERE id = ?").get(id);
    return row ? toRecord(row) : null;
  }

  create(input: CreateStoryboardInput): SavedStoryboard {
    const now = Math.floor(Date.now() / 1000);
    const id = crypto.randomUUID();
    const name = (input.name || input.script.title || "Untitled Storyboard").trim().slice(0, 160);
    const flow = normalizeFlow(input.flow);
    const variantLabel = (input.variantLabel || "").trim().slice(0, 60);
    this.db
      .query(
        `INSERT INTO storyboards
          (id, name, flow, flow_set, speech_mode, parent_id, variant_label, story_brief, language, script_engine, script_model, script_json, created_at, updated_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .run(
        id,
        name,
        flow,
        input.flow ? 1 : 0,
        input.speechMode ?? "",
        input.parentId ?? null,
        variantLabel,
        (input.storyBrief || "").trim().slice(0, 1500),
        input.language || "en",
        input.scriptEngine || "auto",
        (input.scriptModel || "").trim().slice(0, 120),
        JSON.stringify(input.script),
        now,
        now,
      );
    return this.get(id)!;
  }

  update(id: string, patch: UpdateStoryboardInput): SavedStoryboard | null {
    const existing = this.get(id);
    if (!existing) return null;
    const now = Math.floor(Date.now() / 1000);
    const nextScript = patch.script ?? existing.script;
    const nextName = (patch.name ?? existing.name ?? nextScript.title).trim().slice(0, 160);
    const nextFlow = patch.flow ? normalizeFlow(patch.flow) : existing.flow;
    const nextSpeech = patch.speechMode ?? existing.speechMode ?? "";
    const nextVariant = (patch.variantLabel ?? existing.variantLabel).trim().slice(0, 60);
    const nextBrief = (patch.storyBrief ?? existing.storyBrief).trim().slice(0, 1500);
    const nextLang = patch.language ?? existing.language;
    const nextEngine = patch.scriptEngine ?? existing.scriptEngine;
    const nextModel = (patch.scriptModel ?? existing.scriptModel).trim().slice(0, 120);
    this.db
      .query(
        `UPDATE storyboards
         SET name = ?, flow = ?, flow_set = flow_set | ?, speech_mode = ?, variant_label = ?, story_brief = ?, language = ?, script_engine = ?, script_model = ?, script_json = ?, updated_at = ?
         WHERE id = ?`,
      )
      .run(nextName, nextFlow, patch.flow ? 1 : 0, nextSpeech, nextVariant, nextBrief, nextLang, nextEngine, nextModel, JSON.stringify(nextScript), now, id);
    return this.get(id);
  }

  duplicate(id: string, variantLabel?: string): SavedStoryboard | null {
    const source = this.get(id);
    if (!source) return null;
    const rootId = source.parentId ?? source.id;
    const countRow = this.db
      .query<{ n: number }, [string, string]>("SELECT COUNT(*) AS n FROM storyboards WHERE id = ? OR parent_id = ?")
      .get(rootId, rootId);
    const label = (variantLabel || "").trim() || `Variant ${(countRow?.n ?? 1) + 1}`;
    return this.create({
      name: source.name,
      flow: source.flow,
      speechMode: source.speechMode ?? undefined,
      parentId: rootId,
      variantLabel: label,
      storyBrief: source.storyBrief,
      language: source.language,
      scriptEngine: source.scriptEngine,
      scriptModel: source.scriptModel,
      script: structuredClone(source.script),
    });
  }

  /** Storyboards whose flow was never chosen. */
  listUnsorted(): SavedStoryboard[] {
    return this.db.query<Row, []>("SELECT * FROM storyboards WHERE flow_set = 0").all().map(toRecord);
  }

  /** Records an inferred flow without bumping updated_at (the user did not edit the storyboard). */
  setFlow(id: string, flow: FlowId) {
    this.db.query("UPDATE storyboards SET flow = ?, flow_set = 1 WHERE id = ?").run(normalizeFlow(flow), id);
  }

  remove(id: string): boolean {
    const res = this.db.query("DELETE FROM storyboards WHERE id = ?").run(id);
    return res.changes > 0;
  }

  close() {
    this.db.close();
  }
}
