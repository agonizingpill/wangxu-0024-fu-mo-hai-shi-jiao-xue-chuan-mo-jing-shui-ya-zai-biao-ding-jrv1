CREATE TABLE trim_checks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    layout_id bigint NOT NULL REFERENCES ballast_layouts(id),
    witness_ref text NOT NULL UNIQUE,
    fore_mm numeric(6,2) NOT NULL CHECK (fore_mm > 0),
    aft_mm numeric(6,2) NOT NULL CHECK (aft_mm > 0),
    ripple_mm numeric(5,2) NOT NULL CHECK (ripple_mm >= 0),
    status text NOT NULL CHECK (status IN ('passed','redo')),
    checked_by text NOT NULL REFERENCES users(username)
);
CREATE TABLE pool_permits (
    trial text PRIMARY KEY REFERENCES basin_trials(code),
    trim_check_id bigint NOT NULL UNIQUE REFERENCES trim_checks(id),
    signed_by text NOT NULL REFERENCES users(username),
    signed_at timestamptz NOT NULL DEFAULT now()
);
