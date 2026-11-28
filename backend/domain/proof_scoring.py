"""Worker inference writes ranking and provenance to frozen proof items."""
from domain.calibration import corpus
from domain.editions import edition
from domain.proof_reads import proof, proof_items
from domain.spill_model import score
from domain.briefs import ProofState


def grade(conn, proof_id):
    first_read = proof(conn, proof_id)
    edition(conn, first_read["edition_id"], lock=True)
    record = proof(conn, proof_id)
    if record["state"] != ProofState.QUEUED:
        return {"proof_id": proof_id, "state": record["state"], "scoring_performed": False}

    items = proof_items(conn, proof_id)
    samples = corpus(conn)
    signature, risks = score(samples, items)
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            UPDATE proof_items SET spill_probability = %s, attention = %s
            WHERE proof_id = %s AND balloon_id = %s
            """,
            [
                (probability, attention, proof_id, item["balloon_id"])
                for item, (probability, attention) in zip(items, risks, strict=True)
            ],
        )
    conn.execute(
        """
        UPDATE page_proofs SET state = 'scored', model_signature = %s, calibration_rows = %s
        WHERE id = %s
        """,
        (signature, len(samples), proof_id),
    )
    return {
        "proof_id": proof_id,
        "state": ProofState.SCORED,
        "scoring_performed": True,
        "model_signature": signature,
        "checks": len(risks),
        "priority_checks": sum(attention == "inspect_first" for _, attention in risks),
    }
