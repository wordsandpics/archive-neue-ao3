#!/usr/bin/env python3
"""Build the AO3 skins from archive-neue-skin.template.css. Run:  python3 build-skin.py
Add --icons to redraw the stat icon images in ../icons/ (only after changing an icon or a muted colour; needs Brave).
Change colours here, never in the generated files.

Outputs (AO3 takes the width / dark-mode condition from the skin's "Media" setting, not from @media in the CSS)
  Public, committed (each is complete on its own; create ONE skin, with Media 42em for phones or 62em for tablets too):
    archive-neue-skin-light.css
    archive-neue-skin-dark.css
    archive-neue-skin-slate.css     (dark blue-grey)
    archive-neue-skin-paper.css     (warm beige, dark taupe text)
    archive-neue-skin-contrast.css  (light, with black text and darker greys and lines)
  Private, NOT committed (git-ignored; the maintainer's own two-skin setup with a parent skin):
    private/archive-neue-skin-phone.css       Light base.
    private/archive-neue-skin-phone-dark.css  Colour overrides only; its parent skin is the light base."""
import re
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

HERE = Path(__file__).parent
PHONE_WIDTH = "42em"          # AO3's own "narrow" breakpoint

THEMES = {
    "light": dict(bg="#ffffff", bg2="#f6f6f4", ink="#17171a", muted="#6b6b73", soft="#525258",
                  line="#e6e6e8", line2="#cfcfd4", btn="#a9a9b2", link="#2f54eb"),
    "dark":  dict(bg="#111113", bg2="#19191c", ink="#e9e9ea", muted="#9b9ba3",
                  line="#303036", line2="#4b4b53", btn="#4b4b53", link="#8da4f5"),
    "slate": dict(bg="#272e3d", bg2="#2f3748", ink="#e6e9ef", muted="#aeb6c6",
                  line="#3a4357", line2="#4b556b", btn="#4b556b", link="#8da4f5"),
    "paper": dict(bg="#f7f0e8", bg2="#ede3d3", ink="#2b2622", muted="#6b6054", soft="#584f45",
                  line="#ddd0bb", line2="#c9b99d", btn="#a9987b", link="#2f54eb"),
}

# High contrast: e-ink screens wash out light greys, and some people simply prefer stronger contrast.
CONTRAST = dict(bg="#ffffff", bg2="#eeeeee", ink="#000000", muted="#3a3a3a",
            line="#8a8a8a", line2="#5a5a5a", btn="#5a5a5a", link="#000000")

RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def fill(template, colours):
    css = template
    def tint(m):                                           # {{ink@9}} = that colour at 9% opacity
        h = colours[m.group(1)].lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return f"rgba({r},{g},{b},{int(m.group(2)) / 100})"
    css = re.sub(r"\{\{(\w+)@(\d+)\}\}", tint, css)
    for key, value in colours.items():
        css = css.replace("{{" + key + "}}", value)
    assert "{{" not in css, "unfilled placeholder"
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)       # comments out: keeps rule parsing simple


def declarations(body):
    return [d.strip() for d in body.split(";") if d.strip()]


def add_important(css):
    """AO3's own stylesheets (especially the phone one) are specific, so every
    declaration gets !important. Skins are allowed to."""
    def fix(m):
        decls = [d if "!important" in d else d + " !important" for d in declarations(m.group(2))]
        return m.group(1).strip() + " { " + "; ".join(decls) + "; }\n"
    return RULE.sub(fix, css)


def dark_overrides(light, dark):
    """Only the declarations whose value differs between light and dark."""
    lr, dr = RULE.findall(light), RULE.findall(dark)
    assert len(lr) == len(dr)
    out = []
    for (ls, lb), (ds, db) in zip(lr, dr):
        assert ls.strip() == ds.strip()
        diff = [d for l, d in zip(declarations(lb), declarations(db)) if l != d]
        if diff:
            out.append(ls.strip() + " { " + "; ".join(diff) + "; }")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- stat icons
# AO3 skins can't hold images, so the icons are small PNG files loaded from the public repo, one set per
# theme in that theme's muted colour. The shapes come from the userstyle, so there is one place to change them.
ICON_URL = "https://raw.githubusercontent.com/wordsandpics/archive-neue-ao3/main/icons/"
BROWSER = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
ICONS = {name: urllib.parse.unquote(svg) for name, svg in re.findall(
    r'dl\.stats dd\.(\w+)::before \{ -webkit-mask-image: url\("data:image/svg\+xml,([^"]+)"\)',
    (HERE.parent / "archive-neue.user.css").read_text())}


