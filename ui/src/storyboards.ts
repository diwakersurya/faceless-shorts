// SQLite persistence for storyboards and their variants using Bun's built-in bun:sqlite.
import { Database } from "bun:sqlite";
import { mkdirSync } from "node:fs";
import { dirname } from "node:path";
import type { DraftScript } from "./shared/schema";

export type SavedStoryboard = {
  id: string;
  name: string;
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
  variantLabel?: string;
  storyBrief?: string;
  language?: string;
  scriptEngine?: string;
  scriptModel?: string;
  script?: DraftScript;
};

function toRecord(row: Row): SavedStoryboard {
  return {
    id: row.id,
    name: row.name,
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
    const variantLabel = (input.variantLabel || "").trim().slice(0, 60);
    this.db
      .query(
        `INSERT INTO storyboards
          (id, name, parent_id, variant_label, story_brief, language, script_engine, script_model, script_json, created_at, updated_at)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      )
      .run(
        id,
        name,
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
    const nextVariant = (patch.variantLabel ?? existing.variantLabel).trim().slice(0, 60);
    const nextBrief = (patch.storyBrief ?? existing.storyBrief).trim().slice(0, 1500);
    const nextLang = patch.language ?? existing.language;
    const nextEngine = patch.scriptEngine ?? existing.scriptEngine;
    const nextModel = (patch.scriptModel ?? existing.scriptModel).trim().slice(0, 120);
    this.db
      .query(
        `UPDATE storyboards
         SET name = ?, variant_label = ?, story_brief = ?, language = ?, script_engine = ?, script_model = ?, script_json = ?, updated_at = ?
         WHERE id = ?`,
      )
      .run(nextName, nextVariant, nextBrief, nextLang, nextEngine, nextModel, JSON.stringify(nextScript), now, id);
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
      parentId: rootId,
      variantLabel: label,
      storyBrief: source.storyBrief,
      language: source.language,
      scriptEngine: source.scriptEngine,
      scriptModel: source.scriptModel,
      script: structuredClone(source.script),
    });
  }

  remove(id: string): boolean {
    const res = this.db.query("DELETE FROM storyboards WHERE id = ?").run(id);
    return res.changes > 0;
  }

  close() {
    this.db.close();
  }
}
