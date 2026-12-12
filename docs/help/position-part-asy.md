# Position: Part/Asy

Moves a part or assembly: by dragging a gizmo, typing exact nudges,
mating faces, or moving it between two points.

1. Select the part or assembly in the tree.
2. Choose **Position -> Part/Asy**.
3. Pick a method below and move the object.
4. **Back** undoes the last step of this session. The check mark
   finishes; the cross closes (like the window's X) and keeps the moves
   already made. Ctrl+Z afterwards undoes the whole placement.

**Dynamic.** Drag the gizmo's arrows to move or its rings to rotate. For
exact values type them in the Nudge fields and press **Apply Nudge**;
**Re-Apply** repeats the last nudge. Click in a field first, then use the
calculator, to send it a value.

**Frame.** *World*: the gizmo at its default place, X/Y/Z. *Active
Workplane*: the gizmo sits on the workplane's origin with its U/V/W and
stays there after each move, so repeated rotations about the same
workplane axis need no re-aligning. Click it again to pick up a different
active workplane. *Pick*: click a cylindrical face, a circular or
straight edge, or a flat face and the gizmo sits on its axis (a flat face
uses its normal). It is a snapshot: it does not follow the part if you
pick on the part being moved.

**Mate / Align.** *Mate* brings two faces together, facing each other.
*Align* makes two faces face the same way. *Align Axis* lines up two hole
or cylinder axes (or pins two holes after a face mate). Up to three steps
fix all six degrees of freedom; **Reverse** flips the last Mate/Align.

**2 Points.** Moves the object by the vector from point 1 to point 2 (no
rotation). The points may be workplane catches or part vertices.

More: [Frames: choosing the axes](../concepts/frames.md)

<!-- help
group: Position
order: 2
-->
