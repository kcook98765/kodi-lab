# ruff: noqa: E501
# Keep authored SVG geometry and display text intact.
"""Shared SVG drawing primitives for the Kodi Lab visual assets."""

from html import escape

INK = "#21192f"
WHITE = "#fff9f3"
PALE = "#ded5eb"
ORANGE = "#ffad60"
PURPLE = "#d5a2ff"
LIGHT_ORANGE = "#873c00"
LIGHT_PURPLE = "#60228e"
FLASK = "M42 29H78M44 29Q36 29 38 35Q39 40 45 40V57L17 105Q8 122 24 125H96Q112 122 103 105L75 57V40Q81 40 82 35Q84 29 76 29"
PLAY = "M52 66Q50 65 50 69V91Q50 95 54 93L74 82Q78 80 74 78Z"

DEFS = """
<linearGradient id="brand-gradient" x2="100%" y2="44%">
  <stop stop-color="#ffab16"/><stop offset=".38" stop-color="#ff711c"/>
  <stop offset=".72" stop-color="#bd39ed"/><stop offset="1" stop-color="#651aff"/>
</linearGradient>
<linearGradient id="orange-ribbon" x1="6%" x2="78%" y2="78%">
  <stop stop-color="#591b5a"/><stop offset=".39" stop-color="#d84a13"/>
  <stop offset=".67" stop-color="#ff9d0a"/><stop offset=".85" stop-color="#ff5711"/>
  <stop offset="1" stop-color="#641a68"/>
</linearGradient>
<linearGradient id="purple-ribbon" x1="15%" x2="93%" y2="80%">
  <stop stop-color="#301447" stop-opacity=".1"/><stop offset=".39" stop-color="#531a91"/>
  <stop offset=".67" stop-color="#a72bfa"/><stop offset="1" stop-color="#471178"/>
</linearGradient>
<radialGradient id="charcoal" cx="50%" cy="46%" r="79%">
  <stop stop-color="#20182c"/><stop offset=".73" stop-color="#12101e"/><stop offset="1" stop-color="#191021"/>
</radialGradient>
<radialGradient id="orange-light"><stop stop-color="#ff8812" stop-opacity=".53"/><stop offset="1" stop-color="#ff8812" stop-opacity="0"/></radialGradient>
<radialGradient id="purple-light"><stop stop-color="#a23dff" stop-opacity=".56"/><stop offset="1" stop-color="#842bec" stop-opacity="0"/></radialGradient>
<linearGradient id="panel-orange" x2="95%" y2="100%">
  <stop stop-color="#412317"/><stop offset=".42" stop-color="#261927"/><stop offset="1" stop-color="#1c1729"/>
</linearGradient>
<linearGradient id="panel-purple" x2="95%" y2="100%">
  <stop stop-color="#392252"/><stop offset=".52" stop-color="#281d3b"/><stop offset="1" stop-color="#1c1729"/>
</linearGradient>
<linearGradient id="panel-neutral" x2="85%" y2="100%">
  <stop stop-color="#302d44"/><stop offset="1" stop-color="#201b32"/>
</linearGradient>
<linearGradient id="screen" x2="14%" y2="100%">
  <stop stop-color="#242b51"/><stop offset=".68" stop-color="#75367f"/><stop offset="1" stop-color="#ed925a"/>
</linearGradient>
<linearGradient id="desk" x1="33%" x2="75%" y2="100%">
  <stop stop-color="#b86841"/><stop offset=".62" stop-color="#5a3449"/><stop offset="1" stop-color="#2e1e36"/>
</linearGradient>
<linearGradient id="twilight" x1="10%" x2="88%" y2="100%">
  <stop stop-color="#f1a870"/><stop offset=".48" stop-color="#604874"/><stop offset="1" stop-color="#27243d"/>
</linearGradient>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10Z" fill="context-stroke"/></marker>
<linearGradient id="light-paper" x2="92%" y2="100%"><stop stop-color="#fffbf5"/><stop offset="1" stop-color="#f6eefb"/></linearGradient>
<filter id="glow" x="-.6" y="-.6" width="2.2" height="2.2"><feGaussianBlur stdDeviation="13"/></filter>
"""

