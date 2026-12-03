# ruff: noqa: E501
# Keep authored SVG geometry and display text intact.
"""Editable architecture plates, built with original SVG illustration and type."""

from pathlib import Path

from visual import (
    INK,
    LIGHT_ORANGE,
    LIGHT_PURPLE,
    ORANGE,
    PALE,
    PURPLE,
    WHITE,
    backdrop,
    icon,
    label,
    mark,
    paragraphs,
    rect,
    svg,
)

ROOT = Path(__file__).parent / "architecture"
WIDTH = 1280
MUTED = "#564561"
NEUTRAL = "#c6c2e4"
LIGHT_FILLS = {"orange": "#fff2e4", "purple": "#f3e8fc", "neutral": "#f9f5ff"}
DARK_ACCENTS = {"orange": ORANGE, "purple": PURPLE, "neutral": NEUTRAL}
LIGHT_ACCENTS = {"orange": LIGHT_ORANGE, "purple": LIGHT_PURPLE, "neutral": MUTED}


def panel(x, y, width, height, tone="neutral", *, light=False, dashed=False):
    palette = LIGHT_ACCENTS if light else DARK_ACCENTS
    fill = LIGHT_FILLS[tone] if light else f"url(#panel-{tone})"
    dash = 'stroke-dasharray="8 6"' if dashed else ""
    return rect(x, y, width, height, fill, stroke=palette[tone], radius=17, extra=dash)


def card(
    x,
    y,
    width,
    height,
    title,
    lines,
    *,
    tone="neutral",
    pictogram=None,
    light=False,
    dashed=False,
    size=20,
):
    palette = LIGHT_ACCENTS if light else DARK_ACCENTS
    body = panel(x, y, width, height, tone, light=light, dashed=dashed)
    title_x = x + 20
    if pictogram is not None:
        body += icon(pictogram, x + 18, y + 17, 30, palette[tone])
        title_x += 42
    body += label(
        title_x,
        y + 40,
        title,
        size=20 if width < 300 else 22,
        fill=INK if light else WHITE,
        weight=700,
    )
    body += paragraphs(
        x + 20, y + 67, lines, size=size, fill=MUTED if light else PALE, line_height=25
    )
    return f'<g data-box="{x} {y} {width} {height}">{body}</g>'


def edge(path, *, tone="neutral", optional=False, light=False, both=False):
    color = (LIGHT_ACCENTS if light else DARK_ACCENTS)[tone]
    start = ' marker-start="url(#arrow)"' if both else ""
    dash = ' stroke-dasharray="8 7"' if optional else ""
    return (
        f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.8" '
        f'stroke-linejoin="round" marker-end="url(#arrow)"{start}{dash}/>'
    )


def frame(x, y, width, height, title, *, tone="orange", light=False, title_offset=20):
    color = (LIGHT_ACCENTS if light else DARK_ACCENTS)[tone]
    fill = "#fffbf8" if light else "#191424"
    body = rect(x, y, width, height, fill, stroke=color, extra='stroke-dasharray="9 6"')
    return body + label(
        x + title_offset, y + 33, title, size=19, fill=color, weight=700
    )


def heading(title, subtitle, height, *, light=False):
    body = backdrop(WIDTH, height, light=light)
    body += mark(39, 2, 0.68, simple=True, light=light)
    body += label(137, 59, title, size=42, weight=700, fill=INK if light else WHITE)
    body += label(139, 94, subtitle, size=22, fill=MUTED if light else PALE)
    body += '<path d="M137 114H1229" stroke="url(#brand-gradient)" stroke-width="3"/>'
    return body


def footer(y, text, *, light=False):
    color = LIGHT_PURPLE if light else PURPLE
    body = '<path d="M46 %sH1234" stroke="url(#brand-gradient)" stroke-width="2"/>' % (
        y - 32
    )
    body += rect(46, y - 24, 1188, 37, "#fff8f5" if light else "#21172c", radius=10)
    return body + label(640, y, text, size=19, fill=color, anchor="middle")


def access(y=140, *, light=False):
    body = card(
        46,
        y,
        350,
        110,
        "Person using Web",
        ["Web interface · manual access"],
        tone="orange",
        pictogram="browser",
        light=light,
    )
    body += card(
        465,
        y,
        350,
        110,
        "Optional MCP client",
        ["User-selected agent or harness"],
        tone="purple",
        pictogram="code",
        light=light,
        dashed=True,
        size=18,
    )
    body += card(
        884,
        y,
        350,
        110,
        "Optional AI model",
        ["Local or cloud · used by the client"],
        tone="purple",
        pictogram="cloud",
        light=light,
        dashed=True,
        size=18,
    )
    body += edge(
        f"M884 {y + 54}H815", tone="purple", optional=True, both=True, light=light
    )
    return body


def access_into(y, *, light=False):
    return edge(f"M221 250V{y}", tone="orange", light=light) + edge(
        f"M640 250V{y}", tone="purple", light=light, optional=True
    )


