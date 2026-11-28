"""Uniform point-size suggestions for a hand-picked group of balloons.

A letterer circles balloons that carry the same speaking role across pages and
supplies a readable lower bound.  The service re-scores the group's frozen copy
with the spill model, starting at the group's current largest point size and
stepping down half a point at a time, and recommends the largest step at which
*every* balloon stays below the priority-inspection line.  Copy text and line
spacing never change; only the point size is tried.  If nothing down to the
lower bound passes, the run reports a no-solution result instead.

The preview is optimistic: it records the copy revision (``copy_no``) each
balloon was read at.  If any editor amends any one of those copies before the
suggestion is adopted, the whole suggestion is void.

Adoption rewrites the whole group in one transaction (one new copy revision per
balloon whose size actually changes).  Every affected page proof is superseded
in the same transaction, but each proof item already pins the copy revision it
was printed from, so the superseded proofs keep the point size of their day.
Adoption is keyed by a client ``reference``; replaying it after a lost receipt
returns the stored receipt and writes no further copy revisions.
"""
import hashlib
import json
import math
from uuid import uuid4

from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.calibration import corpus
from domain.editions import draft, supersede_page
from domain.spill_model import ATTENTION_THRESHOLD, MODEL_SPEC, fit, predict

COPIED_FIELDS = ("width_mm", "height_mm", "inset_mm", "shape", "phrase", "line_height")
ATTEMPT_EPSILON = 1e-9


def _group_rows(conn, edition_id, balloon_ids):
    rows = conn.execute(
        """
        SELECT b.id, b.page_no, b.panel_no, b.slot_no, b.shape,
            b.width_mm, b.height_mm, b.inset_mm,
            c.copy_no, c.phrase, c.point_size, c.line_height
        FROM balloon_slots b
        LEFT JOIN LATERAL (
            SELECT copy_no, phrase, point_size, line_height FROM balloon_copy
            WHERE balloon_id = b.id ORDER BY copy_no DESC LIMIT 1
        ) c ON true
        WHERE b.edition_id = %s AND b.id = ANY(%s)
        ORDER BY b.page_no, b.panel_no, b.slot_no
        """,
        (edition_id, list(balloon_ids)),
    ).fetchall()
    found = {row["id"] for row in rows}
    missing = [balloon_id for balloon_id in balloon_ids if balloon_id not in found]
    if missing:
        raise DomainError(404, f'balloons not in this edition: {", ".join(map(str, missing))}')
    if any(row["copy_no"] is None for row in rows):
        raise DomainError(409, "every balloon in the group needs translated copy")
    return rows


def _candidates(ceiling, floor):
    """Half-point steps from ``ceiling`` down to ``floor`` (inclusive)."""
    steps = []
    size = round(ceiling, 2)
    while size >= floor - ATTEMPT_EPSILON:
        steps.append(size)
        size = round(size - 0.5, 2)
    return steps


def _payload(row, point_size):
    return {**{field: row[field] for field in COPIED_FIELDS}, "point_size": point_size}


def _attempt(pipeline, rows, point_size):
    risks = predict(pipeline, [_payload(row, point_size) for row in rows])
    flagged = [row["id"] for row, (_, attention) in zip(rows, risks, strict=True)
               if attention == "inspect_first"]
    return {
        "point_size": point_size,
        "all_below": not flagged,
        "flagged_balloon_ids": flagged,
        "probabilities": {
            str(row["id"]): round(float(probability), 6)
            for row, (probability, _) in zip(rows, risks, strict=True)
        },
    }


