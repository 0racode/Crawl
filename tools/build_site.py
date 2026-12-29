#!/usr/bin/env python3
"""Builds the Crawlit reading website.

Every folder inside ./books that contains a book.json is one book. Each book has
plain text episodes in books/<slug>/episodes/episode-NN-*.txt. The site is written
into ./docs (GitHub Pages serves the /docs folder of the main branch).

Run from anywhere:   python3 tools/build_site.py
"""
import glob
import html
import json
import os
import re
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = os.path.join(ROOT, "books")
OUT = os.path.join(ROOT, "docs")

SITE = json.load(open(os.path.join(ROOT, "site.json"), encoding="utf-8"))
SITE_NAME = SITE.get("name", "Crawlit")
SITE_BY = SITE.get("by", "")
COMMENTS = SITE.get("comments", {}) or {}

CSS = """
:root{--bg:#fbf8f1;--fg:#222;--muted:#6b6558;--accent:#a8641a;--rule:#d9d1bf;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#10131c;--fg:#e8e4d8;--muted:#9a9686;--accent:#f0b25a;--rule:#2b3042;--card:#171b27}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font-family:Georgia,'Times New Roman',serif;line-height:1.75;font-size:19px}
a{color:var(--accent)}
.wrap{max-width:38rem;margin:0 auto;padding:1.25rem 1.15rem 4rem}
header.top{font:600 .8rem/1.2 system-ui,sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:1rem 0;border-bottom:1px solid var(--rule);margin-bottom:2rem}
header.top a{color:var(--muted);text-decoration:none}
header.top .brand{color:var(--fg);font-weight:800}
h1{font-size:2.1rem;line-height:1.2;margin:.2rem 0 .6rem;letter-spacing:.02em}
h2{font-size:1.35rem;margin:2rem 0 .6rem}
h2.ep{font-size:1.5rem;line-height:1.3;margin:.2rem 0 1.5rem}
h3{font-size:1.1rem;margin:2.4rem 0 1rem;color:var(--accent);letter-spacing:.04em}
.kicker{font:600 .8rem/1 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.tag{font-style:italic;color:var(--muted);margin:.3rem 0 1.4rem}
p{margin:0 0 1.15rem}
.scene{text-align:center;color:var(--accent);letter-spacing:.6em;margin:2.2rem 0}
.next-note{font-style:italic;color:var(--muted);text-align:center;margin-top:2.5rem}
.end{text-align:center;font-weight:bold;letter-spacing:.12em;margin-top:2.5rem}
nav.pager{display:flex;gap:.75rem;margin-top:2.5rem;font-family:system-ui,sans-serif}
nav.pager a{flex:1;text-align:center;padding:.9rem .5rem;border:1px solid var(--rule);border-radius:.6rem;text-decoration:none;background:var(--card);font-size:.95rem}
nav.pager span{flex:1}
ol.eps,ul.books{list-style:none;padding:0;margin:1.2rem 0}
ol.eps li,ul.books li{margin:0 0 .7rem}
ol.eps a,ul.books a{display:block;padding:.95rem 1rem;border:1px solid var(--rule);border-left:4px solid var(--accent);border-radius:.7rem;background:var(--card);text-decoration:none;color:var(--fg)}
.n{display:block;font:600 .72rem/1 system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);margin-bottom:.35rem}
.t{font-size:1.15rem;display:block}
.s{display:block;font-size:.95rem;color:var(--muted);margin-top:.3rem;line-height:1.5}
.m{display:block;font:.78rem/1.3 system-ui,sans-serif;color:var(--muted);margin-top:.5rem}
.btn{display:inline-block;background:var(--accent);color:#fff;padding:.8rem 1.3rem;border-radius:.6rem;text-decoration:none;font:600 1rem system-ui,sans-serif;margin:.3rem .4rem .3rem 0}
.btn.alt{background:transparent;color:var(--accent);border:1px solid var(--accent)}
footer{margin-top:3rem;padding-top:1.2rem;border-top:1px solid var(--rule);font:.85rem/1.5 system-ui,sans-serif;color:var(--muted)}
.notice{font:.88rem/1.5 system-ui,sans-serif;color:var(--muted);border-left:3px solid var(--accent);padding:.2rem 0 .2rem .8rem;margin:1.5rem 0}
.brand-lockup{display:inline-flex;align-items:baseline;gap:.55rem}
.brand-lockup .by{font:italic 600 .95rem Georgia,serif;letter-spacing:.02em;text-transform:none;color:var(--accent)}
.brand-lockup .by b{font-style:normal;font-variant:small-caps;letter-spacing:.14em;font-weight:700}
.brand-lockup .dot{color:var(--rule)}
.hero{text-align:center;padding:1.4rem 0 .4rem}
.hero .byline{display:flex;align-items:center;justify-content:center;gap:.8rem;color:var(--accent);margin-bottom:.2rem}
.hero .byline:before,.hero .byline:after{content:"";height:1px;width:2.6rem;background:linear-gradient(90deg,transparent,var(--accent))}
.hero .byline:after{background:linear-gradient(270deg,transparent,var(--accent))}
.hero .byline i{font:italic 1.15rem Georgia,serif}
.hero .byline b{font:700 1.05rem Georgia,serif;font-variant:small-caps;letter-spacing:.28em;text-transform:none}
.hero .word{font:700 3.3rem/1.05 Georgia,serif;letter-spacing:.04em;margin:.1rem 0;background:linear-gradient(180deg,var(--fg) 40%,var(--accent));-webkit-background-clip:text;background-clip:text;color:transparent}
.hero .orn{color:var(--accent);letter-spacing:.7em;font-size:.8rem}
.feedback{margin-top:3rem;padding-top:1.4rem;border-top:1px solid var(--rule)}
.feedback h2{margin-top:0}
.feedback .hint{font:.88rem/1.5 system-ui,sans-serif;color:var(--muted);margin:0 0 1rem}
.cover{width:100%;max-width:18rem;border-radius:.6rem;display:block;margin:0 0 1.4rem}
"""