def landscape_screen(x, y, scale=1):
    return f"""
    <g transform="translate({x} {y}) scale({scale})">
      <path d="M14 7l173-7 5 104-174 9z" fill="#1b172a" stroke="#ae85ae" stroke-width="2"/>
      <path d="M21 14l158-7 4 87-158 8z" fill="url(#screen)"/>
      <path d="M24 74l41-34 25 15 42-32 49 32 2 39-158 8z" fill="#352949"/>
      <path d="M24 85l43-24 38 13 36-22 40 21 2 21-158 8z" fill="#242337"/>
      <path d="M86 46l24 12-23 14z" fill="#ffd3ab"/>
      <path d="M86 106h23l2 17 24 5-63 4 14-10z" fill="#252137" stroke="#786383"/>
    </g>"""


def laptop(x, y, scale=1):
    return f"""
    <g transform="translate({x} {y}) scale({scale})">
      <path d="M16 8l119-9 14 72-119 14z" fill="#12101c" stroke="#937a9e" stroke-width="3"/>
      <path d="M24 16l104-8 11 55-105 12z" fill="#36334f"/>
      <path d="M90 27l-10 10 11 7m20-20 10 8-10 10m-7-21-6 26" fill="none" stroke="#f4c0fc" stroke-width="2.5"/>
      <path d="M36 26l24-2m-23 11 35-3m-33 13 18-2m-17 10 29-3" stroke="#f8a45e" stroke-width="2"/>
      <path d="M30 85l119-14 36 20-143 18L0 101z" fill="#c9a7bc" stroke="#302435" stroke-width="2"/>
      <path d="M40 85l99-11 24 13-104 13z" fill="#342d48"/>
      <path d="M16 101l149-17" stroke="#f2c4c4" opacity=".55"/>
    </g>"""


def console(x, y, scale=1):
    return f"""
    <g transform="translate({x} {y}) scale({scale})">
      <path d="M0 13l16-13h97l20 12-12 13H12z" fill="#63506a"/>
      <path d="M0 13h121v44H0z" fill="#241c31" stroke="#745675"/>
      <path d="M121 13l12-1v36l-12 9z" fill="#1b1325"/>
      <path d="M10 32h36m-36 8h36m47-10h17m-17 9h17" stroke="#ffb25a" stroke-width="2"/>
      {mark(53, 16, 0.28, simple=True)}
    </g>"""


def plant(x, y, scale=1):
    return f"""
    <g transform="translate({x} {y}) scale({scale})">
      <path d="M31 78C36 58 29 42 18 21m13 56c-2-23 14-44 21-59m-21 62c1-21-15-24-25-33" fill="none" stroke="#42483c" stroke-width="3"/>
      <path d="M28 57C10 45 6 20 7 8c18 8 26 33 21 49zm8-3c1-20 12-36 31-42 0 19-14 38-31 42zm-12 14C12 67 1 58-2 45c13 2 23 7 26 23z" fill="#5c7256"/>
      <path d="M13 74h36l-7 34H20z" fill="#af6554" stroke="#d79677"/>
      <ellipse cx="31" cy="74" rx="18" ry="4" fill="#3f343c"/>
    </g>"""


def scene(x, y, kind, scale=1):
    tone = "orange" if kind == "dev" else "purple"
    body = f'<g transform="translate({x} {y}) scale({scale})">'
    body += rect(0, 0, 370, 202, "url(#twilight)", stroke="#966b93", radius=14)
    body += f'<ellipse cx="78" cy="64" rx="92" ry="83" fill="url(#{tone}-light)"/>'
    body += '<path d="M0 148l101-32 269 18v51q0 17-17 17H17Q0 202 0 185z" fill="url(#desk)"/>'
    body += '<path d="M8 154l91-27 251 13M31 173l125-26M223 181l134-23" stroke="#efae85" opacity=".35"/>'
    body += '<ellipse cx="185" cy="169" rx="162" ry="18" fill="#160f23" opacity=".55"/>'
    body += plant(19, 70, 0.67)
    if kind == "dev":
        body += landscape_screen(150, 32, 1.01)
        body += laptop(58, 87, 0.8)
        body += console(182, 124, 0.84)
    elif kind == "production":
        body += landscape_screen(141, 22, 1.05)
        body += laptop(35, 91, 0.71)
        body += '<path d="M144 140q19-42 40-13" fill="none" stroke="#f2b4ff" stroke-width="2.4" stroke-dasharray="5 4"/>'
        body += '<circle cx="184" cy="127" r="4" fill="#f2b4ff"/>'
    else:
        body += landscape_screen(53, 51, 0.72)
        body += landscape_screen(212, 31, 0.72)
        body += console(108, 127, 0.61)
        body += '<path d="M204 62v106" stroke="#f6c6ff" opacity=".6" stroke-dasharray="4 5"/>'
    return body + "</g>"


def write(name, title, description, height, body):
    (ROOT / f"{name}.svg").write_text(
        svg(WIDTH, height, title, description, body), encoding="utf-8"
    )


