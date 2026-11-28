"""Insert baseline lettering controls and preserve studio edits on replay."""
from domain.calibration import insert
from domain.sample_library import BALLOONS, EDITION, controls


def seed(conn):
    for strip in controls():
        insert(conn, strip, duplicate_ok=True)
    conn.execute(
        """
        INSERT INTO press_editions(code, title, locale, page_count, source_reference, created_by)
        VALUES (%(code)s, %(title)s, %(locale)s, %(page_count)s, %(reference)s, 'demo-seed')
        ON CONFLICT (code) DO NOTHING
        """,
        EDITION,
    )
    selected = conn.execute(
        "SELECT id, state FROM press_editions WHERE code = %s FOR UPDATE", (EDITION["code"],)
    ).fetchone()
    if selected["state"] != "draft":
        return
    for page, panel, slot, width, height, inset, shape, phrase, size, lines in BALLOONS:
        position = (selected["id"], page, panel, slot)
        conn.execute(
            """
            INSERT INTO balloon_slots(edition_id, page_no, panel_no, slot_no,
                width_mm, height_mm, inset_mm, shape)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (edition_id, page_no, panel_no, slot_no) DO NOTHING
            """,
            (*position, width, height, inset, shape),
        )
        conn.execute(
            """
            INSERT INTO balloon_copy (balloon_id, copy_no, phrase, point_size, line_height, note, authored_by)
            SELECT id, 1, %s, %s, %s, 'first lettering draft', 'demo-seed'
            FROM balloon_slots WHERE (edition_id, page_no, panel_no, slot_no) = (%s, %s, %s, %s)
            ON CONFLICT (balloon_id, copy_no) DO NOTHING
            """,
            (phrase, size, lines, *position),
        )
