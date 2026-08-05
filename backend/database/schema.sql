-- GetProject SQLite Schema
-- Run automatically by DatabaseManager on first connection

-- ---------------------------------------------------------------------------
-- Deduplication table — tracks every business we have already processed
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS seen_businesses (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name_hash       TEXT NOT NULL,          -- SHA-256 of lower(name)+"|"+lower(city)
    business_name   TEXT NOT NULL,
    city            TEXT NOT NULL,
    country_code    TEXT NOT NULL DEFAULT '',
    first_seen_at   TEXT NOT NULL           -- ISO-8601 UTC timestamp
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_seen_businesses_hash
    ON seen_businesses (name_hash);

CREATE INDEX IF NOT EXISTS idx_seen_businesses_city
    ON seen_businesses (city);

-- ---------------------------------------------------------------------------
-- Main leads table — one row per exported lead
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS leads (
    -- Identity
    id                  TEXT PRIMARY KEY,   -- UUID string
    business_name       TEXT NOT NULL,
    country             TEXT NOT NULL DEFAULT '',
    country_code        TEXT NOT NULL DEFAULT '',
    city                TEXT NOT NULL DEFAULT '',
    category            TEXT NOT NULL DEFAULT '',

    -- Website presence
    website             TEXT,
    has_website         INTEGER NOT NULL DEFAULT 0,  -- 0/1 boolean

    -- Scores
    opportunity_score   REAL NOT NULL DEFAULT 0,
    performance_score   REAL,
    design_score        REAL,
    seo_score           REAL,
    accessibility_score REAL,
    best_practices_score REAL,

    -- Technical flags
    has_ssl             INTEGER NOT NULL DEFAULT 0,
    cms_detected        TEXT,
    tech_stack          TEXT,               -- JSON array as text
    main_issues         TEXT,               -- JSON array as text
    is_mobile_friendly  INTEGER,

    -- Web vitals
    page_load_seconds   REAL,
    fcp_seconds         REAL,
    lcp_seconds         REAL,
    cls_score           REAL,

    -- SEO / content flags
    meta_description_present INTEGER NOT NULL DEFAULT 0,
    h1_present               INTEGER NOT NULL DEFAULT 0,
    has_contact_page         INTEGER NOT NULL DEFAULT 0,
    has_about_page           INTEGER NOT NULL DEFAULT 0,

    -- Design audit
    design_issues       TEXT,               -- JSON array as text
    design_strengths    TEXT,               -- JSON array as text
    design_era          TEXT,

    -- Contact info
    owner_name          TEXT,
    owner_email         TEXT,
    email_confidence    REAL NOT NULL DEFAULT 0,
    email_source        TEXT,
    mx_valid            INTEGER NOT NULL DEFAULT 0,
    smtp_valid          INTEGER,

    -- Business details
    phone               TEXT,
    address             TEXT,
    latitude            REAL,
    longitude           REAL,
    osm_id              TEXT,

    -- AI output
    pitch_angle         TEXT,

    -- Run metadata
    run_id              TEXT NOT NULL,
    run_date            TEXT NOT NULL,      -- ISO-8601 UTC timestamp
    exported_at         TEXT                -- ISO-8601 UTC timestamp, set on CSV export
);

CREATE INDEX IF NOT EXISTS idx_leads_run_id
    ON leads (run_id);

CREATE INDEX IF NOT EXISTS idx_leads_opportunity_score
    ON leads (opportunity_score DESC);

CREATE INDEX IF NOT EXISTS idx_leads_country_code
    ON leads (country_code);

-- ---------------------------------------------------------------------------
-- Pipeline runs table — one row per pipeline execution
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL UNIQUE,   -- UUID string
    started_at      TEXT NOT NULL,          -- ISO-8601 UTC timestamp
    completed_at    TEXT,                   -- ISO-8601 UTC timestamp
    status          TEXT NOT NULL DEFAULT 'pending',  -- pending/running/completed/failed
    target_city     TEXT NOT NULL DEFAULT '',
    target_country  TEXT NOT NULL DEFAULT '',
    leads_found     INTEGER NOT NULL DEFAULT 0,
    leads_exported  INTEGER NOT NULL DEFAULT 0,
    error_message   TEXT
);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_status
    ON pipeline_runs (status);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_started_at
    ON pipeline_runs (started_at DESC);
