"""Freeze a page of current translated settings into a numbered proof."""
from core.errors import DomainError
from core.jobs import enqueue

from domain.balloons import page_with_copy
from domain.calibration import overview
from domain.editions import draft, legal_page


def request_page(conn, edition_id, page_no, username):
    record = draft(conn, edition_id)
    legal_page(record, page_no)
    items = page_with_copy(conn, edition_id, page_no)
    if not items or any(item["copy_no"] is None for item in items):
        raise DomainError(409, "every imposition slot needs translated copy")
    previous = conn.execute(
        """
        SELECT proof_no, state FROM page_proofs WHERE edition_id = %s AND page_no = %s
        ORDER BY proof_no DESC LIMIT 1
        """,
        (edition_id, page_no),
    ).fetchone()
    if previous and previous["state"] in {"queued", "scored", "sealed"}:
        raise DomainError(409, "the current page already has an active proof")
    populations = overview(conn)
    spillage = sum(population["overflow_strips"] for population in populations)
    total = sum(population["strips"] for population in populations)
    if min(spillage, total - spillage) < 5:
        raise DomainError(409, "calibration requires five strips per measured outcome")
    proof = conn.execute(
        """
        INSERT INTO page_proofs (edition_id, page_no, proof_no, requested_by)
        VALUES (%s, %s, %s, %s) RETURNING *
        """,
        (edition_id, page_no, 1 + (previous["proof_no"] if previous else 0), username),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO proof_items (proof_id, balloon_id, copy_no) VALUES (%s, %s, %s)",
            [(proof["id"], item["id"], item["copy_no"]) for item in items],
        )
    job = enqueue(conn, "score_page_proof", {"proof_id": proof["id"]})
    return {"proof": proof, "job": job}
