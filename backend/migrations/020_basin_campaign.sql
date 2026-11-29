CREATE TABLE basin_trials (
    code text PRIMARY KEY,
    hull text NOT NULL REFERENCES model_hulls(code),
    pool text NOT NULL REFERENCES basin_pools(code),
    opens_at timestamptz NOT NULL,
    closes_at timestamptz NOT NULL CHECK (closes_at > opens_at)
);
CREATE INDEX trials_pool_time ON basin_trials(pool,opens_at);
CREATE TABLE dry_drafts (
    trial text PRIMARY KEY REFERENCES basin_trials(code),
    tide_ref text NOT NULL,
    fore_mm numeric(6,2) NOT NULL CHECK (fore_mm > 0),
    aft_mm numeric(6,2) NOT NULL CHECK (aft_mm > 0),
    ripple_mm numeric(5,2) NOT NULL CHECK (ripple_mm >= 0),
    signed_by text NOT NULL REFERENCES users(username)
);
CREATE TABLE ballast_layouts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trial text NOT NULL REFERENCES basin_trials(code),
    job_id bigint NOT NULL REFERENCES jobs(id),
    fore_pack text NOT NULL REFERENCES ballast_packs(code),
    aft_pack text NOT NULL REFERENCES ballast_packs(code),
    lock_ref text NOT NULL UNIQUE,
    installed_by text NOT NULL REFERENCES users(username),
    CHECK (fore_pack <> aft_pack)
);
CREATE INDEX latest_layouts ON ballast_layouts(trial,id DESC);
