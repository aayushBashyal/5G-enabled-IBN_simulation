"""A deterministic SVG with one cell per preregistered non-reference contrast."""

from xml.sax.saxutils import escape

PANELS = [
    ("same10", "Mixed traffic · same flow · 10 Mbps"),
    ("split10", "Mixed traffic · separate flows · 10 Mbps"),
    ("crowd10", "Genuine crowd · separate flows · 10 Mbps"),
    ("split20", "Mixed traffic · separate flows · 20 Mbps"),
]
FILL = {
    "win": ("#d0f2e6", "#075543", "✓"),
    "loss": ("#fce0d9", "#8a2b22", "×"),
    "neutral": ("#e9eff6", "#243e5a", "·"),
    "no_trigger": ("#f4f5f7", "#667382", "—"),
    "incomplete": ("#fff0ca", "#775212", "?"),
}


def figure(rows):
    index = {(r["condition"], int(r["seed"]), int(r["pct"])): r for r in rows}
    if len(rows) != len(index) or len(index) != 128:
        raise ValueError("Expected every planned alternative")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1180" height="946" viewBox="0 0 1180 946" role="img" aria-labelledby="title desc">',
        '<title id="title">One budget change compared with Phase 5</title>',
        '<desc id="desc">Four panels show changes in timely genuine delivery in percentage points. Each row is one seed. A cross marks a failed guard or a loss of one point or more.</desc>',
        '<rect width="1180" height="946" fill="#f7f9fc"/>',
        '<g font-family="DejaVu Sans, sans-serif">',
    ]

    def text(x, y, s, size=14, weight=400, color="#19334b", align="start"):
        svg.append(
            f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{align}" font-size="{size}" font-weight="{weight}">{escape(str(s))}</text>'
        )

    def box(x, y, w, h, color, radius=5):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>')

    text(32, 35, "PHASE 6C.1    /    DEVELOPMENT PILOT", 14, 700, "#146b62")
    text(32, 76, "Does changing the UDP budget protect genuine service?", 29, 700)
    text(
        32,
        106,
        "Each cell shows the change in timely genuine delivery over three seconds, in percentage points versus the 80% rule.",
        16,
    )
    for x, status, label in [
        (32, "win", "At least +1, guards pass"),
        (320, "loss", "Guard failed or at least 1 point lost"),
        (684, "neutral", "Smaller change, guards pass"),
        (1008, "no_trigger", "No decision"),
    ]:
        fill, color, mark = FILL[status]
        box(x, 125, 29, 25, fill)
        text(x + 14, 143, mark, 17, 700, color, "middle")
        text(x + 37, 143, label, 14)
    for i, (case, title) in enumerate(PANELS):
        x = 30 + (i % 2) * 570
        y = 171 + (i // 2) * 348
        box(x, y, 550, 332, "white", 10)
        text(x + 16, y + 30, title, 18, 700)
        for dx, label in [
            (35, "Seed"),
            (91, "Tick"),
            (137, "Mix"),
            (210, "70%"),
            (305, "75%"),
            (400, "85%"),
            (495, "90%"),
        ]:
            text(x + dx, y + 60, label, 13, 700, "#546579", "middle")
        for j, seed in enumerate(range(40, 48)):
            yy = y + 70 + j * 32
            ref = index[case, seed, 70]
            text(x + 35, yy + 19, seed, 14, 700, align="middle")
            text(x + 91, yy + 19, ref["tick"] or "–", 14, align="middle")
            text(
                x + 137,
                yy + 19,
                {"harmful": "H", "genuine_only": "G", "no_trigger": "–"}[ref["scope"]],
                14,
                align="middle",
            )
            for k, pct in enumerate((70, 75, 85, 90)):
                item = index[case, seed, pct]
                fill, ink, mark = FILL[item["status"]]
                xx = x + 165 + k * 95
                box(xx, yy, 90, 27, fill)
                value = item["timely_genuine_pp"]
                label = mark if value == "" else f"{mark} {float(value):+.2f}"
                text(xx + 45, yy + 19, label, 14, 700, ink, "middle")
    text(
        32,
        887,
        "H = harmful demand present. G = genuine demand only. Tick is the decision second. A dash means no eligible intervention.",
        14,
    )
    text(
        32,
        913,
        "Guard checks use unrounded values. The same eight seeds repeat across conditions. The seed is the independent unit.",
        14,
    )
    svg.append("</g></svg>")
    return "\n".join(svg) + "\n"
