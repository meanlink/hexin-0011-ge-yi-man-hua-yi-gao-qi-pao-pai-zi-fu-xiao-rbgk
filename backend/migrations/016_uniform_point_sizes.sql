CREATE TABLE size_suggestions (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    edition_id integer NOT NULL REFERENCES press_editions(id),
    status text NOT NULL DEFAULT 'previewed'
        CHECK (status IN ('previewed', 'adopted', 'no_solution', 'superseded')),
    min_point_size real NOT NULL CHECK (min_point_size BETWEEN 6 AND 36),
    current_max_point_size real NOT NULL CHECK (current_max_point_size BETWEEN 6 AND 36),
    recommended_point_size real CHECK (recommended_point_size BETWEEN 6 AND 36),
    priority_at real NOT NULL CHECK (priority_at > 0 AND priority_at < 1),
    model_spec text NOT NULL,
    model_signature text NOT NULL CHECK (model_signature ~ '^[0-9a-f]{64}$'),
    digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
    attempts jsonb NOT NULL CHECK (jsonb_typeof(attempts) = 'array'),
    created_by text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    adopted_point_size real CHECK (adopted_point_size BETWEEN 6 AND 36),
    adopted_by text,
    adopted_at timestamptz,
    CHECK ((status = 'no_solution') = (recommended_point_size IS NULL)),
    CHECK (status <> 'adopted' OR (adopted_point_size IS NOT NULL AND adopted_by IS NOT NULL))
);

CREATE TABLE size_suggestion_items (
    suggestion_id integer NOT NULL REFERENCES size_suggestions(id),
    balloon_id integer NOT NULL REFERENCES balloon_slots(id),
    page_no integer NOT NULL CHECK (page_no > 0),
    copy_no integer NOT NULL CHECK (copy_no > 0),
    point_size real NOT NULL CHECK (point_size BETWEEN 6 AND 36),
    PRIMARY KEY (suggestion_id, balloon_id),
    FOREIGN KEY (balloon_id, copy_no) REFERENCES balloon_copy(balloon_id, copy_no)
);

CREATE TABLE size_adoption_receipts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    receipt_id text NOT NULL UNIQUE CHECK (receipt_id ~ '^[0-9a-f]{32}$'),
    suggestion_id integer NOT NULL UNIQUE REFERENCES size_suggestions(id),
    reference text NOT NULL CHECK (length(reference) BETWEEN 8 AND 80),
    digest text NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
    point_size real NOT NULL CHECK (point_size BETWEEN 6 AND 36),
    copy_revisions jsonb NOT NULL CHECK (jsonb_typeof(copy_revisions) = 'array'),
    expired_proof_ids jsonb NOT NULL CHECK (jsonb_typeof(expired_proof_ids) = 'array'),
    adopted_by text NOT NULL,
    adopted_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX size_suggestions_recent ON size_suggestions(edition_id, id DESC);
CREATE INDEX size_suggestions_open
    ON size_suggestions(edition_id) WHERE status = 'previewed';
