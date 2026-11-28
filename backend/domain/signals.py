"""Dimensionless input signals for cross-terms in the spill model."""
from math import ceil

from domain.typography import MM_PER_POINT, interior_mm, line_em

SIGNALS = ("inline_pressure", "vertical_pressure", "fill_density",
           "contour_aspect", "explicit_breaks", "line_spacing")


def extract(row):
    width, height = interior_mm(row)
    em_mm = row["point_size"] * MM_PER_POINT
    lines = line_em(row["phrase"])
    wrap_lines = sum(max(1, ceil(em_mm * extent / width)) for extent in lines)
    return [
        em_mm * max(lines) / width,
        em_mm * row["line_height"] * wrap_lines / height,
        sum(lines) * em_mm ** 2 / (width * height),
        width / height,
        len(lines) - 1,
        row["line_height"],
    ]
