"""Proof close-out separates returned prints from sealed handoff candidates."""
from core.errors import DomainError

from domain.editions import draft
from domain.press_inspection import read_with_verdicts
from domain.proof_reads import proof
from domain.briefs import ProofState


def _close(conn, proof_id, next_state, note, username):
    return conn.execute(
        """
        UPDATE page_proofs SET state = %s, close_note = %s, closed_by = %s
        WHERE id = %s RETURNING *
        """,
        (next_state, note, username, proof_id),
    ).fetchone()


def return_page(conn, proof_id, note, username):
    current = proof(conn, proof_id)
    draft(conn, current["edition_id"])
    if proof(conn, proof_id)["state"] not in {ProofState.QUEUED, ProofState.SCORED}:
        raise DomainError(409, "only an open proof can be returned")
    return _close(conn, proof_id, ProofState.RETURNED, note, username)


def seal_page(conn, proof_id, note, username):
    current = proof(conn, proof_id)
    draft(conn, current["edition_id"])
    reviewed = read_with_verdicts(conn, proof_id)
    if reviewed["state"] != ProofState.SCORED:
        raise DomainError(409, "seal requires the current scored page proof")
    rework = [f'{item["panel_no"]}.{item["slot_no"]}'
              for item in reviewed["items"] if item["verdict"]["outcome"] != "fit"]
    if rework:
        raise DomainError(409, f'physical proof still blocked at slots {", ".join(rework)}')
    return _close(conn, proof_id, ProofState.SEALED, note, username)
