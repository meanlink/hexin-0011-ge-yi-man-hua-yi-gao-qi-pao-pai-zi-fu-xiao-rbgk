CREATE TABLE page_proofs (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    edition_id integer NOT NULL REFERENCES press_editions(id),
    page_no integer NOT NULL CHECK (page_no > 0),
    proof_no integer NOT NULL CHECK (proof_no > 0),
    state text NOT NULL DEFAULT 'queued'
        CHECK (state IN ('queued', 'scored', 'sealed', 'returned', 'superseded')),
    requested_by text NOT NULL,
    model_signature text,
    calibration_rows integer,
    closed_by text,
    close_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (edition_id, page_no, proof_no)
);

CREATE TABLE proof_items (
    proof_id integer NOT NULL REFERENCES page_proofs(id),
    balloon_id integer NOT NULL,
    copy_no integer NOT NULL,
    spill_probability real CHECK (spill_probability BETWEEN 0 AND 1),
    attention text CHECK (attention IN ('standard', 'inspect_first')),
    PRIMARY KEY (proof_id, balloon_id),
    FOREIGN KEY (balloon_id, copy_no) REFERENCES balloon_copy(balloon_id, copy_no)
);

CREATE INDEX page_proofs_active
    ON page_proofs(edition_id, page_no) WHERE state IN ('queued', 'scored', 'sealed');
