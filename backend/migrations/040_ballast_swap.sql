CREATE TABLE ballast_swaps (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trial text NOT NULL REFERENCES basin_trials(code),
    base_trim_check_id bigint NOT NULL REFERENCES trim_checks(id),
    old_layout_id bigint NOT NULL REFERENCES ballast_layouts(id),
    new_layout_id bigint NOT NULL UNIQUE REFERENCES ballast_layouts(id),
    pocket text NOT NULL CHECK (pocket IN ('fore','aft')),
    returned_pack text NOT NULL REFERENCES ballast_packs(code),
    claimed_pack text NOT NULL REFERENCES ballast_packs(code),
    basis jsonb NOT NULL,
    decided_by text NOT NULL REFERENCES users(username),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (returned_pack <> claimed_pack)
);
CREATE INDEX swaps_trial ON ballast_swaps(trial,id DESC);
CREATE TABLE pack_movements (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trial text NOT NULL REFERENCES basin_trials(code),
    pack text NOT NULL REFERENCES ballast_packs(code),
    layout_id bigint NOT NULL REFERENCES ballast_layouts(id),
    direction text NOT NULL CHECK (direction IN ('claim','return')),
    happened_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (layout_id,pack,direction)
);
CREATE INDEX movements_trial ON pack_movements(trial,id);
