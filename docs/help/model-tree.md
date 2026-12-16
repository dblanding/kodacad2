# The model tree and its right-click menu

The tree lists the assemblies, parts and workplanes of the model. The
checkbox shows or hides an item. **Right-click** an item (or left-click it
first, then right-click) for the commands below. Select several rows first
to apply Set Color, Paint with Pen Color or Delete to all of them.

**Assembly structure**

- **Create New Assembly**: a new, empty assembly under the clicked assembly
  (or under `/`).
- **Move Selected Here**: select rows first, then right-click the
  assembly they belong in ([more](../concepts/selecting-groups.md)).
- **Create Empty Part**: right-click `/`. The new part becomes active.
- **Create Shared Instance**: another instance of the same part or
  assembly, on top of the original (move it with Position). A change to
  the source shows in every instance.
- **Copy Part**: an independent copy of a simple part, on top of the original.
- **Create Array...**: a row or circle of items; see
  [Create Array](create-array.md).
- **Make Workplane Set**: select two or more workplanes (Ctrl or Shift
  click), then right-click one. Loft uses them in creation order.

**Working on an item**

- **Item Info**, **Rename**, **Delete** (a workplane, part or assembly).
- **Set Active**: makes the item the active part (or workplane) that Pull,
  Move Face and the others work on ([more](../concepts/the-active-part.md)).
- **Save as STEP (at origin)...**: the item and everything beneath it, as
  its own STEP file with its frame at the origin. The model is unchanged.

**Color and display**

- **Set Transparent** / **Set Opaque**: display only, for this session.
- **Set Color...**: a saved color, kept in the file and seen by other CAD
  programs.
- **Take Color as Pen** / **Paint with Pen Color**: copy one part's color to
  other parts.
- **Color Faces (display only)...**: color individual faces of any
  displayed part; not saved.

<!-- help
group: Model tree
order: 1
-->
