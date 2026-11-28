"""Read frozen imposition records and their applied ink measurements."""
from core.errors import DomainError


def proof(conn, proof_id):
    record = conn.execute(
        "SELECT * FROM page_proofs WHERE id = %s", (proof_id,)
    ).fetchone()
    if record is None:
        raise DomainError(404, "page proof does not exist")
    return record


def proof_items(conn, proof_id):
    return conn.execute(
        """
        SELECT i.balloon_id, i.copy_no, b.panel_no, b.slot_no, b.shape,
            b.width_mm, b.height_mm, b.inset_mm, c.phrase, c.point_size, c.line_height,
            i.spill_probability, i.attention,
            m.ink_width_mm, m.ink_height_mm, m.proof_scale, m.corner_spill,
            m.measured_by, m.review_note
        FROM proof_items i
        JOIN balloon_slots b ON b.id = i.balloon_id
        JOIN balloon_copy c ON (c.balloon_id, c.copy_no) = (i.balloon_id, i.copy_no)
        LEFT JOIN ink_measurements m ON (m.proof_id, m.balloon_id) = (i.proof_id, i.balloon_id)
        WHERE i.proof_id = %s
        ORDER BY b.panel_no, b.slot_no
        """,
        (proof_id,),
    ).fetchall()


def page_proofs(conn, edition_id, page_no):
    return conn.execute(
        """
        SELECT * FROM page_proofs WHERE edition_id = %s AND page_no = %s ORDER BY proof_no DESC
        """,
        (edition_id, page_no),
    ).fetchall()
