# Undo and Redo: what is covered

**Edit -> Undo** (Ctrl+Z) and **Edit -> Redo** (Ctrl+Y) step through
changes to the **3D model**. They do not touch workplanes or anything
sketched on them. This page is the single place that scope is explained.

## What Undo covers

Every operation that changes the 3D model is one step: pulls, fillets,
chamfers, shells, lofts, Booleans, defeaturing, arrays, face moves,
importing a STEP file, deleting, renaming, creating an assembly or a shared
instance, and dragging a part to a new parent in the tree.

Dialogs that stay open count each **Apply** as one step. **Position**
works differently: the whole session, from opening the dialog to **Done**,
is one step, so Ctrl+Z undoes the entire placement as a unit. (Inside the
dialog, **Back** still steps back one move at a time.)

After an Undo or Redo the status line says how many steps remain in each
direction, and with nothing left it says "Nothing to undo" or "Nothing to
redo". **Utility -> Undo/Redo count** shows the same numbers on demand.

## What Undo does not cover

**Workplanes and their sketch geometry.** Making, moving or deleting a
workplane, drawing or deleting a line, circle or arc, and the 2D Translate
and Rotate tools cannot be undone with Ctrl+Z. Undoing a 3D operation does
not rewind your sketches either.

The reason: workplanes are construction scaffolding rather than the model
itself, and they are kept outside the document that Undo and Redo manage. A
workplane's state is stored only when you save.

## The history lasts for the session

The undo history is not saved with a session, and loading a session starts
with an empty one. (Most CAD programs behave the same way.)

## In practice

Undo is safe to use freely on the model without disturbing your sketches.
A workplane edit is final until you make the opposite edit yourself, so
**save the session before experimenting** with sketch work you might want
back: the `.kcad` file is your safety net for workplanes.

## Related

- [Sessions and files](sessions-and-files.md) -- what a `.kcad` file holds,
  and what Load does to the history.
- [Writing and organizing the docs](../WRITING_DOCS.md) -- where this page
  sits and why.
