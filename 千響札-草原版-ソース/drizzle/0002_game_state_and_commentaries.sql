DROP TABLE entries;
--> statement-breakpoint
CREATE TABLE game_state (
  id INTEGER PRIMARY KEY,
  match_id TEXT NOT NULL,
  save_data_json TEXT NOT NULL,
  snapshot_json TEXT,
  current_json TEXT,
  interval_logs_json TEXT NOT NULL DEFAULT '[]',
  game_turn INTEGER NOT NULL DEFAULT 1,
  human_turn_no INTEGER NOT NULL DEFAULT 1,
  updated_at INTEGER NOT NULL
);
--> statement-breakpoint
CREATE TABLE commentaries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  match_id TEXT NOT NULL,
  human_turn_no INTEGER NOT NULL,
  game_turn INTEGER NOT NULL DEFAULT 0,
  text TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX commentaries_match_turn_idx ON commentaries (match_id, human_turn_no);
--> statement-breakpoint
CREATE TABLE commentary_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  match_id TEXT NOT NULL,
  human_turn_no INTEGER NOT NULL,
  requested_at INTEGER NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX commentary_requests_match_turn_idx ON commentary_requests (match_id, human_turn_no);
--> statement-breakpoint
CREATE TABLE commentary_spawn_guard (
  id INTEGER PRIMARY KEY NOT NULL,
  last_spawn_at INTEGER,
  active_match_id TEXT,
  active_human_turn_no INTEGER,
  active_spawned_at INTEGER
);
