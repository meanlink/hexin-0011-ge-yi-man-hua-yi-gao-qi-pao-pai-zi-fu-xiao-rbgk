CREATE TABLE press_editions (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code text NOT NULL UNIQUE,
    title text NOT NULL,
    locale text NOT NULL CHECK (locale IN ('zh-CN', 'en', 'ja', 'es')),
    page_count integer NOT NULL CHECK (page_count BETWEEN 1 AND 200),
    source_reference text NOT NULL,
    state text NOT NULL DEFAULT 'draft' CHECK (state IN ('draft', 'released')),
    created_by text NOT NULL,
    CHECK (length(title) BETWEEN 1 AND 160),
    CHECK (length(source_reference) BETWEEN 1 AND 140)
);
