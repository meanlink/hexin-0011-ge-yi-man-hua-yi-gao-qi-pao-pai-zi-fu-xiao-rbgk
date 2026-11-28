"""Known contour outcomes from independent press calibration strips."""
from core.errors import DomainError


def insert(conn, strip, duplicate_ok=False):
    record = conn.execute(
        """
        INSERT INTO calibration_strips(code, width_mm, height_mm, inset_mm, shape, phrase,
            point_size, line_height, observed_spill, origin)
        VALUES (%(code)s, %(width_mm)s, %(height_mm)s, %(inset_mm)s, %(shape)s, %(phrase)s,
            %(point_size)s, %(line_height)s, %(observed_spill)s, %(origin)s)
        ON CONFLICT (code) DO NOTHING RETURNING *
        """,
        strip,
    ).fetchone()
    if record is None and not duplicate_ok:
        raise DomainError(409, "calibration strip code was already recorded")
    return record


def corpus(conn):
    return conn.execute("SELECT * FROM calibration_strips ORDER BY code").fetchall()


def overview(conn):
    return conn.execute(
        """
        SELECT shape, count(*) AS strips,
            count(*) FILTER (WHERE observed_spill) AS overflow_strips
        FROM calibration_strips GROUP BY shape ORDER BY shape
        """
    ).fetchall()
