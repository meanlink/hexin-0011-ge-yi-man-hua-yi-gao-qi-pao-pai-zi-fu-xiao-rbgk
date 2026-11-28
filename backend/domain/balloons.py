"""Imposition positions and stable physical contours."""
from core.errors import DomainError

from domain.editions import draft, edition, legal_page, supersede_page


def add(conn, edition_id, fields):
    parent = draft(conn, edition_id)
    legal_page(parent, fields["page_no"])
    row = conn.execute(
        """
        INSERT INTO balloon_slots(edition_id, page_no, panel_no, slot_no,
            width_mm, height_mm, inset_mm, shape)
        VALUES (%(edition_id)s, %(page_no)s, %(panel_no)s, %(slot_no)s,
            %(width_mm)s, %(height_mm)s, %(inset_mm)s, %(shape)s)
        ON CONFLICT (edition_id, page_no, panel_no, slot_no) DO NOTHING RETURNING *
        """,
        {**fields, "edition_id": edition_id},
    ).fetchone()
    if row is None:
        raise DomainError(409, "this imposition slot is already indexed")
    supersede_page(conn, edition_id, fields["page_no"], "new balloon on page")
    return row


def find(conn, edition_id, balloon_id):
    row = conn.execute(
        "SELECT * FROM balloon_slots WHERE edition_id = %s AND id = %s",
        (edition_id, balloon_id),
    ).fetchone()
    if row is None:
        raise DomainError(404, "balloon does not belong to edition")
    return row


def page_with_copy(conn, edition_id, page_no):
    legal_page(edition(conn, edition_id), page_no)
    return conn.execute(
        """
        SELECT b.*, c.copy_no, c.phrase, c.point_size, c.line_height, c.authored_by
        FROM balloon_slots b
        LEFT JOIN LATERAL (
            SELECT copy_no, phrase, point_size, line_height, authored_by FROM balloon_copy
            WHERE balloon_id = b.id ORDER BY copy_no DESC LIMIT 1
        ) c ON true
        WHERE b.edition_id = %s AND b.page_no = %s
        ORDER BY b.panel_no, b.slot_no
        """,
        (edition_id, page_no),
    ).fetchall()
