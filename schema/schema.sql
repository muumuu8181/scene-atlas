-- FANZA Real Video Prototype — SQLite Schema
-- T11 / T12 / T13 / T14 / T15

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ============================================================
-- Core entities
-- ============================================================

CREATE TABLE IF NOT EXISTS makers (
  id               TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  name             TEXT NOT NULL,
  slug             TEXT NOT NULL UNIQUE,
  status           TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
  capture_policy   TEXT NOT NULL DEFAULT 'unknown' CHECK (capture_policy IN ('unknown', 'allowed', 'disallowed')),
  note             TEXT,
  created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS series (
  id               TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  maker_id         TEXT REFERENCES makers(id),
  name             TEXT NOT NULL,
  slug             TEXT NOT NULL UNIQUE,
  status           TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
  created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS genres (
  id               TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  name             TEXT NOT NULL,
  slug             TEXT NOT NULL UNIQUE,
  status           TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden'))
);

CREATE TABLE IF NOT EXISTS performers (
  id               TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  name             TEXT NOT NULL,
  slug             TEXT NOT NULL UNIQUE,
  status           TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hidden')),
  note             TEXT,
  created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
  -- 顔写真列は持たない (runbook §4)
);

CREATE TABLE IF NOT EXISTS works (
  id                       TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  content_id               TEXT NOT NULL UNIQUE,
  product_id               TEXT NOT NULL UNIQUE,
  title                    TEXT NOT NULL,
  slug                     TEXT NOT NULL UNIQUE,
  floor                    TEXT NOT NULL DEFAULT 'videoa',
  service                  TEXT NOT NULL DEFAULT 'fanza_video',
  maker_id                 TEXT REFERENCES makers(id),
  series_id                TEXT REFERENCES series(id),
  release_date             TEXT,
  runtime_minutes          INTEGER,
  price_current            INTEGER,
  price_list               INTEGER,
  product_url              TEXT,
  affiliate_url            TEXT,
  main_image_url           TEXT,
  large_image_url          TEXT,
  sample_movie_embed_html  TEXT,
  sample_capture_allowed   INTEGER NOT NULL DEFAULT 0 CHECK (sample_capture_allowed IN (0, 1)),
  -- Status columns (T14)
  copy_status              TEXT NOT NULL DEFAULT 'draft'     CHECK (copy_status       IN ('draft', 'reviewed', 'approved')),
  affiliate_status         TEXT NOT NULL DEFAULT 'unknown'   CHECK (affiliate_status  IN ('unknown', 'confirmed', 'blocked')),
  media_status             TEXT NOT NULL DEFAULT 'image_only' CHECK (media_status     IN ('image_only', 'embed_ready', 'blocked')),
  publish_status           TEXT NOT NULL DEFAULT 'draft'     CHECK (publish_status    IN ('draft', 'review', 'published', 'blocked')),
  introduced_copy          TEXT,
  raw_source_updated_at    TEXT,
  imported_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  updated_at               TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_works_maker_release   ON works (maker_id, release_date DESC);
CREATE INDEX IF NOT EXISTS idx_works_publish_aff     ON works (publish_status, affiliate_status);
CREATE INDEX IF NOT EXISTS idx_works_slug            ON works (slug);

-- ============================================================
-- Junction tables (T12)
-- ============================================================

CREATE TABLE IF NOT EXISTS work_performers (
  work_id       TEXT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
  performer_id  TEXT NOT NULL REFERENCES performers(id),
  sort_order    INTEGER NOT NULL DEFAULT 0,
  created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  PRIMARY KEY (work_id, performer_id)
);

CREATE TABLE IF NOT EXISTS work_genres (
  work_id    TEXT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
  genre_id   TEXT NOT NULL REFERENCES genres(id),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  PRIMARY KEY (work_id, genre_id)
);

-- ============================================================
-- Affiliate check log (T20 / T21)
-- ============================================================

CREATE TABLE IF NOT EXISTS affiliate_checks (
  id           TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  work_id      TEXT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
  check_source TEXT NOT NULL CHECK (check_source IN ('official_tool', 'manual_note')),
  result       TEXT NOT NULL CHECK (result IN ('confirmed', 'blocked', 'unknown')),
  checked_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  checked_by   TEXT,
  memo         TEXT
);

-- ============================================================
-- Manual review queue (T14 / T17)
-- ============================================================

CREATE TABLE IF NOT EXISTS manual_review_queue (
  id           TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  work_id      TEXT NOT NULL REFERENCES works(id) ON DELETE CASCADE,
  review_type  TEXT NOT NULL CHECK (review_type IN ('sample_movie', 'affiliate', 'copy', 'publish_check')),
  status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'done', 'skipped')),
  priority     TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
  reason       TEXT NOT NULL,
  created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  resolved_at  TEXT
);

CREATE INDEX IF NOT EXISTS idx_review_queue_status ON manual_review_queue (status, priority DESC);

-- ============================================================
-- Import audit log (T15)
-- ============================================================

CREATE TABLE IF NOT EXISTS import_runs (
  id             TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
  source_type    TEXT NOT NULL CHECK (source_type IN ('new', 'ranking', 'performer', 'maker', 'series', 'genre', 'sale')),
  requested_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  finished_at    TEXT,
  status         TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'succeeded', 'failed')),
  fetched_count  INTEGER NOT NULL DEFAULT 0,
  upserted_count INTEGER NOT NULL DEFAULT 0,
  error_message  TEXT
);
