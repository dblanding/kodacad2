# Undo and Redo

**Edit -> Undo** (Ctrl+Z) and **Edit -> Redo** (Ctrl+Y) step through
changes to the **3D model only**: pulls, fillets, chamfers, shells,
lofts, Booleans, arrays, face moves, positioning, renaming and so on.

**Not covered:** workplanes and their sketch geometry. Making, moving or
deleting a workplane, drawing or deleting a line, and the 2D Translate,
Rotate and delete tools cannot be undone with Ctrl+Z. Undoing a 3D
operation does not rewind your sketches either, so Undo is safe to use
freely on the model without disturbing them.

**Save Session before experimenting** with sketch work you might want
back; the `.kcad` file is your safety net for workplanes.

- Each Apply of a dialog (Shell, Defeaturing, Move Face...) is one undo
  step.
- Loading a session starts with an empty undo history.
- **Utility -> Undo/Redo count** shows how many steps are available.

More: [Undo and Redo: what is covered](../concepts/undo-redo.md)

<!-- help
group: Edit
order: 1
-->