def overview_illustrated():
    height = 700
    title = "Three ways to use Kodi Lab"
    body = heading(
        title,
        "Development, production integration or both. Illustrated concepts.",
        height,
    )
    for x, name, tone, symbol, kind, lines in (
        (
            46,
            "Development Only",
            "orange",
            "box",
            "dev",
            ["Build and test add-ons and skins", "in Lab-managed Kodi."],
        ),
        (
            455,
            "Production Integration",
            "purple",
            "monitor",
            "production",
            ["Connect an existing Kodi device", "with explicit target permissions."],
        ),
        (
            864,
            "Combined Use",
            "purple",
            "layers",
            "combined",
            ["Keep development and everyday", "Kodi in separate environments."],
        ),
    ):
        body += card(x, 145, 370, 342, name, lines, tone=tone, pictogram=symbol)
        body += scene(x, 272, kind)
    body += access(520)
    body += footer(
        680,
        "Use the Web interface directly. An optional MCP client can operate with or without an AI model.",
    )
    write(
        "v02a-configurations-illustrated",
        title,
        "Three scenes show managed development, existing-device integration, and both together. The optional model path reaches only the independently chosen MCP client.",
        height,
        body,
    )


def overview_technical():
    height = 737
    title = "Three ways to use Kodi Lab"
    body = heading(
        title,
        "The same access choices apply to each configuration.",
        height,
        light=True,
    )
    body += access(light=True)
    body += access_into(282, light=True)
    body += card(
        46,
        282,
        1188,
        99,
        "Kodi Lab access and policy",
        ["Authenticated Web / API and optional MCP share site and target policy."],
        tone="orange",
        pictogram="shield",
        light=True,
    )
    for x, name, first, second, color in (
        (
            46,
            "Development Only",
            "Managed Kodi",
            "Working profile + private feed",
            "orange",
        ),
        (
            455,
            "Production Integration",
            "Site and target policy",
            "No managed runtime needed",
            "purple",
        ),
        (864, "Combined Use", "Managed Kodi", "Separate development profile", "purple"),
    ):
        body += edge(f"M{x + 185} 381V417", tone=color, light=True)
        body += frame(x, 417, 370, 141, f"{name} · Lab", tone=color, light=True)
        body += card(
            x + 13, 461, 344, 84, first, [second], tone=color, light=True, size=18
        )
    body += edge("M640 558V582", tone="purple", light=True)
    body += edge("M1234 352H1254V628H1234", tone="purple", light=True)
    for x in (455, 864):
        body += card(
            x,
            582,
            370,
            92,
            "External production Kodi",
            ["Native interface + on-device Bridge"],
            tone="purple",
            light=True,
            size=18,
        )
    body += label(
        231,
        618,
        "One active runtime per site",
        size=18,
        fill=LIGHT_ORANGE,
        anchor="middle",
    )
    body += footer(
        716,
        "External Kodi retains its own lifecycle. Pairing, verified capabilities and target grants are separate.",
        light=True,
    )
    write(
        "v02b-configurations-technical",
        title,
        "Web and optional MCP enter Lab policy. Development uses a managed runtime. Production uses a distinct external device. Combined uses both without sharing lifecycle.",
        height,
        body,
    )


def development():
    height = 841
    title = "Development Only"
    body = heading(
        title, "Build and test add-ons and skins in Lab-managed Kodi.", height
    )
    body += access()
    body += frame(46, 276, 1188, 484, "Self-hosted Kodi Lab", title_offset=235)
    body += card(
        66,
        329,
        1148,
        104,
        "Web / API and optional MCP",
        ["Site policy checks who can use the runtime, workspace and operations."],
        tone="orange",
        pictogram="shield",
    )
    body += access_into(329)
    for x in (246, 640, 1034):
        body += edge(f"M{x} 433V465", tone="orange")
    body += card(
        66,
        465,
        360,
        151,
        "Reviewed acquisition",
        [
            "Administrator approves the recipe.",
            "Lab verifies and assembles it.",
            "Prepare creates the working profile.",
        ],
        tone="orange",
        pictogram="download",
        size=18,
    )
    body += card(
        460,
        465,
        360,
        151,
        "Managed Kodi",
        [
            "One active runtime per site.",
            "One working profile per version.",
            "Snapshots require stopped Kodi.",
        ],
        tone="orange",
        pictogram="monitor",
        size=18,
    )
    body += card(
        854,
        465,
        360,
        151,
        "Private Kodi feed",
        [
            "Kodi installs approved ZIPs natively.",
            "Catalog approval for dependencies.",
            "Service activation needs consent.",
        ],
        tone="orange",
        pictogram="box",
        size=18,
    )
    body += edge("M426 531H460", tone="orange")
    body += edge("M854 565H820", tone="orange")
    body += edge("M640 616V644", tone="purple")
    body += card(
        66,
        644,
        1148,
        97,
        "View, test and review",
        [
            "Passive View, temporary input control, optional sample libraries and private evidence where supported."
        ],
        tone="purple",
        pictogram="camera",
    )
    body += footer(
        815,
        "Manual Web and native Kodi workflows work without MCP, an AI model, a model account or a subscription.",
    )
    write(
        "v03-development-only",
        title,
        "Browser and optional MCP reach Lab policy. Managed Kodi uses administrator-reviewed runtime acquisition, native private-feed installs, retained profiles, stopped snapshots and private observation.",
        height,
        body,
    )


