# ruff: noqa: E501
# Keep authored SVG geometry and display text intact.
"""Build the editable brand family from the canonical vector geometry."""

from pathlib import Path

from visual import INK, LIGHT_ORANGE, WHITE, backdrop, icon, label, mark, rect, svg

ROOT = Path(__file__).parent / "brand"
TAGLINE = "Build. Test. Observe. Automate."
DESCRIPTION = "Open-source, self-hosted Kodi development and integration."


def wordmark(x, y, size, *, light=False):
    first = INK if light else WHITE
    last = LIGHT_ORANGE if light else "#ff8718"
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="700" letter-spacing="-2">'
        f'<tspan fill="{first}">KODI</tspan><tspan dx="{int(size * 0.19)}" fill="{last}">LAB</tspan></text>'
    )


def save(name, width, height, title, description, body):
    (ROOT / f"{name}.svg").write_text(
        svg(width, height, title, description, body), encoding="utf-8"
    )


def banner():
    body = backdrop(1280, 720, waves=True)
    body += '<ellipse cx="271" cy="375" rx="171" ry="136" fill="url(#orange-light)" opacity=".32"/>'
    body += mark(155, 146, 2.4, orbit=True)
    body += wordmark(430, 350, 137)
    body += """
    <path d="M473 383h585l-34 44q-7 10-27 10H430q-12 0-6-10l21-31q8-13 28-13Z"
          fill="url(#brand-gradient)"/>
    <path d="M432 430c162-43 259 43 402-20 70-31 137-18 191-8l-21 35H431Z"
          fill="url(#orange-ribbon)" opacity=".65"/>
    <path d="m1070 383 13 0-36 54h-13Zm29 0h13l-36 54h-13Z" fill="#7922eb"/>
    """
    return body


def social():
    body = backdrop(1280, 640)
    body += mark(245, 54, 1.08, simple=True)
    body += wordmark(399, 171, 113)
    body += '<path d="M231 215H1049" stroke="url(#brand-gradient)" stroke-width="6"/>'
    body += label(640, 311, TAGLINE, size=56, weight=700, anchor="middle")
    body += label(640, 363, DESCRIPTION, size=30, fill="#ded5eb", anchor="middle")
    for index, pictogram in enumerate(("monitor", "code", "tree", "layers")):
        x = 320 + index * 166
        color = "#ffae58" if index % 2 == 0 else "#d5a2ff"
        gradient = "orange" if index % 2 == 0 else "purple"
        body += f'<ellipse cx="{x + 70}" cy="517" rx="107" ry="78" fill="url(#{gradient}-light)"/>'
        body += rect(
            x, 425, 140, 126, f"url(#panel-{gradient})", stroke=color, radius=24
        )
        body += icon(pictogram, x + 34, 447, 72, color)
    return body


def main():
    save(
        "v01-project-banner",
        1280,
        720,
        "Kodi Lab",
        "Flask with play symbol and Kodi Lab wordmark on charcoal, with orange and purple ribbons.",
        banner(),
    )
    save(
        "v12-social-preview",
        1280,
        640,
        "Kodi Lab social preview",
        f"{TAGLINE} {DESCRIPTION}",
        social(),
    )
    save(
        "flask-mark",
        196,
        196,
        "Kodi Lab flask mark",
        "Orange-to-purple lab flask with a play triangle and rising bubbles.",
        mark(26, 21, 1.2),
    )
    for light in (False, True):
        mode = "light" if light else "dark"
        plate = "#fff8ef" if light else "#181222"
        save(
            f"wordmark-{mode}",
            680,
            202,
            f"Kodi Lab wordmark for {mode} backgrounds",
            "Flask and play symbol beside the words Kodi Lab.",
            rect(0, 0, 680, 202, plate, radius=24)
            + mark(29, 36, 1.04, light=light)
            + wordmark(184, 128, 76, light=light),
        )
    plate = rect(0, 0, 128, 128, "#21152d", stroke="#52246b", radius=25)
    save(
        "icon",
        128,
        128,
        "Kodi Lab icon",
        "Orange flask with white play triangle on charcoal.",
        plate + mark(16, 4, 0.8, simple=True),
    )
    save(
        "favicon",
        128,
        128,
        "Kodi Lab favicon",
        "Play triangle inside a flask.",
        plate + mark(10, -7, 0.9, simple=True),
    )


if __name__ == "__main__":
    main()
