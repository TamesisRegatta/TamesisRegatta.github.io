"""Custom macros for mkdocs-macros (auto-loaded by the plugin).

Personal contact details are never stored in the repository, and never
reach the live site. Their only source is contacts.local.yml at the
repository root (git-ignored; see contacts.local.example.yml), for building
full versions of the documents on your own machine. Values from it are
rendered lightly obfuscated: reversed and base64-encoded into a data
attribute, and decoded in the browser by docs/assets/contacts.js.
Without a value, a "[withheld]" placeholder is rendered instead, and the event
plan carries a "Public version: contact details removed" notice
(redaction_notice()) unless every key in contacts.local.example.yml has a
value. CI never has the file, so the live site is always the public version.

The generic mailbox (regatta@linacre.ox.ac.uk) is intentionally NOT
obfuscated: it lives in event.yml and is rendered as a normal mailto: link.
"""

import base64
import html
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

# Local contact details for building with real numbers on your own machine.
# Git-ignored, never committed; see contacts.local.example.yml.
_LOCAL_CONTACTS = Path(__file__).parent / "contacts.local.yml"

# The example file is the canonical list of contact keys: a build counts as
# complete (no redaction notice) only when every key in it has a value, and
# pages may only use keys listed in it.
_CONTACT_KEYS = {
    kind: set(keys or {})
    for kind, keys in (yaml.safe_load(
        (Path(__file__).parent / "contacts.local.example.yml").read_text(encoding="utf-8")
    ) or {}).items()
}


def _load_local_contacts() -> dict:
    if not _LOCAL_CONTACTS.exists():
        return {}
    data = yaml.safe_load(_LOCAL_CONTACTS.read_text(encoding="utf-8")) or {}
    # Keys as in the macros: phone: {fergus_cooper: ...}, email: {...}
    return {kind: {k: str(v) for k, v in (data.get(kind) or {}).items() if v}
            for kind in ("phone", "email")}


_local_contacts = _load_local_contacts()


def _obfuscate(value: str) -> str:
    encoded = base64.b64encode(value[::-1].encode()).decode()
    return f'<span class="tr-contact" data-c="{encoded}">[enable JavaScript to view]</span>'


def _value(prefix: str, key: str) -> str:
    """A contact detail from contacts.local.yml; empty if it has none."""
    return _local_contacts.get(prefix.lower(), {}).get(key, "").strip()


def _contact(prefix: str, key: str, placeholder: str) -> str:
    if key not in _CONTACT_KEYS.get(prefix.lower(), set()):
        raise ValueError(f"{prefix.lower()}('{key}') is not listed in contacts.local.example.yml")
    value = _value(prefix, key)
    if not value:
        return f'<em class="tr-withheld">[{placeholder} withheld]</em>'
    return _obfuscate(value)


def _contacts_complete() -> bool:
    """True when every contact key has a value, i.e. nothing is withheld."""
    return all(_value(kind.upper(), key) for kind, keys in _CONTACT_KEYS.items() for key in keys)


_UK = ZoneInfo("Europe/London")


def _uk_start(d: date) -> str:
    """When d begins, in UK time, as ISO 8601: a datetime as it is, a date
    at the start of that day."""
    if not isinstance(d, datetime):
        d = datetime.combine(d, time())
    return d.replace(tzinfo=_UK).isoformat()


def _uk_end(d: date) -> str:
    """When d is over, in UK time, as ISO 8601: a datetime as it is, a date
    at the end of that day."""
    if not isinstance(d, datetime):
        d = datetime.combine(d + timedelta(days=1), time())
    return d.replace(tzinfo=_UK).isoformat()


def _ukdate(d: date) -> str:
    """Render a date compactly: 'Wed 25 Nov 2026'."""
    return f"{d:%a} {d.day} {d:%b} {d.year}"


_RISK_LEVEL_LABELS = {
    "low": "Low",
    "moderate": "Moderate",
    "substantial": "Substantial",
    "intolerable": "Intolerable",
}


# The events and races shown for each year on the History page, with the
# places each race decides.
_HISTORY_EVENTS = (("women", "Women's"), ("men", "Men's"))
_HISTORY_RACES = (
    ("final", "Final", ("1st", "2nd")),
    ("small_final", "Small final", ("3rd", "4th")),
)