def draw_icons():
    for theme, colours in {**THEMES, "contrast": CONTRAST}.items():
        folder = HERE.parent / "icons" / theme
        folder.mkdir(parents=True, exist_ok=True)
        for name, svg in ICONS.items():
            svg = svg.replace('stroke="#000"', f'stroke="{colours.get("soft", colours["muted"])}" width="42" height="42"')
            with tempfile.TemporaryDirectory() as tmp:
                page = Path(tmp) / "icon.svg"
                page.write_text(svg)
                subprocess.run([BROWSER, "--headless", "--hide-scrollbars", "--default-background-color=00000000",
                                "--window-size=42,42", f"--screenshot={folder / name}.png", page.as_uri()],
                               capture_output=True, check=True)


def icon_rules(theme):
    """The last block of every skin, with its comment kept, so it can be found and deleted."""
    every = lambda pattern: ", ".join(pattern.format(n) for n in ICONS)
    rules = (every("dl.stats dt.{}") + " { font-size: 0; margin: 0; }\n"
             + every("dl.stats dd.{}") + ", " + every("dl.work.meta dd.stats dl.stats dd.{}") + " { position: relative; padding-left: 17px; padding-right: 0; margin-right: 0.3rem; }\n"  # the second list outranks the work info box's own "no padding"
             + every("dl.stats dd.{}::before") + ' { content: ""; position: absolute; left: 0; top: 50%; width: 14px; '
               "height: 14px; margin-top: -7px; background-size: 14px 14px; background-repeat: no-repeat; }\n"
             + "".join(f'dl.stats dd.{n}::before {{ background-image: url("{ICON_URL}{theme}/{n}.png"); }}\n' for n in ICONS))
    return ("\n/* ===== ICONS FOR WORK STATS =====\n"
            "   Prefer words? Before pasting into AO3, delete everything from this comment to the end.\n"
            "   (AO3 removes comments when you save, so you can't find this spot afterwards.)\n"
            "   Icons: Lucide (https://lucide.dev), licence in the icons folder of the Archive Neue repository. */\n"
            + add_important(rules))


assert len(ICONS) == 9, "icons not found in the userstyle"
if "--icons" in sys.argv:
    draw_icons()

template = (HERE / "archive-neue-skin.template.css").read_text()
built = {name: add_important(fill(template, c)) for name, c in THEMES.items()}

VERSION = re.search(r"@version\s+(\S+)", (HERE.parent / "archive-neue.user.css").read_text()).group(1)
NOTE = "   Media: only screen and (max-width: 42em) for phones, or (max-width: 62em) for tablets too; leave it empty for every screen */\n"
public = {"light": "/* Archive Neue skin, light, version " + VERSION + ". Generated by build-skin.py; edit the template instead.\n" + NOTE,
          "dark": "/* Archive Neue skin, dark, version " + VERSION + ". Generated by build-skin.py; edit the template instead.\n" + NOTE}
for extra in ("slate", "paper"):
    public[extra] = "/* Archive Neue skin, " + extra + ", version " + VERSION + ". Generated by build-skin.py; edit the template instead.\n" + NOTE
for name in ("light", "dark", "slate", "paper"):
    out = HERE / f"archive-neue-skin-{name}.css"
    out.write_text(public[name] + built[name] + icon_rules(name))
    print("wrote", out.name, len(built[name]), "bytes")

private = HERE / "private"
private.mkdir(exist_ok=True)
phone = ("/* Archive Neue skin, phone (light base). Generated by build-skin.py; edit the template instead.\n" + NOTE + built["light"] + icon_rules("light"))
dark = ("/* Archive Neue skin, phone dark overrides (colours only). Generated by build-skin.py.\n"
        "   Set this skin's Media to ONLY: only screen and (max-width: 42em), and add the phone skin as its parent. */\n"
        + dark_overrides(built["light"], built["dark"])
        + "".join(f'dl.stats dd.{n}::before {{ background-image: url("{ICON_URL}dark/{n}.png") !important; }}\n' for n in ICONS))
for name, css in (("phone", phone), ("phone-dark", dark)):
    out = private / f"archive-neue-skin-{name}.css"
    out.write_text(css)
    print("wrote private/" + out.name, len(css), "bytes")

contrast = ("/* Archive Neue skin, high contrast, version " + VERSION + ". Generated by build-skin.py; edit the template instead.\n"
            "   Same layout as the light skin, with black text and darker greys and lines. For any small screen.\n"
            "   Media: 42em covers phones; 62em also covers tablets and e-readers; leave it empty for every screen. */\n" + add_important(fill(template, CONTRAST)) + icon_rules("contrast"))
out = HERE / "archive-neue-skin-contrast.css"
out.write_text(contrast)
print("wrote", out.name, len(contrast), "bytes")