def production():
    height = 845
    title = "Production Integration"
    body = heading(
        title,
        "Connect an existing Kodi installation under its own device authority.",
        height,
    )
    body += access()
    body += frame(46, 275, 678, 411, "Self-hosted Kodi Lab", title_offset=235)
    body += frame(804, 275, 430, 411, "External device · production", tone="purple")
    body += card(
        65,
        326,
        640,
        111,
        "Web / API and optional MCP",
        ["Sign-in or scoped client credential, plus applicable target policy."],
        tone="orange",
        pictogram="shield",
        size=18,
    )
    body += access_into(326)
    body += edge("M385 437V476", tone="orange")
    body += card(
        65,
        476,
        640,
        183,
        "Production target authority",
        [
            "Registration and verified connectivity are separate from pairing.",
            "Client and target policies, exact grants and verified support apply.",
            "Screenshot and navigation preferences default off.",
            "Playback and volume require separate one-shot approvals.",
        ],
        tone="orange",
        pictogram="profile",
        size=18,
    )
    body += card(
        822,
        326,
        393,
        108,
        "Existing Kodi",
        ["Native HTTP JSON-RPC · read-only probe"],
        tone="purple",
        pictogram="monitor",
        size=17,
    )
    body += card(
        822,
        476,
        393,
        143,
        "Narrow Bridge add-on",
        [
            "Installed and enabled on the Kodi device.",
            "OTP pairing and current verified trust.",
            "Operations depend on verified capability.",
        ],
        tone="purple",
        pictogram="link",
        size=17,
    )
    body += edge("M705 507H767V380H822", tone="purple")
    body += edge("M705 562H822", tone="purple")
    body += label(
        1018,
        650,
        "Device owner keeps lifecycle and files.",
        size=18,
        anchor="middle",
        fill=PURPLE,
    )
    body += card(
        46,
        707,
        1188,
        88,
        "External development is a separate target category",
        [
            "It needs its own policy, exact grant, bound source and workspace, and verified deploy prerequisites."
        ],
        tone="neutral",
        size=18,
    )
    body += footer(
        827,
        "Use a trusted private network. Transport confidentiality depends on the connection configuration.",
    )
    write(
        "v04-production-integration",
        title,
        "Lab policy reaches an external Kodi device over native HTTP JSON-RPC and its installed Narrow Bridge. Production authority requires separate prerequisites, grants, verified support, preferences and operation approvals. The device owner retains lifecycle.",
        height,
        body,
    )


def combined():
    height = 840
    title = "Combined Use"
    body = heading(
        title,
        "Develop in managed Kodi and connect to your existing installation independently.",
        height,
    )
    body += access()
    body += frame(46, 277, 736, 439, "Self-hosted Kodi Lab", title_offset=235)
    body += frame(857, 277, 377, 439, "External device · production", tone="purple")
    body += card(
        65,
        326,
        698,
        106,
        "Web / API and optional MCP",
        ["Authentication and site policy · separate authority for each target."],
        tone="orange",
        pictogram="shield",
        size=19,
    )
    body += access_into(326)
    body += edge("M414 432V469H236V501", tone="orange")
    body += edge("M414 469H595V501", tone="purple")
    body += card(
        65,
        501,
        343,
        191,
        "Managed Kodi",
        [
            "Reviewed runtime + retained profile",
            "Native install from private feed",
            "Workspace, snapshots and media",
            "Lab owns the runtime lifecycle",
        ],
        tone="orange",
        pictogram="box",
        size=17,
    )
    body += card(
        428,
        501,
        335,
        191,
        "Production policy",
        [
            "Registered exact target",
            "Pairing and verified capabilities",
            "Grants and operation controls",
            "Independent of managed roles",
        ],
        tone="purple",
        pictogram="shield",
        size=17,
    )
    body += card(
        872,
        326,
        347,
        109,
        "Existing Kodi",
        ["Native HTTP JSON-RPC"],
        tone="purple",
        pictogram="monitor",
        size=18,
    )
    body += card(
        872,
        502,
        347,
        119,
        "Narrow Bridge",
        ["On-device add-on · OTP pairing", "Supported, authorized operations"],
        tone="purple",
        pictogram="link",
        size=17,
    )
    body += edge("M763 543H821V381H872", tone="purple")
    body += edge("M763 587H872", tone="purple")
    body += label(
        1045,
        658,
        "Independent files and lifecycle",
        size=17,
        fill=PURPLE,
        anchor="middle",
    )
    body += label(
        1045, 684, "No automatic promotion", size=17, fill=PURPLE, anchor="middle"
    )
    body += card(
        46,
        733,
        1188,
        89,
        "External development uses its own enrollment",
        [
            "A development target has its own grant, verified Bridge capabilities, source/workspace and provenance checks."
        ],
        size=18,
    )
    write(
        "v05-combined-use",
        title,
        "One Lab site has separate managed-development and production-policy branches. External production Kodi and its Bridge are on the external device. External development uses an independent enrollment. Managed tests do not publish or promote add-ons.",
        height,
        body,
    )


