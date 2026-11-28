"""Publish an ordered immutable manifest for the printer."""
import hashlib
import json

from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.editions import draft
from domain.page_index import checklist
from domain.proof_reads import proof_items


def manifest(conn, edition_id):
    row = conn.execute(
        "SELECT * FROM press_handoffs WHERE edition_id = %s", (edition_id,)
    ).fetchone()
    if row is None:
        raise DomainError(404, "this edition has no press handoff")
    return row


def publish(conn, edition_id, username):
    record = draft(conn, edition_id)
    readiness = checklist(conn, edition_id)
    if not readiness["ready_to_handoff"]:
        needs_proof = [str(page["page_no"]) for page in readiness["pages"] if page["proof_state"] != "sealed"]
        raise DomainError(409, f'fresh sealed proofs required for pages {", ".join(needs_proof)}')

    pages = [
        {
            "page_no": page["page_no"],
            "proof_id": page["proof_id"],
            "copy": [{
                field: item[field]
                for field in ("balloon_id", "panel_no", "slot_no", "copy_no", "phrase", "point_size", "line_height")
            } for item in proof_items(conn, page["proof_id"])],
        }
        for page in readiness["pages"]
    ]
    payload = {
        "edition_code": record["code"],
        "locale": record["locale"],
        "source_reference": record["source_reference"],
        "pages": pages,
    }
    signature = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    conn.execute("UPDATE press_editions SET state = 'released' WHERE id = %s", (edition_id,))
    return conn.execute(
        """
        INSERT INTO press_handoffs (edition_id, signature, manifest, released_by)
        VALUES (%s, %s, %s, %s) RETURNING *
        """,
        (edition_id, signature, Jsonb(payload), username),
    ).fetchone()
