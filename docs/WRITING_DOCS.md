# Writing and organizing the docs

The rule that matters most: **explain each thing in exactly one place,
and link to it from everywhere else.** (Single point of truth -- "SPOT".)

## The layers, and which way links may point

```
  README.md  and  docs/INDEX.md        entry points (may link to anything)
           |
           v
     tutorials/*/README.md            learn by doing (link down to concepts
           |                           and reference; to each other freely)
           v
     docs/concepts/*.md               how one idea works (the bottom layer)

     docs/help/*.md                   one short recipe per tool, shown in
                                      the app's Help window; may link down
                                      to a concept or tutorial

     docs/ARCHITECTURE.md             for developers: code map, design
                                      notes (checked against the repo)
```

- **Concept pages** (`docs/concepts/`) never link *up* to a tutorial, the
  README or the INDEX. They depend on nothing above them, which is what
  keeps the link graph from becoming circular.
- A concept page may point to *another concept* only in its last section,
  **Related**. In the body it must stand alone: no "see X for the
  explanation". If you find yourself writing that, either explain it in
  one sentence or the two pages are really one.
- **Tutorials** keep a one-sentence reminder plus a link, not a second
  explanation: "Save the session (see `[how sessions work](../../docs/concepts/sessions-and-files.md)`)."
- The **README** is the elevator pitch: what KodaCAD is, a labelled
  screenshot, how to install it, and a link to the INDEX. Anything a
  user needs to learn lives in the INDEX's pages, not in the README.

## A help topic

A terse, always-current recipe for one tool, for someone about to use
it or coming back to it: what it does, numbered steps in the order the
status bar asks, an example, what it will not do. About 150 words (the
checker warns past 45 lines); anything longer is a concept page. The
file format is in `docs/help/README.md`. A topic may end with one
"More:" link to a concept page or tutorial; concept pages never link
to topics. When a tool changes, change its topic in the same commit.

## A concept page

One idea per page, aiming for under about 100 lines (the checker warns at
150): what it is, how it works, gotchas, then `## Related`. Name the file
for the idea (`sessions-and-files.md`), not for the dialog.

Candidates when they next come up: Booleans and their guard rails,
Position frames, selecting groups of parts, colors.

## Adding or changing a page

1. Write the page in `docs/concepts/`.
2. Add it to `docs/INDEX.md`.
3. Replace the other copies with a link.
4. Run `python3 tools/check_docs.py`.

## When a term or menu label changes

Fix the concept page, then add the old wording to `STALE` in
`tools/check_docs.py`, so a leftover copy anywhere else is reported
instead of lingering. (`docs/DEVELOPMENT_LOG.md` is exempt: it is history.)

## What the checker does

`tools/check_docs.py` (standard library only) reports broken links and
image paths, `#heading` links that match nothing, concept pages that break
the layer rules above, concept pages and tutorials missing from the INDEX,
retired phrases, and over-long concept pages. It is quick enough to run
before every commit that touches Markdown.
