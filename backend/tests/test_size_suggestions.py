"""End-to-end checks for uniform point-size suggestions against PostgreSQL.

These exercises need a real database because the guarantees under test are
relational: the frozen copy revision on each suggestion item, the unique
receipt per suggestion, and the same-transaction proof expiry.

Point ``DATABASE_URL`` at a scratch database and opt in with
``HEXIN_TEST_DB=1``, then from ``backend/``::

    DATABASE_URL=postgresql://... HEXIN_TEST_DB=1 python3 -m unittest tests.test_size_suggestions

The module truncates the domain tables first, so never aim it at a database
that holds data you want to keep.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LIVE = os.environ.get("HEXIN_TEST_DB") == "1" and bool(os.environ.get("DATABASE_URL"))

if LIVE:
    from core.bootstrap import migrate
    from core.db import transaction
    from core.errors import DomainError
    from domain import copybook, proof_requests, proof_scoring, size_suggestions
    from domain.seed import seed


def _reset(conn):
    conn.execute(
        "TRUNCATE size_adoption_receipts, size_suggestion_items, size_suggestions, "
        "press_handoffs, ink_measurements, proof_items, page_proofs, balloon_copy, "
        "balloon_slots, press_editions, calibration_strips, jobs RESTART IDENTITY CASCADE"
    )


@unittest.skipUnless(LIVE, "set DATABASE_URL and HEXIN_TEST_DB=1 to run against PostgreSQL")
class SizeSuggestionLiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def setUp(self):
        with transaction() as conn:
            _reset(conn)
            seed(conn)
            self.balloons = [
                row["id"] for row in conn.execute(
                    "SELECT id FROM balloon_slots ORDER BY id"
                ).fetchall()
            ]

    def preview(self, ids=None, floor=6.0):
        with transaction() as conn:
            return size_suggestions.preview(conn, 1, ids or self.balloons, floor, "operator")

    def test_preview_steps_down_half_a_point_from_the_group_max(self):
        result = self.preview()
        sizes = [attempt["point_size"] for attempt in result["attempts"]]
        current_max = result["current_max_point_size"]
        self.assertEqual(sizes[0], current_max)
        self.assertTrue(
            all(abs((a - b) - 0.5) < 1e-6 for a, b in zip(sizes, sizes[1:])),
            f"expected half-point steps from {current_max}, got {sizes}",
        )
        self.assertEqual(result["recommended_point_size"], 8.0)
        self.assertTrue(result["attempts"][-1]["all_below"])
        self.assertTrue(all(not attempt["all_below"] for attempt in result["attempts"][:-1]))

    def test_no_solution_reports_null_instead_of_guessing(self):
        with transaction() as conn:
            balloon = conn.execute(
                """INSERT INTO balloon_slots(edition_id,page_no,panel_no,slot_no,
                   width_mm,height_mm,inset_mm,shape) VALUES (1,1,9,9,8,5,0.5,'box')
                   RETURNING id"""
            ).fetchone()["id"]
            conn.execute(
                """INSERT INTO balloon_copy(balloon_id,copy_no,phrase,point_size,line_height,
                   note,authored_by) VALUES (%s,1,%s,8,1.2,'tight','operator')""",
                (balloon, "今晚的渡口又停运了吗？这句很长很长"),
            )
        result = self.preview([balloon])
        self.assertEqual(result["status"], "no_solution")
        self.assertIsNone(result["recommended_point_size"])
        self.assertTrue(all(not attempt["all_below"] for attempt in result["attempts"]))
        with transaction() as conn, self.assertRaises(DomainError) as caught:
            size_suggestions.adopt(conn, result["id"], "ref-nosolution", "operator")
        self.assertEqual(caught.exception.status, 409)

    def test_readable_lower_bound_above_group_max_is_rejected(self):
        with transaction() as conn, self.assertRaises(DomainError) as caught:
            size_suggestions.preview(conn, 1, self.balloons, 20.0, "operator")
        self.assertEqual(caught.exception.status, 422)

    def test_adoption_writes_whole_group_and_supersedes_page_proofs(self):
        with transaction() as conn:
            proof = proof_requests.request_page(conn, 1, 1, "operator")["proof"]
        with transaction() as conn:
            proof_scoring.grade(conn, proof["id"])
        suggestion = self.preview([b for b in self.balloons if b in (1, 2)])

        with transaction() as conn:
            receipt = size_suggestions.adopt(
                conn, suggestion["id"], "ref-adopt-1", "operator", suggestion["digest"]
            )

        self.assertEqual(receipt["point_size"], suggestion["recommended_point_size"])
        self.assertIn(proof["id"], receipt["expired_proof_ids"])
        self.assertTrue(all(entry["created"] for entry in receipt["copy_revisions"]))
        with transaction() as conn:
            sizes = {
                row["balloon_id"]: row["point_size"] for row in conn.execute(
                    """SELECT balloon_id, point_size FROM balloon_copy
                       WHERE (balloon_id, copy_no) IN (
                           SELECT balloon_id, max(copy_no) FROM balloon_copy GROUP BY balloon_id)"""
                ).fetchall()
            }
            self.assertEqual(sizes[1], receipt["point_size"])
            self.assertEqual(sizes[2], receipt["point_size"])
            self.assertNotEqual(sizes[3], receipt["point_size"])
            proof_row = conn.execute(
                "SELECT state FROM page_proofs WHERE id = %s", (proof["id"],)
            ).fetchone()
            self.assertEqual(proof_row["state"], "superseded")

    def test_superseded_proof_keeps_the_point_size_it_was_printed_at(self):
        with transaction() as conn:
            proof = proof_requests.request_page(conn, 1, 1, "operator")["proof"]
        with transaction() as conn:
            proof_scoring.grade(conn, proof["id"])
            before = conn.execute(
                """SELECT i.balloon_id, c.point_size FROM proof_items i
                   JOIN balloon_copy c ON (c.balloon_id, c.copy_no) = (i.balloon_id, i.copy_no)
                   WHERE i.proof_id = %s ORDER BY i.balloon_id""",
                (proof["id"],),
            ).fetchall()
        suggestion = self.preview([b for b in self.balloons if b in (1, 2)])
        with transaction() as conn:
            size_suggestions.adopt(
                conn, suggestion["id"], "ref-history-1", "operator", suggestion["digest"]
            )
        with transaction() as conn:
            after = conn.execute(
                """SELECT i.balloon_id, c.point_size FROM proof_items i
                   JOIN balloon_copy c ON (c.balloon_id, c.copy_no) = (i.balloon_id, i.copy_no)
                   WHERE i.proof_id = %s ORDER BY i.balloon_id""",
                (proof["id"],),
            ).fetchall()
        self.assertEqual(before, after)

    def test_one_amended_copy_voids_the_whole_group(self):
        suggestion = self.preview()
        with transaction() as conn:
            copybook.append(
                conn, 1, self.balloons[0],
                {"based_on": 1, "phrase": "今晚的渡口又停运了吗？", "point_size": 9.0,
                 "line_height": 1.25, "note": "late edit"},
                "operator",
            )
        with transaction() as conn:
            detail = size_suggestions.detail(conn, suggestion["id"])
        self.assertEqual(detail["status"], "superseded")
        with transaction() as conn, self.assertRaises(DomainError) as caught:
            size_suggestions.adopt(
                conn, suggestion["id"], "ref-late", "operator", suggestion["digest"]
            )
        self.assertEqual(caught.exception.status, 409)
        with transaction() as conn:
            maximum = conn.execute(
                "SELECT max(copy_no) AS n FROM balloon_copy WHERE balloon_id = %s",
                (self.balloons[0],),
            ).fetchone()["n"]
        self.assertEqual(maximum, 2)  # the late edit only, no adoption write

    def test_replaying_adoption_returns_the_receipt_without_new_revisions(self):
        suggestion = self.preview()
        with transaction() as conn:
            first = size_suggestions.adopt(
                conn, suggestion["id"], "ref-replay-1", "operator", suggestion["digest"]
            )
        with transaction() as conn:
            before = conn.execute(
                "SELECT count(*) AS n FROM balloon_copy"
            ).fetchone()["n"]
        with transaction() as conn:
            again = size_suggestions.adopt(
                conn, suggestion["id"], "ref-replay-1", "operator", suggestion["digest"]
            )
        with transaction() as conn:
            after = conn.execute("SELECT count(*) AS n FROM balloon_copy").fetchone()["n"]
        self.assertTrue(again["replayed"])
        self.assertEqual(again["receipt_id"], first["receipt_id"])
        self.assertEqual(before, after)

    def test_stale_digest_is_refused(self):
        suggestion = self.preview()
        with transaction() as conn, self.assertRaises(DomainError) as caught:
            size_suggestions.adopt(
                conn, suggestion["id"], "ref-stale-digest", "operator", "0" * 64
            )
        self.assertEqual(caught.exception.status, 409)


if __name__ == "__main__":
    unittest.main()
