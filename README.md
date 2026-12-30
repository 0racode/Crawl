# Crawlit

Crawlit is a small reading site for serialized stories and books. Readers open one link, pick a book, and read it episode by episode on their phone. Facebook posts can just link to it. Readers can rate stories, like episodes and leave comments (stored in Supabase).

Live site (once GitHub Pages is on): https://0racode.github.io/Crawl/

## How the repo is organised

- books/ : one folder per book
  - books/<book-slug>/book.json : title, tagline, genre, blurb, content notice, status, seasons
  - books/<book-slug>/story-bible.txt : that book's story bible (released episodes only)
  - books/<book-slug>/episodes/ : episode-NN-short-title.txt, plain text
- site.json : the site name, "by" credit, tagline, address and Supabase settings (the public URL and publishable key used for ratings and comments; tools/supabase-schema.sql rebuilds the database)
- tools/build_site.py : builds the website into docs/
- tools/new_book.py : creates the folder for a new book
- docs/ : the generated website (do not edit by hand; GitHub Pages serves this folder)
- CRAWLIT-GUIDE.txt : instructions for continuing the work in a new Claude chat

## Books

- The Right Application of God (faith drama, in progress)

## Adding a book

    python3 tools/new_book.py the-slug "The Book Title" "Genre" "One line tagline"

Then fill in blurb and notice in books/the-slug/book.json, write the story bible, add episodes, and rebuild.

## Publishing an episode

1. Save the episode as books/<slug>/episodes/episode-NN-short-title.txt
2. Run: python3 tools/build_site.py
3. Commit and push. The site updates within a minute or two.

## Turning on GitHub Pages (once)

Repo Settings > Pages > Source: Deploy from a branch > Branch: main, folder: /docs > Save.