def system():
    height = 1180
    title = "Kodi Lab system architecture"
    body = heading(
        title, "Access, execution, storage and external-device authority.", height
    )
    body += access()
    body += frame(
        46, 273, 1188, 629, "Lab site · application boundary", title_offset=235
    )
    body += card(
        66,
        322,
        1148,
        100,
        "Web / API and optional MCP",
        [
            "Authentication, role, target policy and operation authorization. The viewer has its own input authority."
        ],
        tone="orange",
        pictogram="shield",
        size=19,
    )
    body += access_into(322)
    body += edge("M248 422V466", tone="orange")
    body += edge("M640 422V466", tone="orange")
    body += edge("M1032 422V466", tone="purple")
    body += label(259, 449, "Unix socket", fill=ORANGE, size=16)
    body += card(
        66,
        466,
        364,
        175,
        "Restricted broker",
        [
            "Allowlisted operations",
            "Privileged Docker socket access",
            "Reviewed acquisition and lifecycle",
            "Credential Vault and alias grants",
        ],
        tone="orange",
        pictogram="vault",
        size=18,
    )
    body += card(
        458,
        466,
        364,
        175,
        "Private package paths",
        [
            "LAN repository: bootstrap / Bridge",
            "Broker-local feed: managed ZIPs",
            "Approved ZIPs and dependencies",
            "Native installation inside Kodi",
        ],
        tone="orange",
        pictogram="box",
        size=18,
    )
    body += card(
        850,
        466,
        364,
        175,
        "Viewer and capture",
        [
            "noVNC display · scoped input",
            "Screen capture and recordings",
            "Issuer-private original recordings",
            "Selected copies in Media Review",
        ],
        tone="purple",
        pictogram="camera",
        size=18,
    )
    body += edge("M248 641V691", tone="orange")
    body += edge("M640 641V691", tone="orange")
    body += edge("M1032 641V691", tone="purple")
    body += label(259, 674, "Docker Engine", fill=ORANGE, size=16)
    body += label(651, 674, "Broker-local feed", fill=ORANGE, size=16)
    body += label(1043, 674, "View / capture", fill=PURPLE, size=16)
    body += card(
        66,
        691,
        1148,
        98,
        "Managed Kodi container",
        [
            "One active runtime per site · resident Narrow Bridge and native Kodi interface · container replaceable"
        ],
        tone="orange",
        pictogram="monitor",
        size=19,
    )
    body += edge("M640 789V804", tone="orange")
    body += card(
        66,
        804,
        1148,
        82,
        "Retained site storage",
        [
            "Working profiles, stopped snapshots, source and feed artifacts, sample packs, application/Vault state and media."
        ],
        pictogram="disk",
        size=17,
    )
    body += frame(
        46, 954, 708, 167, "External Kodi devices · outside the Lab host", tone="purple"
    )
    body += card(
        64,
        1001,
        672,
        100,
        "Development or production targets",
        ["Native HTTP JSON-RPC and on-device Bridge · scoped grants"],
        tone="purple",
        pictogram="link",
        size=17,
    )
    # This route follows policy outside the host frame. It bypasses managed Kodi.
    body += edge("M66 372H27V928H680V1001", tone="purple")
    body += label(
        239, 921, "Target-scoped connection from Lab policy", size=17, fill=PURPLE
    )
    body += frame(773, 954, 461, 167, "Optional host archive", tone="purple")
    body += card(
        791,
        1001,
        425,
        107,
        "Authorized export",
        ["Recordings, screenshots and walkthroughs.", "Owner manages exported files."],
        tone="purple",
        pictogram="download",
        size=17,
    )
    body += edge("M1175 886V1001", tone="purple", optional=True)
    body += footer(
        1159,
        "Web and MCP have no direct Docker socket. Broker access carries Docker-daemon authority.",
    )
    write(
        "v06-system-architecture",
        title,
        "Web, API and optional MCP enforce policy before reaching the broker, private services or external Kodi. The Docker-capable broker owns managed lifecycle and Vault. Managed runtime, media, storage and optional archive are distinct. External devices retain their own lifecycle.",
        height,
        body,
    )