def feedback_html():
    """Reader comments. Uses the Facebook Comments plugin so readers can comment
    with the Facebook account they already have. Turn off with comments.provider = "none"."""
    if COMMENTS.get("provider", "facebook") != "facebook":
        return ""
    app = COMMENTS.get("app_id", "")
    app_q = f"&appId={app}" if app else ""
    return f"""<section class="feedback">
<h2>Reader feedback</h2>
<p class="hint">Tell the author what you think. Sign in with Facebook to comment. Please be kind.</p>
<div id="fb-root"></div>
<div class="fb-comments" data-width="100%" data-numposts="10" data-order-by="reverse_time"></div>
<noscript><p class="hint">Turn on JavaScript to see and leave comments.</p></noscript>
<script>
(function(){{
  var el=document.querySelector('.fb-comments');
  el.setAttribute('data-href', location.origin+location.pathname);
  el.setAttribute('data-colorscheme', window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
  var s=document.createElement('script');
  s.async=true; s.defer=true; s.crossOrigin='anonymous';
  s.src='https://connect.facebook.net/en_US/sdk.js#xfbml=1&version=v19.0{app_q}';
  document.body.appendChild(s);
}})();
</script>
</section>"""


def page(title, body, desc, rel, accent=None, crumbs="", image=None, comments_on=False):
    style = CSS
    if accent:
        style += f":root{{--accent:{accent}}}"
    by_html = (f'<span class="by">by <b>{html.escape(SITE_BY)}</b></span><span class="dot">|</span>' if SITE_BY else "")
    fb = feedback_html() if comments_on else ""
    og_image = f'<meta property="og:image" content="{html.escape(image)}">\n' if image else ""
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
{og_image}<meta name="theme-color" content="#10131c">
<style>{style}</style>
</head>
<body>
<div class="wrap">
<header class="top"><a class="brand brand-lockup" href="{rel}index.html">{by_html}<span>{html.escape(SITE_NAME)}</span></a>{crumbs}</header>
{body}
{fb}
<footer>{html.escape(SITE_NAME)} publishes works of fiction. Characters and events are imaginary.</footer>
</div>
</body>
</html>
"""


def parse_episode(path):
    raw = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    blocks = [b.strip() for b in re.split(r"\n\s*\n", raw) if b.strip()]
    # blocks[0] = book title, blocks[1] = "Episode N: Title"
    m = re.match(r"Episode\s+(\d+):\s*(.+)", blocks[1])
    if not m:
        raise SystemExit(f"{path}: second paragraph must look like 'Episode 1: Title'")
    num, name = int(m.group(1)), m.group(2).strip()
    items = []
    for b in blocks[2:]:
        if b == "---":
            items.append(("scene", ""))
        elif re.match(r"Part \d+: ", b):
            items.append(("part", b))
        elif b.startswith("To be continued"):
            items.append(("next", b))
        elif b.startswith("THE END OF"):
            items.append(("end", b))
        else:
            items.append(("p", b))
    while items and items[0][0] == "scene":
        items = items[1:]
    return num, name, items


def render_items(items):
    out = []
    for kind, text in items:
        if kind == "scene":
            out.append('<div class="scene">* * *</div>')
        elif kind == "part":
            out.append("<h3>" + html.escape(text) + "</h3>")
        elif kind == "p":
            out.append("<p>" + html.escape(text).replace("\n", "<br>") + "</p>")
        elif kind == "next":
            out.append('<p class="next-note">' + html.escape(text) + "</p>")
        elif kind == "end":
            out.append('<p class="end">' + html.escape(text) + "</p>")
    return "\n".join(out)


def season_for(book, num):
    seasons = book.get("seasons") or []
    chosen = None
    for s in seasons:
        lo = s.get("from", 1)
        hi = s.get("to") or 10**9
        if lo <= num <= hi:
            chosen = s
    if chosen is None and seasons:
        chosen = seasons[-1]
    return chosen


def build_book(slug, book, eps):
    bdir = os.path.join(OUT, "books", slug)
    os.makedirs(os.path.join(bdir, "episodes"))
    accent = book.get("accent")
    title = book["title"]
    base = SITE.get("url", "").rstrip("/")

    cover_src = None
    if book.get("cover"):
        cp = os.path.join(BOOKS, slug, book["cover"])
        if os.path.exists(cp):
            cover_src = book["cover"]
            shutil.copy(cp, os.path.join(bdir, cover_src))
    image = f"{base}/books/{slug}/{cover_src}" if (cover_src and base) else None

    def crumb(rel):
        return f' &middot; <a href="{rel}books/{slug}/index.html">{html.escape(title)}</a>'

    # book home
    groups = []
    for num, name, items in eps:
        s = season_for(book, num)
        key = (s["number"], s.get("name", "")) if s else (None, "")
        if not groups or groups[-1][0] != key:
            groups.append((key, []))
        groups[-1][1].append((num, name))
    lists = []
    for (snum, sname), rows in groups:
        if snum is not None:
            heading = f"Season {snum}" + (f": {html.escape(sname)}" if sname else "")
            lists.append(f"<h2>{heading}</h2>")
        else:
            lists.append("<h2>Episodes</h2>")
        li = "\n".join(
            f'<li><a href="episodes/episode-{n:02d}.html"><span class="n">Episode {n}</span>'
            f'<span class="t">{html.escape(nm)}</span></a></li>'
            for n, nm in rows
        )
        lists.append(f'<ol class="eps">\n{li}\n</ol>')

    first = f"episodes/episode-{eps[0][0]:02d}.html"
    s0 = season_for(book, eps[0][0])
    kicker = book.get("genre", "")
    cover_html = f'<img class="cover" src="{cover_src}" alt="Cover of {html.escape(title)}">' if cover_src else ""
    notice = f'<p class="notice">{html.escape(book["notice"])}</p>' if book.get("notice") else ""
    body = f"""
