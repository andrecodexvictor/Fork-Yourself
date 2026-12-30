"""Sweater SVG generator.

Each timeline knits a sweater whose pattern encodes the decision:
- Stay: beige, symmetric stripes, one loose thread of regret.
- Leap: chaotic zigzags, a revenue line climbing, a hole at month two.
- Leap in 6 months: half beige, half chaos, stitched down the middle.
- Merged: all three patterns fighting in one gloriously hideous sweater.
"""
from __future__ import annotations

import html
import random

PALETTES = {
    "stay": ["#d8c7a3", "#b8a67e", "#efe6d0", "#8f7f5c"],
    "leap": ["#e63946", "#ffb703", "#118ab2", "#06d6a0", "#8338ec"],
    "later": ["#d8c7a3", "#e63946", "#118ab2", "#efe6d0", "#ffb703"],
    "merged": ["#e63946", "#06d6a0", "#ffb703", "#8338ec", "#118ab2", "#ff70a6"],
}

SWEATER_PATH = (
    "M150 40 L110 55 L55 130 L95 155 L105 135 L105 330 L295 330 L295 135 "
    "L305 155 L345 130 L290 55 L250 40 Q200 75 150 40 Z"
)


def _bands(kind: str, rng: random.Random) -> str:
    colors = PALETTES[kind]
    parts: list[str] = []
    y = 95
    row = 0
    while y < 330:
        h = rng.choice([14, 18, 22, 26]) if kind != "stay" else 18
        color = colors[row % len(colors)]
        if kind == "stay":
            parts.append(f'<rect x="100" y="{y}" width="200" height="{h}" fill="{color}"/>')
        elif kind == "leap":
            pts = []
            x = 100
            while x <= 300:
                pts.append(f"{x},{y + (0 if (x // 25) % 2 == 0 else h)}")
                x += 25
            parts.append(
                f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" '
                f'stroke-width="{max(6, h - 6)}"/>'
            )
        elif kind == "later":
            parts.append(f'<rect x="100" y="{y}" width="100" height="{h}" fill="{colors[row % 2]}"/>')
            parts.append(
                f'<rect x="200" y="{y}" width="100" height="{h}" '
                f'fill="{colors[1 + (row % (len(colors) - 1))]}"/>'
            )
        else:  # merged: everything fights
            parts.append(f'<rect x="100" y="{y}" width="200" height="{h}" fill="{color}"/>')
            for cx in range(120, 300, 36):
                parts.append(
                    f'<circle cx="{cx + rng.randint(-6, 6)}" cy="{y + h // 2}" r="7" '
                    f'fill="{rng.choice(colors)}" stroke="#fff" stroke-width="2"/>'
                )
        y += h + (2 if kind == "stay" else 4)
        row += 1
    return "\n".join(parts)


def sweater_svg(kind: str, label: str, seed: int = 7, scores=None) -> str:
    """Return a standalone SVG string for one timeline (or 'merged')."""
    if kind not in PALETTES:
        raise ValueError(f"unknown sweater kind: {kind}")
    scores = scores or {"downside": 5, "regret": 5, "reversibility": 5}
    risk, regret, undo = (scores[k] for k in ("downside", "regret", "reversibility"))
    seed += round(risk * 100 + regret * 10 + undo)
    rng = random.Random(seed + list(PALETTES).index(kind))
    safe_label = html.escape(label)
    extras = ""
    if kind == "stay":
        # The loose thread of regret.
        extras = (
            '<path d="M292 318 q26 18 12 34 q-12 14 4 24" fill="none" '
            'stroke="#8f7f5c" stroke-width="3" stroke-dasharray="5 4"/>'
            '<circle cx="308" cy="378" r="4" fill="#8f7f5c"/>'
        )
    elif kind == "leap":
        # Revenue line climbing + the month-two hole.
        extras = (
            '<polyline points="120,300 165,285 205,240 245,205 285,150" fill="none" '
            'stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>'
            '<ellipse cx="238" cy="262" rx="17" ry="11" fill="#1b1b2f"/>'
            '<text x="238" y="292" text-anchor="middle" font-size="11" fill="#fff">month 2</text>'
        )
    elif kind == "later":
        extras = (
            '<line x1="200" y1="80" x2="200" y2="330" stroke="#1b1b2f" '
            'stroke-width="4" stroke-dasharray="8 6"/>'
        )
    else:
        extras = (
            '<text x="200" y="215" text-anchor="middle" font-size="34">🎄</text>'
            '<text x="145" y="160" text-anchor="middle" font-size="24">⭐</text>'
            '<text x="258" y="285" text-anchor="middle" font-size="24">🧦</text>'
            '<path d="M105 330 q95 34 190 0" fill="none" stroke="#ff70a6" stroke-width="7"/>'
        )
    if kind == "merged":
        extras += ('<path d="M110 131 L139 106 L169 131 L199 106 L229 131 L259 106 L290 131" '
                   'stroke="#05efde" stroke-width="9" fill="none"/>'
                   '<path d="M110 250 L139 280 L169 250 L199 280 L229 250 L259 280 L290 250" '
                   'stroke="#f300b6" stroke-width="10" fill="none"/>'
                   '<path d="M108 145 H292 M108 235 H292" stroke="#270046" stroke-width="8" '
                   'stroke-dasharray="5 8"/>')
    # The three cuff marks encode the scores on the same 0–10 scale as the map.
    marks = "".join(
        f'<rect x="118" y="{y}" width="164" height="6" rx="3" fill="#15152a"/>'
        f'<rect x="120" y="{y+1}" width="{16*v}" height="4" rx="2" fill="{color}"/>'
        for y, v, color in [(305, risk, "#ff6272"), (313, regret, "#ffc44d"), (321, undo, "#44e5cc")])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" role="img" aria-label="{safe_label} sweater">
  <defs><clipPath id="clip-{kind}"><path d="{SWEATER_PATH}"/></clipPath></defs>
  <path d="{SWEATER_PATH}" fill="#f4ead5" stroke="#1b1b2f" stroke-width="5"/>
  <g clip-path="url(#clip-{kind})">
    {_bands(kind, rng)}
  </g>
  <path d="{SWEATER_PATH}" fill="none" stroke="#1b1b2f" stroke-width="5"/>
  <path d="M150 40 Q200 75 250 40" fill="none" stroke="#1b1b2f" stroke-width="6"/>
  {extras}{marks}
  <text x="200" y="392" text-anchor="middle" font-family="Georgia, serif" font-size="17" fill="currentColor">{safe_label}</text>
</svg>'''


def merged_sweater_svg(seed: int = 7, scores=None) -> str:
    return sweater_svg("merged", "Merged: wearing the decision", seed=seed, scores=scores)
