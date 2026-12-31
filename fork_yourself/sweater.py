"""A knitted record of each timeline. No external fonts or images required."""
from __future__ import annotations

import html
import random

PALETTES = {
    "stay": ("#27585f", "#74d8c9", "#e5f8e6"),
    "leap": ("#643f76", "#cca1ff", "#fbd4dc"),
    "later": ("#784524", "#f3ad5b", "#ffebbe"),
    "merged": ("#582e81", "#36e0c6", "#ffd083", "#ed76bb", "#9b8aff"),
}
OUTLINE = ("M147 49 Q200 77 253 49 L311 77 Q327 86 332 109 L384 286 "
           "L331 304 L295 195 L300 345 Q200 362 100 345 L105 195 L69 304 "
           "L16 286 L68 109 Q73 86 89 77 Z")


def sweater_svg(kind: str, label: str, seed: int = 7, scores=None) -> str:
    colors = PALETTES[kind]
    scores = scores or {"downside": 5, "regret": 5, "reversibility": 5}
    risk, regret, undo = (scores[k] for k in ("downside", "regret", "reversibility"))
    rng = random.Random(seed + round(risk * 100 + regret * 10 + undo))
    ident = "knit-" + kind
    parts = []
    for i in range(10):
        y = 92 + 21 * i
        color = colors[1 + i % (len(colors) - 1)]
        if kind in ("stay", "later"):
            parts.append(f'<rect x="0" y="{y}" width="{400 if kind == "stay" else 200}" height="{6 if i % 2 else 12}" fill="{color}"/>')
        if kind != "stay":
            points = " ".join(f"{x},{y + (x//20 % 2)*int(7+risk)}"
                              for x in range(200 if kind == "later" else 0, 401, 20))
            parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="{rng.randint(6,12)}" points="{points}"/>')
        if kind == "merged" and i % 2:
            for x in range(38, 390, 36):
                parts.append(f'<circle cx="{x}" cy="{y+1}" r="6" fill="{rng.choice(colors)}" stroke="#fff"/>')
    accents = {
        "stay": '<path d="M287 346q24 16 4 27t30 12" fill="none" stroke="#88dfc9" stroke-width="4"/>',
        "leap": '<path d="M120 253l47-35 28 13 69-87 24-3" fill="none" stroke="white" stroke-width="5"/><ellipse cx="229" cy="241" rx="18" ry="14" fill="#100e24" stroke="#f9c8ef" stroke-dasharray="4 3" stroke-width="3"/>',
        "later": '<path d="M200 93v199" stroke="#382e33" stroke-width="6" stroke-dasharray="7 5"/>',
        "merged": '<circle cx="200" cy="191" r="53" fill="#131337" stroke="#ffe197" stroke-dasharray="5 3" stroke-width="6"/><path d="M170 165q0 28 30 28t30-28m-30 62v-62" fill="none" stroke="#fff1c8" stroke-width="5"/><circle cx="170" cy="165" r="10" fill="#36e0c6"/><circle cx="200" cy="165" r="10" fill="#ed76bb"/><circle cx="230" cy="165" r="10" fill="#ffd083"/>'
    }
    bars = "".join(f'<rect x="125" y="{y}" width="150" height="6" rx="3" fill="#1a2034"/><rect x="125" y="{y}" width="{15*v}" height="6" rx="3" fill="{c}"/>'
                   for y, v, c in [(300, risk, "#ef99c5"), (310, regret, "#ffc46d"), (320, undo, "#59dbc6")])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" role="img" aria-label="{html.escape(label)} sweater">
      <defs><clipPath id="{ident}"><path d="{OUTLINE}"/></clipPath>
      <pattern id="{ident}-rib" width="7" height="9" patternUnits="userSpaceOnUse">
        <path d="M0 1l3.5 6L7 1" stroke="#fff" stroke-opacity=".22" fill="none" stroke-width="1.7"/>
      </pattern></defs>
      <path d="{OUTLINE}" fill="{colors[0]}" stroke="{colors[1]}" stroke-width="3"/>
      <g clip-path="url(#{ident})">{"".join(parts)}
        <path d="M101 198l4-65m190 0 4 65M12 269l78 26m220 0 78-26M90 340q110 17 220 0" stroke="{colors[1]}" stroke-width="9" fill="none"/>
        <path d="{OUTLINE}" fill="url(#{ident}-rib)"/>
      </g>
      <path d="M147 49q53 71 106 0" stroke="{colors[1]}" stroke-width="15" fill="#15172a"/>
      {accents[kind]}{bars}</svg>'''


def merged_sweater_svg(seed: int = 7, scores=None) -> str:
    return sweater_svg("merged", "Merged: wearing the decision", seed=seed, scores=scores)