def _digest(fields):
    encoded = json.dumps(fields, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def _plan_digest(suggestion, rows, attempts):
    return _digest({
        "edition_id": suggestion["edition_id"],
        "group": [
            {
                "balloon_id": row["id"],
                "copy_no": row["copy_no"],
                "point_size": row["point_size"],
                "line_height": row["line_height"],
                "phrase": row["phrase"],
            }
            for row in rows
        ],
        "min_point_size": suggestion["min_point_size"],
        "current_max_point_size": suggestion["current_max_point_size"],
        "recommended_point_size": suggestion["recommended_point_size"],
        "priority_at": suggestion["priority_at"],
        "model_signature": suggestion["model_signature"],
        "attempts": attempts,
    })


def preview(conn, edition_id, balloon_ids, min_point_size, username):
    draft(conn, edition_id)
    rows = _group_rows(conn, edition_id, balloon_ids)
    ceiling = max(row["point_size"] for row in rows)
    if min_point_size > ceiling + ATTEMPT_EPSILON:
        raise DomainError(
            422, "the readable lower bound is above the group's current largest point size"
        )

    signature, pipeline = fit(corpus(conn))
    attempts = []
    recommended = None
    for point_size in _candidates(ceiling, min_point_size):
        attempt = _attempt(pipeline, rows, point_size)
        attempts.append(attempt)
        if attempt["all_below"]:
            recommended = point_size
            break

    status = "previewed" if recommended is not None else "no_solution"
    suggestion = conn.execute(
        """
        INSERT INTO size_suggestions (edition_id, status, min_point_size,
            current_max_point_size, recommended_point_size, priority_at,
            model_spec, model_signature, digest, attempts, created_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (edition_id, status, min_point_size, ceiling, recommended, ATTENTION_THRESHOLD,
         MODEL_SPEC, signature, "0" * 64, Jsonb(attempts), username),
    ).fetchone()
    for row in rows:
        conn.execute(
            """
            INSERT INTO size_suggestion_items
                (suggestion_id, balloon_id, page_no, copy_no, point_size)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (suggestion["id"], row["id"], row["page_no"], row["copy_no"], row["point_size"]),
        )
    conn.execute(
        "UPDATE size_suggestions SET digest = %s WHERE id = %s",
        (_plan_digest(suggestion, rows, attempts), suggestion["id"]),
    )
    return detail(conn, suggestion["id"])


def _items(conn, suggestion_id):
    return conn.execute(
        """
        SELECT i.balloon_id, i.page_no, i.copy_no, i.point_size,
            b.panel_no, b.slot_no, b.shape, b.width_mm, b.height_mm, b.inset_mm,
            (SELECT coalesce(max(copy_no), 0) FROM balloon_copy
             WHERE balloon_id = i.balloon_id) AS current_copy_no
        FROM size_suggestion_items i
        JOIN balloon_slots b ON b.id = i.balloon_id
        WHERE i.suggestion_id = %s
        ORDER BY i.page_no, b.panel_no, b.slot_no
        """,
        (suggestion_id,),
    ).fetchall()


def _receipt_payload(conn, suggestion_id):
    row = conn.execute(
        "SELECT * FROM size_adoption_receipts WHERE suggestion_id = %s", (suggestion_id,)
    ).fetchone()
    if row is None:
        return None
    return {
        "receipt_id": row["receipt_id"],
        "suggestion_id": row["suggestion_id"],
        "reference": row["reference"],
        "digest": row["digest"],
        "point_size": row["point_size"],
        "copy_revisions": row["copy_revisions"],
        "expired_proof_ids": row["expired_proof_ids"],
        "adopted_by": row["adopted_by"],
        "adopted_at": row["adopted_at"],
    }


def _record(conn, suggestion_id, edition_id=None):
    record = conn.execute(
        "SELECT * FROM size_suggestions WHERE id = %s", (suggestion_id,)
    ).fetchone()
    if record is None or (edition_id is not None and record["edition_id"] != edition_id):
        raise DomainError(404, "size suggestion does not exist")
    return record


def detail(conn, suggestion_id, edition_id=None):
    record = _record(conn, suggestion_id, edition_id)
    items = _items(conn, suggestion_id)
    return {
        **record,
        "outdated": record["status"] == "previewed"
        and any(item["copy_no"] != item["current_copy_no"] for item in items),
        "items": items,
        "receipt": _receipt_payload(conn, suggestion_id),
    }


def supersede_for_copy(conn, balloon_id):
    """Void every open suggestion that read this balloon before the change."""
    conn.execute(
        """
        UPDATE size_suggestions s SET status = 'superseded'
        WHERE s.status = 'previewed'
          AND EXISTS (
              SELECT 1 FROM size_suggestion_items i
              WHERE i.suggestion_id = s.id AND i.balloon_id = %s
          )
        """,
        (balloon_id,),
    )


def _expire_pages(conn, edition_id, pages, suggestion_id):
    expired = [
        row["id"] for row in conn.execute(
            """
            SELECT id FROM page_proofs
            WHERE edition_id = %s AND page_no = ANY(%s)
              AND state IN ('queued', 'scored', 'sealed')
            ORDER BY id
            """,
            (edition_id, sorted(pages)),
        ).fetchall()
    ]
    for page_no in sorted(pages):
        supersede_page(
            conn, edition_id, page_no, f"uniform point size suggestion {suggestion_id}"
        )
    return expired


def adopt(conn, suggestion_id, reference, username, digest=None, edition_id=None):
    initial = _record(conn, suggestion_id, edition_id)
    draft(conn, initial["edition_id"])

    suggestion = conn.execute(
        "SELECT * FROM size_suggestions WHERE id = %s FOR UPDATE", (suggestion_id,)
    ).fetchone()
    if suggestion["status"] == "adopted":
        # A lost receipt is recovered by replaying the same call: the stored
        # receipt is returned and no further copy revision is written.  A
        # different ``reference`` is a different adoption attempt, not a retry.
        stored = _receipt_payload(conn, suggestion_id)
        if stored is None or stored["reference"] != reference:
            raise DomainError(409, "this suggestion has already been adopted")
        if digest is not None and stored["digest"] != digest:
            raise DomainError(409, "this suggestion was adopted under a different plan")
        return {**stored, "replayed": True}
    if suggestion["status"] == "no_solution":
        raise DomainError(409, "this suggestion has no viable point size to adopt")
    if suggestion["status"] != "previewed":
        raise DomainError(409, "this suggestion is void; preview the group again")
    if digest is not None and digest != suggestion["digest"]:
        raise DomainError(409, "the suggestion changed since it was previewed")

    items = _items(conn, suggestion_id)
    changed = [item for item in items if item["copy_no"] != item["current_copy_no"]]
    if changed:
        conn.execute(
            "UPDATE size_suggestions SET status = 'superseded' WHERE id = %s",
            (suggestion_id,),
        )
        raise DomainError(409, "a copy in this group was revised after the preview")

    recommended = suggestion["recommended_point_size"]
    revisions = []
    pages = set()
    for item in items:
        current = conn.execute(
            """
            SELECT copy_no, phrase, point_size, line_height FROM balloon_copy
            WHERE balloon_id = %s ORDER BY copy_no DESC LIMIT 1
            """,
            (item["balloon_id"],),
        ).fetchone()
        if math.isclose(current["point_size"], recommended, abs_tol=1e-6):
            revisions.append({
                "balloon_id": item["balloon_id"], "page_no": item["page_no"],
                "copy_no": current["copy_no"], "point_size": recommended, "created": False,
            })
            continue
        inserted = conn.execute(
            """
            INSERT INTO balloon_copy
                (balloon_id, copy_no, phrase, point_size, line_height, note, authored_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING copy_no
            """,
            (item["balloon_id"], current["copy_no"] + 1, current["phrase"],
             recommended, current["line_height"],
             f"uniform {recommended:g} pt for group {suggestion_id}", username),
        ).fetchone()
        revisions.append({
            "balloon_id": item["balloon_id"], "page_no": item["page_no"],
            "copy_no": inserted["copy_no"], "point_size": recommended, "created": True,
        })
        pages.add(item["page_no"])
        # Any other open preview that read this balloon is now out of date.
        supersede_for_copy(conn, item["balloon_id"])

    expired = _expire_pages(conn, suggestion["edition_id"], pages, suggestion_id) if pages else []

    conn.execute(
        """
        INSERT INTO size_adoption_receipts (receipt_id, suggestion_id, reference, digest,
            point_size, copy_revisions, expired_proof_ids, adopted_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (uuid4().hex, suggestion_id, reference, suggestion["digest"], recommended,
         Jsonb(revisions), Jsonb(expired), username),
    )
    conn.execute(
        """
        UPDATE size_suggestions SET status = 'adopted', adopted_point_size = %s,
            adopted_by = %s, adopted_at = now()
        WHERE id = %s
        """,
        (recommended, username, suggestion_id),
    )
    return {**_receipt_payload(conn, suggestion_id), "replayed": False}


def receipt(conn, suggestion_id, edition_id=None):
    _record(conn, suggestion_id, edition_id)
    payload = _receipt_payload(conn, suggestion_id)
    if payload is None:
        raise DomainError(404, "this suggestion has no adoption receipt")
    return payload


def recent(conn, edition_id):
    return conn.execute(
        """
        SELECT id, edition_id, status, min_point_size, current_max_point_size,
            recommended_point_size, priority_at, model_spec, model_signature, digest,
            created_by, created_at, adopted_point_size, adopted_by, adopted_at
        FROM size_suggestions WHERE edition_id = %s ORDER BY id DESC LIMIT 100
        """,
        (edition_id,),
    ).fetchall()