def toolkit():
    height = 851
    title = "Kodi Lab and Kodi Agent Toolkit"
    body = heading(
        title,
        "Use either project independently or connect them for development and media review.",
        height,
    )
    body += access()
    body += edge("M221 250V294", tone="orange")
    body += edge("M640 250V264H508V294", tone="purple", optional=True)
    body += card(
        46,
        294,
        567,
        307,
        "Kodi Lab",
        [
            "Self-hosted Web and authenticated MCP",
            "Managed native execution and private feed",
            "External Kodi integration and target policy",
            "Profiles, snapshots, capture and review",
        ],
        tone="orange",
        pictogram="monitor",
        size=20,
    )
    body += card(
        667,
        294,
        567,
        307,
        "Kodi Agent Toolkit",
        [
            "Standalone static validation and compatibility checks",
            "Portable skills and optional client presets",
            "Packaging and submission guidance",
            "Local media composition and review",
        ],
        tone="purple",
        pictogram="code",
        size=19,
    )
    body += scene(332, 452, "dev", 0.69)
    body += (
        '<g transform="translate(925 465)">'
        + laptop(11, 12, 1.18)
        + console(140, 73, 0.77)
        + "</g>"
    )
    body += edge("M329 601V629", tone="orange", optional=True, both=True)
    body += edge("M951 601V629", tone="purple", optional=True, both=True)
    body += card(
        46,
        629,
        1188,
        102,
        "Optional interoperability",
        [
            "Documented MCP contracts, authenticated ZIP import and CLI capture export for local composition and private review."
        ],
        tone="purple",
        pictogram="link",
        size=19,
    )
    body += card(
        46,
        750,
        1188,
        83,
        "Separate public add-on distribution",
        [
            "kcook-lab-repo independently distributes selected add-ons. The Lab private development feed serves managed testing."
        ],
        size=18,
    )
    write(
        "v07-lab-and-toolkit",
        title,
        "Lab provides managed native execution, authorization and capture. Toolkit independently provides static checks, skills, packaging and media tooling. They can integrate through documented interfaces without requiring AI. The public distribution repository is separate from the private feed.",
        height,
        body,
    )


def workflow(name, title, subtitle, steps, summary, description, *, agent=False):
    height = 1030 if agent else 846
    body = heading(title, subtitle, height)
    top = 142
    if agent:
        body += access(y=140)
        body += edge("M221 250V277", tone="orange")
        body += edge("M640 250V277", tone="purple", optional=True)
        body += card(
            46,
            277,
            1188,
            93,
            "Managed runtime authority",
            [
                "Browser observation and authenticated MCP are distinct. Agent mutation needs Trusted Managed Lab and the shared owner."
            ],
            tone="purple",
            pictogram="shield",
            size=18,
        )
        top = 405
    else:
        body += scene(49, 146, "dev", 0.97)
        body += card(
            445,
            146,
            789,
            194,
            "Work in your editor, Web browser and native Kodi",
            [
                "Edit and package add-ons in your own development environment.",
                "Use the Web interface to manage the reviewed runtime.",
                "Perform native tests in Kodi with temporary viewer input.",
            ],
            tone="orange",
            pictogram="browser",
            size=19,
        )
        body += label(69, 367, "Illustration", size=16, fill=PALE)
        top = 388
    hue = "purple" if agent else "orange"
    for index, (title_line, pictogram, lines) in enumerate(steps):
        row, col = divmod(index, 3)
        x = 46 + 409 * (col if row == 0 else 2 - col)
        y = top + row * 181
        body += card(
            x,
            y,
            370,
            147,
            f"{index + 1}  {title_line}",
            lines,
            tone=hue,
            pictogram=pictogram,
            size=17,
        )
    for path in (
        f"M416 {top + 75}H455",
        f"M825 {top + 75}H864",
        f"M1049 {top + 147}V{top + 181}",
        f"M864 {top + 256}H825",
        f"M455 {top + 256}H416",
    ):
        body += edge(path, tone=hue)
    if agent:
        body += card(
            46,
            765,
            1188,
            193,
            "Human review and closeout",
            [
                "Use passive View while the agent owns the runtime. Take Control reserves input temporarily.",
                "Original recordings stay with their issuing credential. Share selected copies through Media Review.",
                "Save or load snapshots only while stopped with compatible inputs and task authority.",
                "Accept the evidence or request a revision in the private review workflow.",
            ],
            tone="orange",
            pictogram="camera",
            size=19,
        )
    body += footer(height - 23, summary)
    write(name, title, description, height, body)


