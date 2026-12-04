# Help topics

One short page per tool, shown in KodaCAD's Help window (**Help -> Help
Topics...**) and when you type `?` and press Enter in the line edit. The
list in the window is built from the files in this folder, so there is
nothing else to update.

A topic is a quick recipe for someone about to use a tool, or coming back
to it after a while. Longer explanations belong in `docs/concepts/` and
hands-on walk-throughs in the tutorials; a topic may end with a single
"More:" link to either.

## House style

- Start with the `# Title` (the tool's name, a colon and what it does).
- One or two sentences saying what the tool does and what it works on.
- Numbered steps in the order the status bar asks for them, using the same
  words as the prompts.
- An example if it helps, and what the tool will not do.
- About 150 words; at most about 40 lines. A topic that grows longer is
  really a concept page.
- Change a tool's behavior, change its topic in the same commit.

## File format

The file name is the topic's id. At the end of the file, a comment block
tells the program where the topic belongs:

```
<!-- help
group: 2D editing
order: 2
tool: translate
-->
```

`group:` is the heading in the topic list (the groups are listed in the
order set by `GROUP_ORDER` in `help_topics.py`). `order:` is optional: it
places the topic within its group (default 999, then by title). `tool:`
names the tool(s) the topic explains: for a callback `translateC` the name
is `translate`, which is also what the status bar's "Current Operation"
label shows, and a toolbar button's name is its handler's name (`line`,
`fillet2d`, ...). Several names are separated by commas. A name may belong
to only one topic. A topic without `tool:` (like Sketching basics) is
reached from the topic list or a link.

`tools/check_docs.py` reports a toolbar button that has no topic.
