"""Deterministic independent control strips and a fictional two-page edition."""
import random

from domain.signals import extract

SEED = 241
EDITION = {
    "code": "NIGHT-POST-ZH-R1",
    "title": "夜班邮差",
    "locale": "zh-CN",
    "page_count": 2,
    "reference": "night-post-r1-layered.tiff",
}
BALLOONS = (
    (1, 1, 1, 31, 15, 1.8, "ellipse", "今晚的渡口又停运了吗？", 9, 1.25),
    (1, 2, 1, 40, 22, 2.0, "box", "请把回信交给值班人。", 10, 1.20),
    (2, 1, 1, 52, 24, 2.0, "burst", "等一下！灯还亮着。", 11, 1.15),
)
PHRASES = (
    "回件", "到站后在亭边等我", "今晚桥下涨水，邮袋明早才能送过来。",
    "Go now!", "The last ferry is waiting.", "We still have three streets to cover.\nCall ahead.",
    "夜行便", "駅の前で待っています。", "明朝の荷物は\n南口の窓口へお願いします。",
    "¡Vamos!", "Queda una carta en la mesa.", "El paso sigue cerrado.\nLlama cuando llegues.",
)


def controls():
    rng = random.Random(SEED)
    for index in range(144):
        row = {
            "code": f"CONTROL-{index + 1:03d}",
            "width_mm": rng.randint(15, 52),
            "height_mm": rng.randint(8, 27),
            "inset_mm": rng.choice((1.0, 1.5, 2.0, 2.5)),
            "shape": ("box", "ellipse", "burst")[index % 3],
            "phrase": PHRASES[rng.randrange(len(PHRASES))],
            "point_size": rng.choice((7.5, 9.0, 10.5, 12.0, 15.0)),
            "line_height": rng.choice((1.05, 1.15, 1.25, 1.4, 1.6)),
            "origin": "synthetic reference strips v1",
        }
        inline, vertical, density, aspect, breaks, _ = extract(row)
        pressure = (vertical + 0.32 * density + 0.09 * inline * vertical
                    + 0.045 * breaks * aspect + rng.uniform(-0.16, 0.16))
        yield {**row, "observed_spill": pressure > 0.91}
