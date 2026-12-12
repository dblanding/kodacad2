# Create Array

Makes a row, or a circle, of items from a part or assembly. Right-click the
item in the tree and choose **Create Array...**; a dialog opens beside the
tree and shows a preview.

1. **Linear** or **Angular**.
2. **Number**: the **total** number of items, the original included, so 2
   or more. The original stays where it is.
3. **Share** or **Copy**. Share makes more instances of the same part or
   assembly, so a change to the source shows in all of them. Copy makes
   independent copies, and only works for a simple part.
4. **Frame** gives the axes: *World* X, Y, Z; *Workplane* the active
   workplane's U, V, W; or *Pick* a cylindrical face, a circular or
   straight edge or a flat face (its axis is W).
5. **Linear:** pick a **Direction**, one of the frame's axes, and type the
   **Offset**, the spacing between items. A negative offset runs the other
   way.
6. **Angular:** pick an **Axis** and type the **Angle**, the step between
   neighbours (counter-clockwise seen from the arrow's tip). The items turn
   about that axis *through the frame's origin*: picking a hub's cylinder
   spins them about the hub. **Full circle** sets the angle to 360 divided
   by Number: 6 items give 60 degrees.
7. Press the check mark. All the items are added in one undo step.

The red, green and blue arrows show the frame's axes (X or U red, Y or V
green, Z or W blue); the one you chose is longer. Translucent cyan ghosts
show the items that will be created, the first 60 at most. The calculator
can fill Offset and Angle: click the field first.

More: [Frames: choosing the axes](../concepts/frames.md)

<!-- help
group: Model tree
order: 2
tool: createArray
-->