# Original line pictograms, drawn on a 32 by 32 grid.
ICONS = {
    "browser": '<rect x="3" y="5" width="26" height="22" rx="3"/><path d="M3 11H29M8 8h1m3 0h1"/>',
    "monitor": '<rect x="3" y="4" width="26" height="20" rx="2"/><path d="M16 24v5m-8 0h16"/><path d="M13 9l8 5-8 5Z"/>',
    "code": '<path d="m10 8-7 8 7 8m12-16 7 8-7 8M19 4l-6 24"/>',
    "tree": '<rect x="11" y="3" width="10" height="7" rx="2"/><path d="M16 10v8M6 23v-5h20v5"/><rect x="2" y="23" width="8" height="6" rx="1"/><rect x="12" y="23" width="8" height="6" rx="1"/><rect x="22" y="23" width="8" height="6" rx="1"/>',
    "layers": '<path d="m16 4 14 8-14 8L2 12Zm-14 14 14 8 14-8M2 24l14 7 14-7"/>',
    "profile": '<circle cx="16" cy="10" r="5"/><path d="M6 28v-3a10 10 0 0 1 20 0v3Z"/>',
    "cloud": '<path d="M9 25a7 7 0 0 1-1-14 9 9 0 0 1 17 2 6 6 0 0 1-1 12Z"/><path d="M12 18h8m-4-4v8"/>',
    "shield": '<path d="M16 3 28 8v8c0 6-5 10-12 14C9 26 4 22 4 16V8Z"/><path d="m10 16 4 4 8-9"/>',
    "box": '<path d="m16 3 12 6v14l-12 6-12-6V9Zm0 13L4 9m12 7 12-7m-12 7v13M10 6l12 7"/>',
    "camera": '<path d="M3 9h7l2-4h8l2 4h7v18H3Z"/><circle cx="16" cy="17" r="5"/>',
    "vault": '<rect x="5" y="13" width="22" height="16" rx="3"/><path d="M10 13V8a6 6 0 0 1 12 0v5m-6 5v6"/>',
    "disk": '<ellipse cx="16" cy="7" rx="12" ry="4"/><path d="M4 7v17c0 6 24 6 24 0V7M4 15c0 6 24 6 24 0"/>',
    "download": '<path d="M16 3v18m-7-7 7 7 7-7M4 22v7h24v-7"/>',
    "stop": '<circle cx="16" cy="16" r="13"/><rect x="11" y="11" width="10" height="10" rx="1"/>',
    "link": '<path d="m13 12 6-6a6 6 0 0 1 9 9l-5 5m-4 0-6 6a6 6 0 0 1-9-9l5-5m1 10 12-12"/>',
}


def label(x, y, content, *, size=23, fill=WHITE, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{escape(content)}</text>'
    )


def paragraphs(x, y, lines, *, size=21, fill=PALE, line_height=27):
    return "".join(
        label(x, y + offset * line_height, line, size=size, fill=fill)
        for offset, line in enumerate(lines)
    )


def rect(x, y, width, height, fill, *, stroke="none", radius=20, extra=""):
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="2" {extra}/>'
    )


def icon(name, x, y, size, color):
    return (
        f'<g transform="translate({x} {y}) scale({size / 32:g})" fill="none" '
        f'stroke="{color}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">'
        f"{ICONS[name]}</g>"
    )


def mark(x, y, scale, *, simple=False, orbit=False, light=False):
    outline = ("#4f257c" if light else "#f7b06a") if simple else "url(#brand-gradient)"
    liquid = "#df6310" if simple else "url(#brand-gradient)"
    play = "#fff9f3" if simple else "#ffad36"
    bubbles = (
        ""
        if simple
        else (
            '<circle cx="57" cy="13" r="7.5" fill="#ff9c13"/>'
            '<circle cx="71" cy="1" r="3.8" fill="#dc577e"/>'
            '<circle cx="81" cy="12" r="3.5" fill="#a642ed"/>'
            '<circle cx="71" cy="21" r="3" fill="#c24be1"/>'
        )
    )
    ring = (
        ""
        if not orbit
        else (
            '<path d="M76 55C121 31 126 47 105 65M29 76C-13 105-17 115 28 105"'
            ' fill="none" stroke="#f38b17" stroke-width="4.5" stroke-linecap="round"/>'
        )
    )
    fill_path = (
        "M27 101C46 81 62 111 94 96L101 112Q104 120 94 120H26Q16 120 21 112Z"
        if not simple
        else "M27 77Q49 66 62 78T89 78L102 108Q106 121 94 121H26Q14 121 19 108Z"
    )
    # The compact silhouette keeps the play triangle and omits orbit/bubbles at 16 px.
    return (
        f'<g transform="translate({x} {y}) scale({scale})">{ring}{bubbles}'
        f'<path d="{fill_path}" fill="{liquid}"/>'
        f'<path d="{FLASK}" fill="none" stroke="{outline}" stroke-width="{8 if simple else 7}" '
        f'stroke-linecap="round" stroke-linejoin="round"/>'
        f'<path d="{PLAY}" transform="{("translate(0 13)" if simple else "translate(0 0)")}" fill="{play}"/></g>'
    )


