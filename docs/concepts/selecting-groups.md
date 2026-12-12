# Selecting and organizing groups of parts

The Tree and the viewport select together, in both directions. That makes
working on many parts at once as easy as working on one.

## Selecting

- **Drag a box in the viewport** while no operation is active.
  - **Top to bottom** is *window* mode: only parts **entirely inside** the
    box are picked.
  - **Bottom to top** is *crossing* mode: every part the box **touches** is
    picked.
- **Ctrl+click or Shift+click rows in the Tree.** Several rows can be
  selected this way.

Either way, the selection shows in both places: picked parts are
highlighted in the Tree (and the assemblies that hold them open up), and
selected Tree rows are highlighted in the viewport.

## What you can do with a selection

**Move them into an assembly.** Drag any one of the selected rows onto an
assembly (create one first with *Create New Assembly*). All of them move
and keep their place in space. The target must be an assembly; dropping
onto a plain part is refused. A new sub-assembly is also the way to hide
or show a group with one checkbox.

**Color them.** Right-click one of the selected rows and choose *Set
Color...*. The color goes onto every selected part.

**Delete them.** Right-click one of the selected rows and choose *Delete*.
You get one confirmation and one Undo step: Ctrl+Z brings the whole group
back. Only the *instances* are removed. A part is removed too only when
nothing else still uses it, so deleting one instance of a shared pair
never damages the other. Workplanes and the top-level root in a selection
are left alone.

## Related

- [Parts, instances and the document model](parts-and-instances.md) -- why
  deleting an instance leaves its siblings alone.
- [Color: what is saved and what is only display](colors.md) -- what Set
  Color keeps and what it does not.
