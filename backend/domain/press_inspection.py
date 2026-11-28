"""Translate measured ink into an authoritative print-fit verdict."""
from core.errors import DomainError

from domain.editions import draft
from domain.proof_reads import proof, proof_items
from domain.typography import interior_mm
from domain.briefs import ProofState

MEASUREMENT_MARGIN_MM = 0.05


def verdict(item):
    if item["proof_scale"] is None:
        return {"outcome": "not_measured"}
    width, height = interior_mm(item)
    actual_width = item["ink_width_mm"] / item["proof_scale"]
    actual_height = item["ink_height_mm"] / item["proof_scale"]
    reasons = []
    if item["corner_spill"]:
        reasons.append("corner_spill")
    if actual_width > width + MEASUREMENT_MARGIN_MM:
        reasons.append("width_spill")
    if actual_height > height + MEASUREMENT_MARGIN_MM:
        reasons.append("height_spill")
    return {
        "outcome": "spill" if reasons else "fit",
        "reasons": reasons,
        "normalized_ink_mm": [round(actual_width, 3), round(actual_height, 3)],
        "print_interior_mm": [round(width, 3), round(height, 3)],
    }


def measure(conn, proof_id, balloon_id, request, username):
    initial = proof(conn, proof_id)
    draft(conn, initial["edition_id"])
    record = proof(conn, proof_id)
    if record["state"] != ProofState.SCORED:
        raise DomainError(409, "measurements require an active scored proof")
    items = {item["balloon_id"]: item for item in proof_items(conn, proof_id)}
    if balloon_id not in items:
        raise DomainError(404, "balloon is outside the proof snapshot")
    measurement = conn.execute(
        """
        INSERT INTO ink_measurements (proof_id, balloon_id, ink_width_mm, ink_height_mm,
            proof_scale, corner_spill, review_note, measured_by)
        VALUES (%(proof_id)s, %(balloon_id)s, %(ink_width_mm)s, %(ink_height_mm)s,
            %(proof_scale)s, %(corner_spill)s, %(review_note)s, %(username)s)
        ON CONFLICT (proof_id, balloon_id) DO NOTHING RETURNING *
        """,
        {**request, "proof_id": proof_id, "balloon_id": balloon_id, "username": username},
    ).fetchone()
    if measurement is None:
        raise DomainError(409, "measurement already recorded; return proof for a fresh print")
    return {**measurement, "verdict": verdict({**items[balloon_id], **measurement})}


def read_with_verdicts(conn, proof_id):
    record = proof(conn, proof_id)
    items = proof_items(conn, proof_id)
    return {
        **record,
        "items": [{**item, "verdict": verdict(item)} for item in items],
    }
