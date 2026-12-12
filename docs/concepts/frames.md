# Frames: choosing the axes for Position and arrays

Some tools need a set of axes to work with: Position needs them for its
gizmo, a linear array needs a direction to run in, an angular array needs
an axis to turn about. They all ask the same question the same way, with a
**Frame** row of three choices: **World**, **Workplane** or **Pick**.

## What a frame is

A frame is an **origin** and three perpendicular axes. Its axes are called
**X, Y, Z** when it is the World, and **U, V, W** otherwise. They are drawn
as red, green and blue arrows (X or U red, Y or V green, Z or W blue), and
the one you chose is drawn longer.

## The three sources

- **World.** The origin and the global X, Y, Z axes.
- **Workplane.** The origin and U, V, W of the **active workplane**.
  The values are copied at the moment you click the radio button.
- **Pick.** You click a piece of geometry and the frame is built from it:

| You click | Origin | W axis |
|---|---|---|
| a flat face | the face's center | the outward normal |
| a cylindrical face | on the cylinder's axis, near the face | the cylinder's axis |
| a circular edge | the circle's center | the circle's axis |
| a straight edge | the edge's midpoint | the edge's direction |

A face that is neither flat nor round is refused. The U axis of a picked
frame is simply some direction perpendicular to W; if you need a particular
one, use a workplane.

## A frame is a snapshot

A Workplane or Pick frame is read once, when you choose it. It does not
follow the workplane or the part afterward. If the active workplane
changes, or the part you picked on moves, **click the radio button again**
(even though it is already checked) to read the current one.

## Where frames are used

- **Position (Part/Asy), Dynamic.** The gizmo sits on the frame, so its
  arrows move along the frame's axes and its rings rotate about them. The
  gizmo stays on the frame after each move, so repeated rotations about the
  same axis need no re-aligning.
- **Create Array, Linear.** The **Direction** is one of the frame's axes.
- **Create Array, Angular.** The **Axis** is one of the frame's axes, and the
  items turn about it **through the frame's origin**. Picking a hub's
  cylindrical face spins the items about the hub.

## Related

- [Workplanes and workplane sets](workplanes-and-sets.md) -- where the
  active workplane's axes come from.
- [The active part (and the active workplane)](the-active-part.md) -- how
  the active workplane is chosen.
- [Parts, instances and the document model](parts-and-instances.md) -- what
  an array creates: shared instances or copies.
