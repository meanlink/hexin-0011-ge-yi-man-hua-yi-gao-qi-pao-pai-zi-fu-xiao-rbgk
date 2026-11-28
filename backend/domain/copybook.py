"""Append-only translated copy with optimistic version preconditions."""
from core.errors import DomainError

from domain.balloons import find
from domain.editions import draft, supersede_page
from domain.size_suggestions import supersede_for_copy


def revisions(conn, edition_id, balloon_id):
    find(conn, edition_id, balloon_id)
    return conn.execute(
        "SELECT * FROM balloon_copy WHERE balloon_id = %s ORDER BY copy_no DESC",
        (balloon_id,),
    ).fetchall()


def append(conn, edition_id, balloon_id, changes, username):
    draft(conn, edition_id)
    slot = find(conn, edition_id, balloon_id)
    current = conn.execute(
        "SELECT coalesce(max(copy_no), 0) AS current FROM balloon_copy WHERE balloon_id = %s",
        (balloon_id,),
    ).fetchone()["current"]
    if current != changes["based_on"]:
        raise DomainError(409, f"copy changed, current revision is {current}")
    result = conn.execute(
        """
        INSERT INTO balloon_copy(balloon_id, copy_no, phrase, point_size, line_height, note, authored_by)
        VALUES (%(balloon_id)s, %(copy_no)s, %(phrase)s, %(point_size)s, %(line_height)s,
            %(note)s, %(username)s) RETURNING *
        """,
        {**changes, "balloon_id": balloon_id, "copy_no": current + 1, "username": username},
    ).fetchone()
    supersede_page(conn, edition_id, slot["page_no"], "copy revision changed")
    supersede_for_copy(conn, balloon_id)
    return result
