CREATE TABLE press_handoffs (
    edition_id integer PRIMARY KEY REFERENCES press_editions(id),
    signature text NOT NULL UNIQUE,
    manifest jsonb NOT NULL,
    released_by text NOT NULL,
    released_at timestamptz NOT NULL DEFAULT now(),
    CHECK (length(signature) = 64 AND jsonb_typeof(manifest) = 'object')
);