<p class="kicker">{html.escape(kicker)}</p>
{cover_html}<h1>{html.escape(title)}</h1>
<p class="tag">{html.escape(book.get("tagline", ""))}</p>
<p>{html.escape(book.get("blurb", ""))}</p>
{notice}
<p><a class="btn" href="{first}">Start reading</a>
<a class="btn alt" href="{slug}.epub">eBook (EPUB)</a></p>
{chr(10).join(lists)}
"""
    open(os.path.join(bdir, "index.html"), "w", encoding="utf-8").write(
        page(f"{title} | {SITE_NAME}", body, book.get("blurb", ""), "../../", accent, crumb("../../"), image, comments_on=True)
    )

    # episode pages
    for i, (num, name, items) in enumerate(eps):
        prev_ = eps[i - 1] if i > 0 else None
        next_ = eps[i + 1] if i < len(eps) - 1 else None
        pager = '<nav class="pager">'
        pager += f'<a href="episode-{prev_[0]:02d}.html">&larr; Episode {prev_[0]}</a>' if prev_ else "<span></span>"
        pager += '<a href="../index.html">All episodes</a>'
        pager += f'<a href="episode-{next_[0]:02d}.html">Episode {next_[0]} &rarr;</a>' if next_ else "<span></span>"
        pager += "</nav>"
        s = season_for(book, num)
        label = (f"Season {s['number']} &middot; " if s else "") + f"Episode {num}"
        body = (
            f'<p class="kicker">{label}</p>\n<h2 class="ep">{html.escape(name)}</h2>\n'
            f"{render_items(items)}\n{pager}"
        )
        desc = f"Episode {num}: {name}. {title}."
        open(os.path.join(bdir, "episodes", f"episode-{num:02d}.html"), "w", encoding="utf-8").write(
            page(f"Episode {num}: {name} | {title}", body, desc, "../../../", accent, crumb("../../../"), image, comments_on=True)
        )

    # combined plain text and EPUB
    txt = [title.upper(), ""]
    md = [f"---\ntitle: {title}\nlang: en\n---\n"]
    for num, name, items in eps:
        txt.append(f"EPISODE {num}: {name.upper()}\n")
        md.append(f"# Episode {num}: {name}\n")
        for kind, text in items:
            if kind == "scene":
                txt.append("* * *\n")
                md.append('\n<p style="text-align:center">* * *</p>\n')
            elif kind == "part":
                txt.append(text.upper() + "\n")
                md.append(f"\n## {text}\n")
            else:
                txt.append(text + "\n")
                md.append(text.replace("\n", "  \n") + "\n")
        txt.append("\n")
    md_path = f"/tmp/crawlit-{slug}.md"
    open(md_path, "w", encoding="utf-8").write("\n".join(md))
    try:
        subprocess.run(
            ["pandoc", md_path, "-o", os.path.join(bdir, f"{slug}.epub"), "--toc", "--toc-depth=1"],
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        print("pandoc not available: skipped EPUB for", slug)


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    open(os.path.join(OUT, ".nojekyll"), "w").close()

    cards = []
    built = 0
    for meta in sorted(glob.glob(os.path.join(BOOKS, "*", "book.json"))):
        bdir = os.path.dirname(meta)
        slug = os.path.basename(bdir)
        book = json.load(open(meta, encoding="utf-8"))
        files = sorted(glob.glob(os.path.join(bdir, "episodes", "episode-*.txt")))
        eps = sorted(parse_episode(f) for f in files)
        if not eps:
            print("No episodes yet, skipped:", slug)
            continue
        build_book(slug, book, eps)
        built += 1
        n = len(eps)
        status = book.get("status", "")
        meta_line = " &middot; ".join(x for x in [html.escape(status), f"{n} episode" + ("" if n == 1 else "s")] if x)
        accent = book.get("accent", "")
        style = f' style="border-left-color:{accent}"' if accent else ""
        cards.append(
            f'<li><a href="books/{slug}/index.html"{style}>'
            f'<span class="n">{html.escape(book.get("genre", ""))}</span>'
            f'<span class="t">{html.escape(book["title"])}</span>'
            f'<span class="s">{html.escape(book.get("tagline", ""))}</span>'
            f'<span class="m">{meta_line}</span></a></li>'
        )

    body = f"""
<div class="hero">
{('<div class="byline"><i>by</i><b>' + html.escape(SITE_BY) + '</b></div>') if SITE_BY else ''}
<div class="word">{html.escape(SITE_NAME)}</div>
<div class="orn">&#9670; &#9670; &#9670;</div>
<p class="tag">{html.escape(SITE.get("tagline", ""))}</p>
</div>
<ul class="books">
{chr(10).join(cards)}
</ul>
"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(
        page(f"{SITE_NAME}: {SITE.get('tagline', '')}", body, SITE.get("tagline", ""), "")
    )
    print("Built", built, "book(s) into", OUT)


if __name__ == "__main__":
    main()
