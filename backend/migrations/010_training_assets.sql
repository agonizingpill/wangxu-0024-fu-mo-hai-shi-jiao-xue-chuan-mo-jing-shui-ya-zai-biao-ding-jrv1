CREATE TABLE model_hulls (
    code text PRIMARY KEY,
    model_name text NOT NULL,
    socket text NOT NULL CHECK (socket IN ('round','slot')),
    pocket_limit integer NOT NULL CHECK (pocket_limit BETWEEN 200 AND 3000),
    target_fore_mm numeric(6,2) NOT NULL CHECK (target_fore_mm > 0),
    target_aft_mm numeric(6,2) NOT NULL CHECK (target_aft_mm > 0)
);
CREATE TABLE basin_pools (
    code text PRIMARY KEY,
    room text NOT NULL
);
CREATE TABLE ballast_packs (
    code text PRIMARY KEY,
    socket text NOT NULL CHECK (socket IN ('round','slot')),
    mass_g integer NOT NULL CHECK (mass_g BETWEEN 50 AND 3000)
);
CREATE TABLE calibration_pairs (
    reference text PRIMARY KEY,
    hull text NOT NULL REFERENCES model_hulls(code),
    fore_g integer NOT NULL CHECK (fore_g BETWEEN 0 AND 3000),
    aft_g integer NOT NULL CHECK (aft_g BETWEEN 0 AND 3000),
    fore_gain_mm numeric(6,3) NOT NULL CHECK (fore_gain_mm >= 0),
    aft_gain_mm numeric(6,3) NOT NULL CHECK (aft_gain_mm >= 0),
    CHECK (fore_g > 0 OR aft_g > 0)
);
