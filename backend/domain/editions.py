"""The edition row is the serialization point for all press mutations."""
from core.errors import DomainError


def edition(conn, edition_id, lock=False):
    query = "SELECT * FROM press_editions WHERE id = %s"
    if lock:
        query += " FOR UPDATE"
    row = conn.execute(query, (edition_id,)).fetchone()
    if row is None:
        raise DomainError(404, "press edition does not exist")
    return row


def draft(conn, edition_id):
    record = edition(conn, edition_id, lock=True)
    if record["state"] != "draft":
        raise DomainError(409, "edition is already handed to press")
    return record


def legal_page(record, page_no):
    if not 1 <= page_no <= record["page_count"]:
        raise DomainError(422, "page is outside the edition imposition")


def create(conn, item, username):
    row = conn.execute(
        """
        INSERT INTO press_editions(code, title, locale, page_count, source_reference, created_by)
        VALUES (%(code)s, %(title)s, %(locale)s, %(page_count)s, %(source_reference)s, %(username)s)
        ON CONFLICT (code) DO NOTHING RETURNING *
        """,
        {**item, "username": username},
    ).fetchone()
    if row is None:
        raise DomainError(409, "edition code is already staged")
    return row


def recent(conn):
    return conn.execute("SELECT * FROM press_editions ORDER BY id DESC LIMIT 100").fetchall()



def supersede_page(conn, edition_id, page_no, reason):
    conn.execute(
        """
        UPDATE page_proofs SET state = 'superseded',
            close_note = CASE WHEN close_note IS NULL THEN %s ELSE close_note || ' / ' || %s END
        WHERE edition_id = %s AND page_no = %s AND state IN ('queued', 'scored', 'sealed')
        """,
        (reason, reason, edition_id, page_no),
    )
