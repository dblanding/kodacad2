# Position: Workplane

Moves an **existing** workplane onto a face. Its sketch moves with it,
like a drawing in ink carried from a table to a wall: everything stays
where it is relative to the workplane's own origin and U/V axes.

1. Click the workplane in the tree.
2. Choose **Position -> Workplane**. The dialog names the workplane.
3. Click **On Face**, then click the face the workplane should lie on.
   Its origin lands on that face's center, with W along the face normal.
4. Click a second face; that face's normal sets the U direction.
5. The workplane is redrawn in its new place. Click **Done** to close the
   dialog (it stays open for another move until you do).

On Face is the only method so far.

This cannot be undone with Ctrl+Z, since workplanes are outside Undo.
Save the session first if you may want the old position back.

To make a new workplane on a face instead, use **Workplane -> On face**.

<!-- help
group: Position
order: 1
-->
