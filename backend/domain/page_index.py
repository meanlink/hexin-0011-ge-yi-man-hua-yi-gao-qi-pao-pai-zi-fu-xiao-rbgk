"""Edition readiness projection for the studio handoff checklist."""
from domain.editions import edition


def checklist(conn, edition_id):
    record = edition(conn, edition_id)
    pages = conn.execute(
        """
        SELECT expected.page_no,
            (SELECT count(*) FROM balloon_slots b
             WHERE b.edition_id = %s AND b.page_no = expected.page_no) AS balloon_count,
            proof.id AS proof_id, proof.state AS proof_state
        FROM generate_series(1, %s) AS expected(page_no)
        LEFT JOIN LATERAL (
            SELECT id, state FROM page_proofs
            WHERE edition_id = %s AND page_no = expected.page_no
            ORDER BY proof_no DESC LIMIT 1
        ) proof ON true
        ORDER BY expected.page_no
        """,
        (edition_id, record["page_count"], edition_id),
    ).fetchall()
    return {
        "edition": record,
        "ready_to_handoff": record["state"] == "draft" and
            all(page["proof_state"] == "sealed" for page in pages),
        "pages": pages,
    }
