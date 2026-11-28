CREATE TABLE balloon_slots (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    edition_id integer NOT NULL REFERENCES press_editions(id),
    page_no integer NOT NULL CHECK (page_no > 0),
    panel_no integer NOT NULL CHECK (panel_no > 0),
    slot_no integer NOT NULL CHECK (slot_no > 0),
    width_mm double precision NOT NULL CHECK (width_mm BETWEEN 4 AND 220),
    height_mm double precision NOT NULL CHECK (height_mm BETWEEN 4 AND 220),
    inset_mm double precision NOT NULL CHECK (inset_mm >= 0 AND least(width_mm, height_mm) - 2 * inset_mm >= 1),
    shape text NOT NULL CHECK (shape IN ('ellipse', 'box', 'burst')),
    UNIQUE (edition_id, page_no, panel_no, slot_no)
);

CREATE TABLE balloon_copy (
    balloon_id integer NOT NULL REFERENCES balloon_slots(id),
    copy_no integer NOT NULL CHECK (copy_no > 0),
    phrase text NOT NULL CHECK (length(phrase) BETWEEN 1 AND 500),
    point_size real NOT NULL CHECK (point_size BETWEEN 6 AND 36),
    line_height real NOT NULL CHECK (line_height BETWEEN 1 AND 2),
    note text NOT NULL,
    authored_by text NOT NULL,
    PRIMARY KEY (balloon_id, copy_no)
);
