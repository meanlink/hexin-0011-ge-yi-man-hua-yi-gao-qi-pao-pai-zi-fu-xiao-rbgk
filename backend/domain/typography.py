"""Contour-aware print geometry and script-specific text extent proxies."""
import unicodedata

MM_PER_POINT = 25.4 / 72
CONTOUR_INNER_SCALE = {"box": (1.0, 1.0), "ellipse": (0.87, 0.84), "burst": (0.76, 0.72)}


def interior_mm(row):
    width_scale, height_scale = CONTOUR_INNER_SCALE[row["shape"]]
    width = (row["width_mm"] - 2 * row["inset_mm"]) * width_scale
    height = (row["height_mm"] - 2 * row["inset_mm"]) * height_scale
    return width, height


def character_em(character):
    if unicodedata.category(character) in {"Cf", "Mn", "Me"}:
        return 0.0
    if character.isspace():
        return 0.30
    if unicodedata.east_asian_width(character) in {"W", "F"}:
        return 1.0
    return 0.40 if unicodedata.category(character).startswith("P") else 0.55


def line_em(phrase):
    return [sum(map(character_em, line)) for line in phrase.split("\n")]
