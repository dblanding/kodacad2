# Undo / Redo: implementation notes

For contributors. What Undo and Redo cover, from a user's point of view,
is explained in [concepts/undo-redo.md](concepts/undo-redo.md); this page
is only how it is built.

* Every mutating gesture is a transaction: extrude, the five modify
  operations, STEP import, delete, rename, create assembly, shared
  instance, and drag-reparent -- thirteen call sites total across
  kodacad.py and mainwindow.py, each wrapped in a small contextmanager
  that commits on success and aborts on exception.
* After an undo, the app does the full reset: active-part state cleared
  (cached uids can dangle when labels are recreated), reparse, rebuild
  tree, redraw.
* In the Position dialog, the whole Position session opens one
  transaction at dialog start and commits at Done (or on close via X,
  preserving what's on screen -- an empty command commits to nothing).
  Back keeps its fine-grained stepping unchanged, inside the open
  transaction. The piece that made this clean: the transaction
  contextmanager joins an already-open command instead of nesting, so the
  dialog's internal moves pass through the same wrapper as standalone
  repositioning with zero special-casing.
* Session load replaces the document object; the fresh one gets its undo
  limit re-set, which is why history is empty after a load.
* Workplanes and 2D sketch state live outside the OCAF document, so undo
  cannot reach them (see `_refresh_after_history` in mainwindow.py).
* Undo and Redo are guarded: "Nothing to undo" / "Nothing to redo" in the
  status bar rather than a dead click, and an exception inside OCAF's own
  Undo/Redo is caught and reported rather than raised.
