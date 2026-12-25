#!/usr/bin/env python3
"""Builds the reading website for The Right Application of God.

Reads the plain text episodes in ./episodes and writes a static site into ../docs
(GitHub Pages serves the /docs folder of the main branch).

Run from anywhere:  python3 the-right-application-of-god/build_site.py
"""
import glob
import html
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "docs")
EP_DIR = os.path.join(HERE, "episodes")

SITE_TITLE = "The Right Application of God"
TAGLINE = "Pray. Then do what is in your hand."
BLURB = (
    "A serialized campus drama about faith, sin, shame, grace and miracles. "
    "When a pastor's daughter hides a secret behind prayer and fasting, "
    "her friends, a counselor and a quiet young seer show her that God "
    "expects us to act where we can, and to trust Him where we cannot."
)
SEASON = "Season 1"
SEASON_NAME = "The Locked Door"

CSS = """
:root{--bg:#fbf8f1;--fg:#222;--muted:#6b6558;--accent:#a8641a;--rule:#d9d1bf;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#10131c;--fg:#e8e4d8;--muted:#9a9686;--accent:#f0b25a;--rule:#2b3042;--card:#171b27}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font-family:Georgia,'Times New Roman',serif;line-height:1.75;font-size:19px}
a{color:var(--accent)}
.wrap{max-width:38rem;margin:0 auto;padding:1.25rem 1.15rem 4rem}
header.top{font:600 .8rem/1 system-ui,sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:1rem 0;border-bottom:1px solid var(--rule);margin-bottom:2rem}
header.top a{color:var(--muted);text-decoration:none}
h1{font-size:2.1rem;line-height:1.2;margin:.2rem 0 .6rem;letter-spacing:.02em}
h2.ep{font-size:1.5rem;line-height:1.3;margin:.2rem 0 1.5rem}
.kicker{font:600 .8rem/1 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.tag{font-style:italic;color:var(--muted);margin:.3rem 0 1.4rem}
p{margin:0 0 1.15rem}
.scene{text-align:center;color:var(--accent);letter-spacing:.6em;margin:2.2rem 0}
.next-note{font-style:italic;color:var(--muted);text-align:center;margin-top:2.5rem}
.end{text-align:center;font-weight:bold;letter-spacing:.12em;margin-top:2.5rem}
nav.pager{display:flex;gap:.75rem;margin-top:2.5rem;font-family:system-ui,sans-serif}
nav.pager a{flex:1;text-align:center;padding:.9rem .5rem;border:1px solid var(--rule);border-radius:.6rem;text-decoration:none;background:var(--card);font-size:.95rem}
nav.pager span{flex:1}
ol.eps{list-style:none;padding:0;margin:1.5rem 0}
ol.eps li{margin:0 0 .7rem}
ol.eps a{display:block;padding:.95rem 1rem;border:1px solid var(--rule);border-radius:.7rem;background:var(--card);text-decoration:none;color:var(--fg)}
ol.eps .n{display:block;font:600 .72rem/1 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);margin-bottom:.35rem}
ol.eps .t{font-size:1.1rem}
.btn{display:inline-block;background:var(--accent);color:#fff;padding:.8rem 1.3rem;border-radius:.6rem;text-decoration:none;font:600 1rem system-ui,sans-serif;margin:.3rem .4rem .3rem 0}
.btn.alt{background:transparent;color:var(--accent);border:1px solid var(--accent)}
footer{margin-top:3rem;padding-top:1.2rem;border-top:1px solid var(--rule);font:.85rem/1.5 system-ui,sans-serif;color:var(--muted)}
.notice{font:.88rem/1.5 system-ui,sans-serif;color:var(--muted);border-left:3px solid var(--accent);padding:.2rem 0 .2rem .8rem;margin:1.5rem 0}
"""