def manual():
    workflow(
        "v08-manual-development",
        "Manual development workflow",
        "A person works in Web and native Kodi. No MCP client or AI is required.",
        (
            (
                "Acquire and prepare",
                "download",
                [
                    "In Kodi Runtimes, approve a recipe.",
                    "In Managed Kodi, use Prepare profile.",
                    "Then Start the prepared runtime.",
                ],
            ),
            (
                "Install in Kodi",
                "box",
                [
                    "Use an approved reachable repository.",
                    "Kodi resolves approved dependencies.",
                    "Consent before activating service code.",
                ],
            ),
            (
                "Test in Kodi",
                "monitor",
                [
                    "Open View. Use Take Control for input.",
                    "Run the add-on in native Kodi.",
                    "Release Control when finished.",
                ],
            ),
            (
                "Edit and iterate",
                "code",
                [
                    "Edit and package outside Lab.",
                    "Update through the native package",
                    "path for your approved repository.",
                ],
            ),
            (
                "Review results",
                "camera",
                [
                    "Observe playback or behavior.",
                    "Capture privately where supported.",
                    "Review before exporting or sharing.",
                ],
            ),
            (
                "Stop or recover",
                "stop",
                [
                    "Stop to preserve the profile.",
                    "Save or load a compatible snapshot",
                    "while stopped, then repeat if needed.",
                ],
            ),
        ),
        "The Web runtime controls handle lifecycle. Native Kodi handles install and test.",
        "Acquire a reviewed runtime, Prepare profile and Start from Web. Install from an approved repository and test with native Kodi. Edit and package independently, review evidence privately, then Stop for snapshot or repetition.",
    )


def agent_workflow():
    workflow(
        "v09-agent-assisted-development",
        "Agent-assisted development workflow",
        "Use your own authenticated MCP client. A model is optional and belongs to the client.",
        (
            (
                "Define the task",
                "profile",
                [
                    "Choose a target and authorize the task.",
                    "Administrator approves acquisition",
                    "and issues a scoped credential.",
                ],
            ),
            (
                "Acquire and prepare",
                "download",
                [
                    "Release any existing human ownership.",
                    "Agent acquires, prepares if needed",
                    "and starts the reviewed runtime.",
                ],
            ),
            (
                "Install natively",
                "box",
                [
                    "Admit exact ZIP → native private feed.",
                    "Approve required dependency bytes.",
                    "Consent before service activation.",
                ],
            ),
            (
                "Edit and deploy",
                "code",
                [
                    "Edit the bound private workspace.",
                    "Stop. Deploy to the installed baseline",
                    "with matching provenance and review.",
                ],
            ),
            (
                "Start and verify",
                "monitor",
                [
                    "Start and run the changed add-on.",
                    "Inspect native logs, UI or capture.",
                    "Submit selected private evidence.",
                ],
            ),
            (
                "Stop and release",
                "stop",
                [
                    "Stop to retain the working profile.",
                    "Release managed ownership.",
                    "Return evidence for owner review.",
                ],
            ),
        ),
        "Native install and execution happen in Kodi. Source deployment is a separate stopped-profile operation.",
        "An authorized MCP client acquires the managed owner, prepares and starts Kodi, installs an exact ZIP natively and obtains applicable approvals. It edits and deploys with Kodi stopped, restarts, verifies, submits selected evidence and releases ownership after Stop.",
        agent=True,
    )


def trust():
    height = 933
    title = "Authorization and trust boundaries"
    body = heading(
        title, "Independent checks govern access, target actions and sharing.", height
    )
    body += access()
    body += frame(46, 273, 1188, 357, "Kodi Lab policy and services", title_offset=235)
    body += card(
        65,
        322,
        1150,
        101,
        "Authentication and scoped authority",
        [
            "Web login and session or scoped MCP bearer credential · enforced roles, target grants and operation checks"
        ],
        tone="orange",
        pictogram="shield",
        size=19,
    )
    body += access_into(322)
    for x in (246, 640, 1034):
        body += edge(f"M{x} 423V459", tone="orange")
    for x, headline, pictogram, lines in (
        (
            65,
            "Credential Vault",
            "vault",
            [
                "Optional encrypted storage.",
                "Approved alias and destination.",
                "Profile settings may be readable.",
            ],
        ),
        (
            459,
            "Network boundaries",
            "tree",
            [
                "Web/MCP local by default.",
                "Private configured LAN access.",
                "Managed outbound access off",
                "by default. Apply at Stop/Start.",
            ],
        ),
        (
            853,
            "Private media",
            "camera",
            [
                "Original recordings are issuer-bound.",
                "Submit selected review copies.",
                "Authorized users or clients can",
                "retrieve and export allowed files.",
            ],
        ),
    ):
        body += card(
            x,
            459,
            362,
            153,
            headline,
            lines,
            tone="neutral",
            pictogram=pictogram,
            size=17,
        )
    # The two authority examples branch from policy, outside the service cards.
    body += edge("M65 373H30V646H299V662", tone="orange")
    body += edge("M1215 373H1250V646H946V662", tone="purple")
    body += card(
        46,
        662,
        565,
        158,
        "Managed development authority",
        [
            "Managed role and shared owner; viewer input is separate.",
            "Reviewed installs, dependency approvals and service consent.",
            "Allowlisted broker operations; privileged Docker socket.",
        ],
        tone="orange",
        pictogram="box",
        size=17,
    )
    body += card(
        669,
        662,
        565,
        158,
        "External target authority",
        [
            "Development requires source/workspace and deploy checks.",
            "Production uses exact grants and verified device support.",
            "Screenshot/navigation opt-ins; playback/volume approvals.",
        ],
        tone="purple",
        pictogram="monitor",
        size=17,
    )
    body += label(
        640,
        857,
        "Exports leave Lab access controls. External clients can send retrieved data to their own model.",
        size=19,
        fill=PALE,
        anchor="middle",
    )
    body += footer(
        908,
        "HTTP may expose traffic. Network controls reduce access. The privileged broker is a trust boundary.",
    )
    write(
        "v10-authorization-and-trust",
        title,
        "Web sessions and scoped MCP credentials lead to separate roles, grants and operation checks. The Vault, network controls and private captures have limited authority. Managed and external access are distinct. Export and external client use can move data beyond Lab.",
        height,
        body,
    )


