CREATE TABLE calibration_strips (
    code text PRIMARY KEY,
    width_mm double precision NOT NULL CHECK (width_mm BETWEEN 4 AND 220),
    height_mm double precision NOT NULL CHECK (height_mm BETWEEN 4 AND 220),
    inset_mm double precision NOT NULL CHECK (inset_mm >= 0 AND least(width_mm, height_mm) - 2 * inset_mm >= 1),
    shape text NOT NULL CHECK (shape IN ('ellipse', 'box', 'burst')),
    phrase text NOT NULL CHECK (length(phrase) BETWEEN 1 AND 500),
    point_size real NOT NULL CHECK (point_size BETWEEN 6 AND 36),
    line_height real NOT NULL CHECK (line_height BETWEEN 1 AND 2),
    observed_spill boolean NOT NULL,
    origin text NOT NULL
);