# The blade drawings and badges, and the colours a drawing uses: every fill or
# stroke colour between its "Design" and "Finish" comments (see clubs.yml).
_BLADES_DIR = ("assets", "img", "blades")
_DESIGN = re.compile(r"<!-- Design.*?(?=<!-- Finish)", re.S)
_DESIGN_COLOUR = re.compile(r'(?:fill|stroke)="(#[0-9A-Fa-f]{6})"')

# Where each variant's details came from, as clubs.yml's status gives it: the
# label on its card on the Blade Colours page, and the label's icon.
_BLADE_STATUS = {
    "confirmed": ("Confirmed with the club", "material/check-decagram"),
    "legacy": ("From the OURCs chart (2024)", "material/history"),
}


def _material_icon(name: str) -> str:
    """One of the icons bundled with Material for MkDocs, as inline SVG
    hidden from screen readers (the link it sits in says what it is). The
    same files the header's {% include ".icons/..." %} links use."""
    import material

    path = Path(material.__file__).parent / "templates" / ".icons" / f"{name}.svg"
    return path.read_text(encoding="utf-8").replace("<svg ", '<svg aria-hidden="true" focusable="false" ', 1)


def define_env(env):
    dates = env.variables["dates"]
    dates["year"] = dates["regatta_start"].year

    risk_matrix = env.variables["risk_matrix"]
    probabilities = sorted(risk_matrix["probability"])
    severities = sorted(risk_matrix["severity"])
    for s in severities:
        missing = [p for p in probabilities if p not in risk_matrix["levels"].get(s, {})]
        if missing:
            raise ValueError(f"risk_matrix.yml: severity {s} is missing probabilities {missing}")
        for p in probabilities:
            level = risk_matrix["levels"][s][p]
            if level not in _RISK_LEVEL_LABELS:
                raise ValueError(f"risk_matrix.yml: unknown level {level!r} at severity {s}, probability {p}")

    @env.filter
    def ukdate(d) -> str:
        return _ukdate(d)

    @env.filter
    def ukdatetime(d) -> str:
        """'Wed 11 Nov 2026, 04:00': always 24-hour clock."""
        return f"{_ukdate(d)}, {d:%H:%M}"

    @env.macro
    def daterange(start: date, end: date) -> str:
        """'Wed 25 – Sat 28 Nov 2026', eliding the month and year when
        shared."""
        if (start.year, start.month) == (end.year, end.month):
            return f"{start:%a} {start.day} – {end:%a} {end.day} {end:%b} {end.year}"
        return f"{_ukdate(start)} – {_ukdate(end)}"

    @env.macro
    def when(start: date, end: date = None, about: bool = False) -> str:
        """A key date, as text in a <time> element carrying when it starts
        and when it is over, so docs/assets/key-dates.js can mark it as past,
        on now or next by the visitor's clock, without rebuilding the site.
        about=True words a time as approximate: 'Sat 28 Nov 2026, about
        15:00'."""
        if end is not None:
            text = daterange(start, end)
        elif isinstance(start, datetime):
            text = f"{_ukdate(start)}, {'about ' if about else ''}{start:%H:%M}"
        else:
            text = _ukdate(start)
        # An approximate time is only over at the end of its day.
        until = _uk_end(end or (start.date() if about else start))
        return (
            f'<time datetime="{_uk_start(start)}" data-from="{_uk_start(start)}"'
            f' data-until="{until}">{text}</time>'
        )

    @env.macro
    def phone(key: str) -> str:
        """An organisation's public number from public_phones in event.yml,
        shown as it is; otherwise a number from contacts.local.yml,
        obfuscated, or withheld."""
        public = env.variables.get("public_phones") or {}
        if key in public:
            return html.escape(str(public[key]))
        return _contact("PHONE", key, "number")

    @env.macro
    def redaction_notice() -> str:
        """A prominent notice that this is the public version without contact
        details. Empty when every contact detail is available (e.g. a local
        build with a complete contacts.local.yml), so full versions don't
        carry it."""
        if _contacts_complete():
            return ""
        return (
            '!!! warning "Public version: contact details removed"\n'
            "    This public version of the plan does not include contact details.\n"
            "    The full version, with all contact details, is sent directly to\n"
            "    event officials and others who need it.\n"
        )

    @env.macro
    def email(key: str) -> str:
        """A personal email address from contacts.local.yml, obfuscated, or
        withheld."""
        return _contact("EMAIL", key, "email")

    @env.macro
    def risk(severity: int, probability: str) -> str:
        """A colour-coded 'Level of Risk' badge, derived from severity and
        probability via risk_matrix.yml; never pass a level in directly, so
        it can't disagree with the severity/probability that produced it."""
        probability = probability.upper()
        try:
            level = risk_matrix["levels"][severity][probability]
        except KeyError:
            raise ValueError(
                f"risk(): no matrix entry for severity={severity!r}, probability={probability!r}"
            )
        label = _RISK_LEVEL_LABELS[level]
        return (
            f'<span class="risk-badge risk-{level}">{label}</span>'
            f'<span class="risk-meta"> (severity {severity}, probability {probability})</span>'
        )

    @env.macro
    def risk_matrix_table() -> str:
        """The full severity x probability matrix, rendered from
        risk_matrix.yml so the legend can never drift from what risk()
        actually looks up."""
        # The corner cell heads nothing, so it is a plain cell, not a header.
        rows = ['<tr><td></td>']
        for p in probabilities:
            rows.append(f"<th>{p}</th>")
        rows.append("</tr>")
        for s in reversed(severities):
            rows.append(f"<tr><th>{s}</th>")
            for p in probabilities:
                level = risk_matrix["levels"][s][p]
                rows.append(f'<td class="risk-{level}">{_RISK_LEVEL_LABELS[level]}</td>')
            rows.append("</tr>")
        # The wrapper lets the table scroll on its own on a narrow screen,
        # rather than the whole page scrolling sideways (extra.css).
        return f'<div class="risk-matrix-wrap"><table class="risk-matrix">{"".join(rows)}</table></div>'

    clubs = env.variables["clubs"]
    club_codes = {club["name"]: code for code, club in clubs.items()}

    def club_code(crew, where: str) -> str:
        """The OURCs code of a crew's club in history.yml, where the crew is
        named by its club's name in clubs.yml, optionally followed by a crew
        letter ("Magdalen A")."""
        name = str(crew)
        code = club_codes.get(name) or club_codes.get(name.rsplit(" ", 1)[0])
        if code is None:
            raise ValueError(f"history.yml: {where}: no club named {name!r} in clubs.yml")
        return code

    def drawing_colours(stem: str, where: str) -> list:
        """The colours a blade drawing or badge uses in its design, in the
        order they are drawn, so the field colour usually comes first."""
        path = Path(env.conf["docs_dir"], *_BLADES_DIR, f"{stem}.svg")
        if not path.is_file():
            raise ValueError(f"clubs.yml: {where}: no drawing {path}")
        design = _DESIGN.search(path.read_text(encoding="utf-8"))
        if design is None:
            raise ValueError(f"{path}: no <!-- Design --> and <!-- Finish --> comments")
        return list(dict.fromkeys(c.upper() for c in _DESIGN_COLOUR.findall(design.group(0))))

    def variant_stems(code: str, variant: dict) -> list:
        """A variant's badge, then its blade drawing if it has one."""
        return [variant.get("badge", code)] + ([variant["blade"]] if variant.get("blade") else [])

    def check_clubs() -> None:
        """Fails the build on a mistake in clubs.yml: a missing field or file,
        a malformed value, or a colour that a drawing uses but the club
        doesn't list, or that the club lists but nothing uses."""
        for code, club in clubs.items():
            for key in ("name", "colours", "variants"):
                if not club.get(key):
                    raise ValueError(f"clubs.yml: {code} has no {key}")
            listed = {}
            for colour in club["colours"]:
                svg = str(colour.get("svg", "")).upper()
                if not colour.get("name") or not re.fullmatch(r"#[0-9A-F]{6}", svg):
                    raise ValueError(f"clubs.yml: {code}: each colour needs a name and an svg value like #002147")
                if svg in listed:
                    raise ValueError(f"clubs.yml: {code}: {svg} is listed twice")
                if ("ral" in colour) != ("ral_url" in colour):
                    raise ValueError(f"clubs.yml: {code} {colour['name']}: ral and ral_url go together")
                if "ral" in colour and not re.fullmatch(r"\d{4}", str(colour["ral"])):
                    raise ValueError(f"clubs.yml: {code} {colour['name']}: ral must be four digits, quoted")
                if "ral_url" in colour and not str(colour["ral_url"]).startswith("https://www.ral-farben.de/"):
                    raise ValueError(f"clubs.yml: {code} {colour['name']}: ral_url must be RAL's page for it")
                listed[svg] = colour
            variants = club["variants"]
            if len(variants) > 1 and not all(v.get("label") for v in variants):
                raise ValueError(f"clubs.yml: {code}: with more than one variant, each needs a label")
            histories = [v["history"] for v in variants if "history" in v]
            if any(h not in ("men", "women") for h in histories) or len(set(histories)) < len(histories):
                raise ValueError(f"clubs.yml: {code}: history must be men or women, once each")
            drawings = []
            for v in variants:
                where = f"{code} {v.get('label', '')}".strip()
                if not v.get("design"):
                    raise ValueError(f"clubs.yml: {where} has no design")
                if v.get("status") not in _BLADE_STATUS:
                    raise ValueError(f"clubs.yml: {where}: status must be one of {', '.join(_BLADE_STATUS)}")
                if "confirmed" in v and (v["status"] != "confirmed" or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(v["confirmed"]))):
                    raise ValueError(f'clubs.yml: {where}: confirmed is a month, "YYYY-MM", with status confirmed')
                drawings += [(stem, where) for stem in variant_stems(code, v)]
            if club.get("combined"):
                if len(variants) < 2:
                    raise ValueError(f"clubs.yml: {code}: a combined badge needs more than one variant")
                drawings.append((club["combined"], f"{code} combined"))
            used = set()
            for stem, where in drawings:
                colours = drawing_colours(stem, where)
                unlisted = [c for c in colours if c not in listed]
                if unlisted:
                    raise ValueError(f"clubs.yml: {where}: {stem}.svg uses {', '.join(unlisted)}, not in {code}'s colours")
                used.update(colours)
            unused = [c["name"] for svg, c in listed.items() if svg not in used]
            if unused:
                raise ValueError(f"clubs.yml: {code}: {', '.join(unused)} not used in any drawing")

    check_clubs()

    def history_badge(code: str, event: str) -> str:
        """The badge for a club's crews in an event on the History page: its
        variant for that event, or its only variant."""
        variants = clubs[code]["variants"]
        for v in variants:
            if v.get("history") == event:
                return v.get("badge", code)
        if len(variants) == 1:
            return variants[0].get("badge", code)
        raise ValueError(f"clubs.yml: {code} has no variant with history: {event}")

    def club_badge(code: str) -> str:
        """The badge for a club's crews counted together, men's and women's:
        its combined badge, or its only variant's."""
        club = clubs[code]
        if club.get("combined"):
            return club["combined"]
        if len(club["variants"]) == 1:
            return club["variants"][0].get("badge", code)
        raise ValueError(f"clubs.yml: {code} has more than one variant, so needs a combined badge")

    def blade_img(stem: str) -> str:
        """A blade badge beside a club's name: decorative (empty alt), as the
        name follows it in text."""
        return f'<img class="tr-blade" src="/assets/img/blades/{stem}.svg" alt="" width="64" height="32">'

    @env.macro
    def history_results() -> str:
        """Past regattas from history.yml, newest first. Each year is a
        Markdown heading, so it is in the page's table of contents, followed
        by why it was cancelled, or by each event's final and small final,
        with a link to the final's video if it has one."""
        youtube = _material_icon("fontawesome/brands/youtube")

        def blade(year, crew, event):
            """The crew's club's blade badge for the event."""
            return blade_img(history_badge(club_code(crew, f"{year} {event}"), event))

        out = []
        for year in env.variables["history"]["years"]:
            out.append(f"## {year['year']}\n")
            status = year.get("status")
            if status == "cancelled":
                note = html.escape(str(year.get("note") or ""))
                out.append(f'<p class="tr-history-cancelled">Cancelled{": " + note if note else ""}.</p>\n')
                continue
            if status != "raced":
                raise ValueError(f"history.yml: {year['year']} has unknown status {status!r}")
            events = []
            for key, label in _HISTORY_EVENTS:
                event = year.get(key) or {}
                rows = []
                for race, race_label, places in _HISTORY_RACES:
                    crews = event.get(race) or []
                    if crews and len(crews) != 2:
                        raise ValueError(f"history.yml: {year['year']} {key} {race} needs two crews")
                    video = event.get(f"{race}_video")
                    link = ""
                    if video:
                        if not str(video).startswith("https://www.youtube.com/watch?v="):
                            raise ValueError(f"history.yml: {year['year']} {key} {race}_video is not a YouTube link")
                        # The visible text starts the link's name, so speech
                        # input users can say what they see.
                        link = (
                            f'<a class="tr-history-video" href="{html.escape(str(video))}" target="_blank" rel="noopener">'
                            f"{youtube}Watch on YouTube"
                            f'<span class="tr-visually-hidden">: the {year["year"]} {label.lower()} '
                            f"{race_label.lower()}, in a new tab</span></a>"
                        )
                    rows.append(f'<tbody><tr><th scope="rowgroup" colspan="2">{race_label}{link}</th></tr>')
                    if crews:
                        for place, crew in zip(places, crews):
                            rows.append(
                                f'<tr class="tr-place-{place}"><td>{place}</td>'
                                f'<td><span class="tr-crew">{blade(year["year"], crew, key)}'
                                f"{html.escape(str(crew))}</span></td></tr>"
                            )
                    else:
                        rows.append('<tr><td colspan="2" class="tr-history-tbc">Results to follow</td></tr>')
                    rows.append("</tbody>")
                events.append(
                    f'<div class="tr-history-event"><h3>{label}</h3>'
                    f'<table class="tr-history-results"><thead><tr><th scope="col">Place</th>'
                    f'<th scope="col">Crew</th></tr></thead>{"".join(rows)}</table></div>'
                )
            out.append(f'<div class="tr-history-year">{"".join(events)}</div>\n')
        return "\n".join(out)

    @env.macro
    def history_table() -> str:
        """Every club's places over the years raced in history.yml, men's and
        women's crews together, ranked like an Olympic medal table: by the
        number of 1st places, then 2nd, 3rd and 4th. Clubs level on all four
        share a rank, shown as "=2", and are listed by name. A club whose men's
        and women's blades differ shows its combined badge."""
        places = [place for _, _, race_places in _HISTORY_RACES for place in race_places]
        tallies = {}
        for year in env.variables["history"]["years"]:
            if year.get("status") != "raced":
                continue
            for event, _ in _HISTORY_EVENTS:
                for race, _, race_places in _HISTORY_RACES:
                    crews = (year.get(event) or {}).get(race) or []
                    for place, crew in zip(race_places, crews):
                        code = club_code(crew, f"{year['year']} {event}")
                        tallies.setdefault(code, [0] * len(places))[places.index(place)] += 1
        if not tallies:
            return ""

        # Lists compare item by item, so more 1st places always wins, then
        # more 2nd places, and so on.
        ranked = sorted(tallies.items(), key=lambda t: ([-n for n in t[1]], clubs[t[0]]["name"].casefold()))
        rows = []
        for code, tally in ranked:
            rank = 1 + sum(other > tally for other in tallies.values())
            joint = sum(other == tally for other in tallies.values()) > 1
            shown = f'<span aria-hidden="true">=</span><span class="tr-visually-hidden">joint </span>{rank}' if joint else str(rank)
            badges = blade_img(club_badge(code))
            counts = "".join(f'<td class="tr-zero">{n}</td>' if n == 0 else f"<td>{n}</td>" for n in tally)
            rows.append(
                f'<tr><td>{shown}</td><th scope="row"><span class="tr-club"><span class="tr-badges">{badges}</span>'
                f'{html.escape(clubs[code]["name"])}</span></th>{counts}</tr>'
            )
        heads = "".join(f'<th scope="col" class="tr-place-{place}">{place}</th>' for place in places)
        # The wrapper lets the table scroll on its own on a narrow screen,
        # rather than the whole page scrolling sideways (extra.css).
        return (
            '<div class="tr-league-wrap"><table class="tr-league"><thead><tr><th scope="col">Rank</th>'
            f'<th scope="col">Club</th>{heads}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
        )

    @env.macro
    def blade_colours() -> str:
        """Every club in clubs.yml, in order of name, for the Blade Colours
        page. Each club is a Markdown heading, so it is in the page's table of
        contents, followed by its OURCs code and a card for each variant: its
        label (raw HTML, so not in the contents) and where its details came
        from; its badge and, once drawn, its blade drawing, each linking to its
        SVG file, with the design as alt text; and the colours it uses (the
        field colour, drawn first, then the rest in the club's order), each
        with its name, any RAL code (linking to RAL's page)
        and note, and its value in the drawings. A club with a combined badge
        ends with a card for it, saying what it is for."""
        icons = {status: _material_icon(icon) for status, (_, icon) in _BLADE_STATUS.items()}

        def picture(stem: str, alt: str, cls: str = "") -> str:
            src = f"/assets/img/blades/{stem}.svg"
            size = 'width="200" height="100"' if not cls else ""
            return f'<a{cls} href="{src}"><img src="{src}" alt="{html.escape(alt)}" {size}></a>'

        out = []
        for code, club in sorted(clubs.items(), key=lambda c: c[1]["name"].casefold()):
            name = club["name"]
            listed = {str(c["svg"]).upper(): c for c in club["colours"]}
            cards = []
            for v in club["variants"]:
                label = v.get("label")
                whose = f"{name} {label[0].lower()}{label[1:]}" if label else name
                text, _ = _BLADE_STATUS[v["status"]]
                if v.get("confirmed"):
                    year, month = (int(n) for n in str(v["confirmed"]).split("-"))
                    text += f", {date(year, month, 1):%B %Y}"
                head = (f"<h3>{html.escape(label)}</h3>" if label else "") + (
                    f'<span class="tr-status tr-status-{v["status"]}">{icons[v["status"]]}{text}</span>'
                )
                pics = picture(v.get("badge", code), f"{whose} blade badge: {v['design']}")
                if v.get("blade"):
                    pics += picture(v["blade"], f"{whose} blade: {v['design']}", ' class="tr-blade-drawing"')
                # The field colour (drawn first), then the rest in the club's order.
                drawn = list(dict.fromkeys(c for stem in variant_stems(code, v) for c in drawing_colours(stem, code)))
                used = drawn[:1] + [svg for svg in listed if svg in drawn[1:]]
                rows = []
                for svg in used:
                    colour = listed[svg]
                    cell = f'<span class="tr-swatch" style="background: {svg}"></span>{html.escape(str(colour["name"]))}'
                    if "ral" in colour:
                        cell += (
                            f'<a class="tr-ral" href="{html.escape(str(colour["ral_url"]))}" target="_blank" rel="noopener">'
                            f'RAL {colour["ral"]}<span class="tr-visually-hidden">, on RAL\'s website, in a new tab</span></a>'
                        )
                    if colour.get("note"):
                        cell += f'<span class="tr-colour-note">{html.escape(str(colour["note"]))}</span>'
                    rows.append(f"<tr><td>{cell}</td><td><code>{svg}</code></td></tr>")
                cards.append(
                    f'<div class="tr-variant"><div class="tr-variant-head">{head}</div>'
                    f'<div class="tr-variant-pics">{pics}</div>'
                    '<table class="tr-colours"><thead><tr><th scope="col">Colour</th><th scope="col">Drawn as</th></tr></thead>'
                    f'<tbody>{"".join(rows)}</tbody></table></div>'
                )
            if club.get("combined"):
                note = (
                    "The women's badge above the men's, used only on this website, where men's and women's crews"
                    " are counted together, as in the History page's league table."
                )
                alt = f"{name} women's and men's blade badges, the women's above"
                cards.append(
                    '<div class="tr-variant"><div class="tr-variant-head"><h3>Combined</h3></div>'
                    f'<div class="tr-variant-pics">{picture(club["combined"], alt)}'
                    f'<p class="tr-combined-note">{note}</p></div></div>'
                )
            out.append(f"## {name}\n\n`{code}`\n\n" f'<div class="tr-club-cards">{"".join(cards)}</div>\n')
        return "\n".join(out)
