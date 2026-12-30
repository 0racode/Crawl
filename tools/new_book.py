#!/usr/bin/env python3
"""Creates the folder for a new book.

Usage:  python3 tools/new_book.py the-slug "The Book Title" "Genre" "One line tagline"
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if len(sys.argv) < 3:
    raise SystemExit(__doc__)

slug, title = sys.argv[1], sys.argv[2]
genre = sys.argv[3] if len(sys.argv) > 3 else "Fiction"
tagline = sys.argv[4] if len(sys.argv) > 4 else ""

book = os.path.join(ROOT, "books", slug)
if os.path.exists(book):
    raise SystemExit(f"books/{slug} already exists")
os.makedirs(os.path.join(book, "episodes"))

meta = {
    "slug": slug,
    "title": title,
    "tagline": tagline,
    "genre": genre,
    "blurb": "",
    "notice": "",
    "status": "In progress",
    "accent": "#a8641a",
    "seasons": [{"number": 1, "name": ""}],
}
with open(os.path.join(book, "book.json"), "w", encoding="utf-8") as f:
    json.dump(meta, f, indent=2)
    f.write("\n")

template = open(os.path.join(ROOT, "tools", "templates", "story-bible.txt"), encoding="utf-8").read()
with open(os.path.join(book, "story-bible.txt"), "w", encoding="utf-8") as f:
    f.write(template.replace("{{TITLE}}", title.upper()))

print(f"Created books/{slug}/ with book.json, story-bible.txt and an empty episodes folder.")
print()
print("Run this once in the Supabase SQL editor so ratings and comments work for this book:")
print("  insert into crawlit.books (slug, title) values ('%s', '%s') on conflict (slug) do nothing;" % (slug, title.replace("'", "''")))
print()
print("Next: fill in blurb and notice in book.json, write the bible, then add episodes.")
