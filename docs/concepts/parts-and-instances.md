# Parts, instances and the document model

KodaCAD stores a model the way professional CAD programs do: a part is
defined **once**, and an assembly **places** it as many times as it needs.
Knowing the difference explains why one edit sometimes changes several
things at once, and why it sometimes does not.

## The idea

- A **part** (the *prototype*) holds the shape: its faces, its edges, its
  color.
- An **instance** is a placement of a part: a reference to it, plus a
  position. It has no shape of its own.
- An **assembly** is a collection of instances, which may themselves be
  assemblies.

Every name in the **Tree** is an instance. Two instances of the same part
look identical, because they are the same shape in two places.

KodaCAD keeps this structure in the document model of OCCT (OpenCASCADE),
called **XDE**, the Extended Data Exchange module. The same model is what
reads and writes STEP assemblies, so a STEP file's structure arrives intact.

## Example: the L-brackets

In `as1-oc-214.stp`, `l-bracket-assembly_1` and `l-bracket-assembly_2` each
contain an `l-bracket_1`. There is only **one** L-bracket in the document,
placed twice. Fillet an edge of one and both show it, because there was
only ever one shape to change. The same goes for a bolt used in several
nut-bolt assemblies: edit it once, and every use follows.

## Share or Copy

When you make more of something, you choose:

| | **Share** (Create Shared Instance, or Create Array with Share) | **Copy** (Copy Part, or Create Array with Copy) |
|---|---|---|
| What you get | another instance of the same part | a new, independent part |
| Edit one | every instance changes | only that one changes |
| Works for | parts and assemblies | parts only |

Choose **Share** when the items must stay identical: 29 full-length rafters
that are all the same board. Choose **Copy** when each item will be cut
differently afterwards: in the roof tutorial, each valley stub starts as a
copy because each one will be trimmed to a different length and angle.

## Editing and deleting

- **Modify a part and you modify the prototype.** Move Face, Fillet, Shell,
  Defeaturing and the rest act on the part, so every instance of it shows
  the change. If that is not what you want, make a copy first.
- **Moving an instance moves only that placement.** Its siblings stay where
  they are, and the part itself is unchanged.
- **Deleting an instance leaves the others alone.** The part itself is
  removed only when nothing uses it any more.
- Upon creation of a new instance, it will receive the same name as its
  shared prototype, but with its trailing '_N' incremented by 1 to
  distinguish it from its shared siblings, however any instance can be
  renamed, if desired. Names will survive save/load cycles.

## Related

- [The active part (and the active workplane)](the-active-part.md) -- how
  the part your tools work on is chosen.
- [Sessions and files: .kcad, STEP, Load, Import](sessions-and-files.md)
  -- how assemblies are saved and read back.
- [Writing and organizing the docs](../WRITING_DOCS.md) -- where this page
  sits and why.
