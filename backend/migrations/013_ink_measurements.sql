CREATE TABLE ink_measurements (
    proof_id integer NOT NULL,
    balloon_id integer NOT NULL,
    ink_width_mm real NOT NULL CHECK (ink_width_mm BETWEEN 0.1 AND 300),
    ink_height_mm real NOT NULL CHECK (ink_height_mm BETWEEN 0.1 AND 300),
    proof_scale real NOT NULL CHECK (proof_scale BETWEEN 0.5 AND 2),
    corner_spill boolean NOT NULL,
    review_note text NOT NULL,
    measured_by text NOT NULL,
    measured_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (proof_id, balloon_id),
    FOREIGN KEY (proof_id, balloon_id) REFERENCES proof_items(proof_id, balloon_id)
);