def lifecycle():
    height = 1040
    title = "Managed Kodi runtime and profile lifecycle"
    body = heading(
        title,
        "Reviewed Linux amd64 runtimes · one active managed runtime per Lab site.",
        height,
    )
    for index, (name, pictogram, details, tone) in enumerate(
        (
            (
                "Omega 21.3",
                "monitor",
                ["Reviewed Linux runtime", "Native screenshots"],
                "orange",
            ),
            (
                "Nexus 20.5",
                "monitor",
                ["Reviewed Linux runtime", "Native screenshots"],
                "neutral",
            ),
            (
                "Matrix 19.5",
                "monitor",
                ["Legacy Linux runtime", "Native WSL2 open"],
                "neutral",
            ),
            (
                "Piers 22.0 RC2",
                "monitor",
                [
                    "Development preview",
                    "Exact recipe approval",
                    "Native screenshot limit",
                ],
                "purple",
            ),
        )
    ):
        body += card(
            46 + index * 304,
            147,
            276,
            140,
            name,
            details,
            tone=tone,
            pictogram=pictogram,
            size=18,
        )
    body += label(
        54,
        327,
        "Ubuntu 24.04 amd64 is the reference Lab host. Windows 11 / WSL2 Linux-container coverage is limited.",
        size=18,
        fill=PALE,
    )
    body += frame(46, 359, 1188, 358, "Runtime and retained working profile")
    for index, (name, symbol, details) in enumerate(
        (
            ("Acquire", "download", ["Approve recipe.", "Verify and assemble."]),
            ("Prepare", "layers", ["Create per-version", "working profile."]),
            (
                "Start and test",
                "monitor",
                ["Native install / test.", "View or Take Control."],
            ),
            (
                "Stop and retain",
                "stop",
                ["Keep working profile.", "Release owner at end."],
            ),
        )
    ):
        x = 63 + index * 293
        body += card(
            x, 415, 270, 128, name, details, tone="orange", pictogram=symbol, size=18
        )
        if index < 3:
            body += edge(f"M{x + 270} 476H{x + 293}", tone="orange")
    body += edge("M1077 543V583", tone="purple")
    body += card(
        63,
        583,
        1154,
        111,
        "Snapshot Save / Snapshot Load · only while stopped",
        [
            "Load replaces the working profile. Retain the compatible reviewed image and referenced sample pack."
        ],
        tone="purple",
        pictogram="disk",
        size=20,
    )
    for x, word, glyph, lines in (
        (
            46,
            "Retained profiles",
            "layers",
            [
                "One working profile per version.",
                "Containers are replaceable within",
                "reviewed image/profile compatibility.",
            ],
        ),
        (
            455,
            "Sample libraries",
            "box",
            [
                "Optional reviewed/imported media.",
                "Select on the stopped profile;",
                "scan natively after Start.",
            ],
        ),
        (
            864,
            "Media and review",
            "camera",
            [
                "Capture and review are separate",
                "from profile snapshots. Export",
                "only when authorized.",
            ],
        ),
    ):
        body += card(
            x, 748, 370, 151, word, lines, tone="purple", pictogram=glyph, size=18
        )
    body += label(
        640,
        939,
        "Piers supports viewing and navigation. Reviewed X11/GLES native screenshots may return no pixels.",
        size=18,
        fill=PALE,
        anchor="middle",
    )
    body += label(
        640,
        970,
        "Matrix legacy builds contain dated embedded FFmpeg. Use trusted media and reviewed add-ons.",
        size=18,
        fill=PALE,
        anchor="middle",
    )
    body += footer(
        1018,
        "Stop the active runtime before switching. Temporary input control is separate from runtime ownership.",
    )
    write(
        "v11-managed-runtime-lifecycle",
        title,
        "Four reviewed Linux runtime labels appear. Approve acquisition, Prepare one working profile per version, Start one runtime at a time, and Stop to retain the profile. Compatible snapshots can be saved or loaded only while stopped. Sample packs and media have independent storage.",
        height,
        body,
    )


def main():
    for build in (
        overview_illustrated,
        overview_technical,
        development,
        production,
        combined,
        system,
        toolkit,
        manual,
        agent_workflow,
        trust,
        lifecycle,
    ):
        build()


if __name__ == "__main__":
    main()