def backdrop(width, height, *, light=False, waves=False):
    if light:
        return (
            '<rect width="100%" height="100%" fill="url(#light-paper)"/>'
            f'<g transform="scale({width / 1280} {height / 720})" opacity=".8">'
            '<path d="M0 0H300C120 5 90 49 0 92Z" fill="#ff9a28"/>'
            '<path d="M1280 0V90c-110-21-170-7-289 18 137-47 167-94 289-108Z" fill="#bb7be6"/>'
            '<path d="M1280 715v5h-258c116-42 211-45 258-58Z" fill="#ffb268"/></g>'
        )
    background = '<rect width="100%" height="100%" fill="url(#charcoal)"/>'
    if not waves:
        return background + (
            f'<g transform="scale({width / 1280} {height / 720})">'
            '<path d="M0 0H234C111 12 90 45 0 96Z" fill="url(#orange-ribbon)"/>'
            '<path d="M0 42C97 2 144 5 214 0H0Z" fill="#ffb233" opacity=".56"/>'
            '<path d="M1280 0h-160c75 18 106 48 160 86Z" fill="url(#purple-ribbon)"/>'
            '<path d="M1280 720h-300c152-24 242-58 300-143Z" fill="url(#purple-ribbon)"/>'
            '<path d="M0 720v-79c70 42 133 54 210 79Z" fill="url(#orange-ribbon)"/>'
            "</g>"
        )
    return background + (
        f'<g transform="scale({width / 1280} {height / 720})">'
        '<ellipse cx="92" cy="43" rx="300" ry="198" fill="url(#orange-light)"/>'
        '<ellipse cx="532" cy="52" rx="260" ry="136" fill="url(#purple-light)"/>'
        '<ellipse cx="1188" cy="639" rx="315" ry="214" fill="url(#orange-light)"/>'
        '<path d="M-12 240C70 207 117 82 231 55C356 28 426 163 553 98C630 54 671 26 707-5"'
        ' fill="none" stroke="#b52cde" stroke-width="33" opacity=".38" filter="url(#glow)"/>'
        '<path d="M0 0H709C633 115 536 137 450 98C353 53 306 20 218 62C91 126 74 231 0 262Z" fill="url(#purple-ribbon)"/>'
        '<path d="M0 0h347C144 41 152 110 0 220Z" fill="url(#orange-ribbon)"/>'
        '<path d="M0 0h231C132 36 84 144 0 132Z" fill="#ff9a24" opacity=".66"/>'
        '<path d="M208 720C372 624 478 566 598 602C724 640 784 670 917 601C1008 554 1144 474 1280 485V720Z" fill="url(#purple-ribbon)"/>'
        '<path d="M211 720C385 626 443 582 573 604C688 625 782 702 935 653C1082 601 1091 423 1280 323V378C1174 448 1135 662 995 720H936C773 715 699 656 569 635C441 610 342 678 260 720Z" fill="url(#orange-ribbon)"/>'
        '<path d="M215 720C380 622 473 567 598 606C732 648 819 670 934 618C1055 561 1170 464 1280 500" fill="none" stroke="#e261f5" stroke-width="2" opacity=".69"/>'
        '<path d="M592 607C724 650 828 701 971 639C1095 587 1091 423 1280 324" fill="none" stroke="#ff961e" stroke-width="2.5" opacity=".92"/>'
        "</g>"
    )


def svg(width, height, title, description, body):
    body = "\n".join(line.rstrip() for line in body.splitlines())
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc" '
        'font-family="DejaVu Sans, Arial, sans-serif">\n'
        f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>\n'
        f"<defs>{DEFS}</defs>\n{body}\n</svg>\n"
    )