def page(title, body, desc, rel="", canonical_path=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="article">
<meta name="theme-color" content="#10131c">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
<header class="top"><a href="{rel}index.html">{SITE_TITLE}</a></header>
{body}
<footer>{SITE_TITLE} is a work of fiction. Characters and events are imaginary. Scripture quotations are paraphrased or quoted from memory.</footer>
</div>
</body>
</html>
"""


def parse_episode(path):
    raw = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
    # blocks[0] = series title, blocks[1] = "Episode N: Title"
    m = re.match(r"Episode\s+(\d+):\s*(.+)", blocks[1])
    num, name = int(m.group(1)), m.group(2).strip()
    body = []
    for b in blocks[2:]:
        if b == "---":
            body.append(("scene", ""))
        elif b.startswith("To be continued"):
            body.append(("next", b))
        elif b.startswith("THE END OF SEASON"):
            body.append(("end", b))
        elif b.startswith("Season Two begins"):
            body.append(("next", b))
        else:
            body.append(("p", b))
    return num, name, body


def render_body(items):
    out = []
    # drop a leading scene break (the files start with one after the title)
    while items and items[0][0] == "scene":
        items = items[1:]
    for kind, text in items:
        if kind == "scene":
            out.append('<div class="scene">* * *</div>')
        elif kind == "p":
            out.append("<p>" + html.escape(text).replace("\n", "<br>") + "</p>")
        elif kind == "next":
            out.append('<p class="next-note">' + html.escape(text) + "</p>")
        elif kind == "end":
            out.append('<p class="end">' + html.escape(text) + "</p>")
    return "\n".join(out)


def main():
    files = sorted(glob.glob(os.path.join(EP_DIR, "episode-*.txt")))
    eps = []
    for f in files:
        num, name, body = parse_episode(f)
        eps.append((num, name, body, f))
    eps.sort()

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "episodes"))
    open(os.path.join(OUT, ".nojekyll"), "w").close()

    # index
    items = []
    for num, name, _, _ in eps:
        items.append(
            f'<li><a href="episodes/episode-{num:02d}.html"><span class="n">Episode {num}</span>'
            f'<span class="t">{html.escape(name)}</span></a></li>'
        )
    first = f"episodes/episode-{eps[0][0]:02d}.html"
    body = f"""
<p class="kicker">{SEASON}: {SEASON_NAME}</p>
<h1>{SITE_TITLE}</h1>
<p class="tag">{TAGLINE}</p>
<p>{html.escape(BLURB)}</p>
<p class="notice">Mature themes: this story deals frankly with sex, unwanted pregnancy, shame, addiction and death. Written for adult readers.</p>
<p><a class="btn" href="{first}">Start reading</a>
<a class="btn alt" href="the-right-application-of-god-season-1.epub">Download eBook (EPUB)</a>
<a class="btn alt" href="the-right-application-of-god-season-1.txt">Plain text</a></p>
<h2>Episodes</h2>
<ol class="eps">
{chr(10).join(items)}
</ol>
"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(
        page(f"{SITE_TITLE} | {SEASON}", body, BLURB)
    )

    # episode pages
    for i, (num, name, items_, _) in enumerate(eps):
        prev_ = eps[i - 1] if i > 0 else None
        next_ = eps[i + 1] if i < len(eps) - 1 else None
        pager = '<nav class="pager">'
        pager += (
            f'<a href="episode-{prev_[0]:02d}.html">&larr; Episode {prev_[0]}</a>' if prev_ else "<span></span>"
        )
        pager += '<a href="../index.html">All episodes</a>'
        pager += (
            f'<a href="episode-{next_[0]:02d}.html">Episode {next_[0]} &rarr;</a>' if next_ else "<span></span>"
        )
        pager += "</nav>"
        body = (
            f'<p class="kicker">{SEASON} &middot; Episode {num}</p>\n'
            f'<h2 class="ep">{html.escape(name)}</h2>\n'
            f"{render_body(items_)}\n{pager}"
        )
        desc = f"Episode {num}: {name}. {SITE_TITLE}, {SEASON}."
        open(os.path.join(OUT, "episodes", f"episode-{num:02d}.html"), "w", encoding="utf-8").write(
            page(f"Episode {num}: {name} | {SITE_TITLE}", body, desc, rel="../")
        )

    # combined plain text and EPUB
    combined = [SITE_TITLE.upper(), SEASON + ": " + SEASON_NAME, ""]
    md = [f"---\ntitle: {SITE_TITLE}\nsubtitle: '{SEASON}: {SEASON_NAME}'\nlang: en\n---\n"]
    for num, name, items_, f in eps:
        combined.append(f"EPISODE {num}: {name.upper()}\n")
        md.append(f"# Episode {num}: {name}\n")
        for kind, text in items_:
            if kind == "scene":
                combined.append("* * *\n")
                md.append("\n<p style=\"text-align:center\">* * *</p>\n")
            else:
                combined.append(text + "\n")
                md.append(text.replace("\n", "  \n") + "\n")
        combined.append("\n")
    open(os.path.join(OUT, "the-right-application-of-god-season-1.txt"), "w", encoding="utf-8").write(
        "\n".join(combined)
    )
    md_path = os.path.join("/tmp", "trag-season-1.md")
    open(md_path, "w", encoding="utf-8").write("\n".join(md))
    os.system(
        f'pandoc "{md_path}" -o "{os.path.join(OUT, "the-right-application-of-god-season-1.epub")}" --toc --toc-depth=1'
    )
    print("Built", len(eps), "episodes into", OUT)


if __name__ == "__main__":
    main()
