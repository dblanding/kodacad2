# Aligning one face to another (Move Face: To Face)

In direct modeling you reshape a part by moving its faces, with no feature
history to edit. The most natural request is rarely "move this face 3 mm";
it is "make this face line up with that one". **To Face** is that move:
point at the face to move and at the face it should meet, and KodaCAD
works out the rest.

## What it does

The face to move belongs to the active part. The **target** face can be on
any displayed part, including one that has been moved or rotated; the two
faces are compared where they really are in the model, not in each part's
own frame.

| Face to move | Target | Result |
|--------------|--------|--------|
| plane | parallel plane | the face moves along its normal until it lies in the target plane |
| cylinder | coaxial cylinder | the radius changes to the target's (a hole or boss grows or shrinks to match) |
| plane | tilted plane | the face swings about the line where the two planes meet until it lies in the target plane |

In every case the neighbouring faces are extended or trimmed to follow,
exactly as when Move Face moves a face by a typed distance. The gap is
signed the same way: a face that has to move outward adds material, one
that has to move inward removes it.

It is a **one-time move, not a constraint.** KodaCAD does not remember that
the two faces were aligned; if the target moves later, the face stays where
it was put.

## Using it

Open **Create/Modify -> Move Face...**, then:

1. Click the face to move; it turns orange.
2. Tick **To Face**, press **Pick** and click the target face; it turns cyan.
3. A parallel or coaxial target fills in the **Distance** (you can still
   edit it), and the usual live preview appears. A tilted target shows a
   preview of the tilted face instead, with no distance.
4. Press **Apply**. The target is cleared, so the next face starts fresh.

While **To Face** is ticked, a plain click replaces the face you picked
(Ctrl+click still unpicks, and a box select still picks several). After a
target is set, the **Pick** button reads **Change**; press it to choose a
different target. Unticking **To Face** clears the target and any pending
tilt preview.

## How a tilt works

A distance moves a face straight along its normal, which can never make it
lie in a tilted plane. A tilt instead rotates the face about its **hinge**,
the straight line where the face's plane and the target plane meet, by the
angle between the planes, like a door about its hinge. If the hinge crosses
the face, part of it rises and part of it sinks, and the preview shows
material added on one side and removed on the other. The hinge may also lie
well outside the part.

The tilt uses OpenCascade's draft operation. KodaCAD checks the answer
before showing it, and refuses a result that is not a valid solid, that has
a different number of faces, or whose face did not end up in the target
plane.

## What it will not do

Faces move; none appears or disappears. That rule keeps the result
predictable, and it explains most of the limits:

- **A move that would erase a face is not supported.** A counterbore wall
  moved inward by exactly the width of its flat shoulder would leave a
  face of zero width, and OpenCascade cannot build that as a valid solid.
  Move by a little less.
- **A face bounded by a fillet or other blend cannot be tilted.** The
  message is "The tilted result was not a valid solid." Remove the blend
  first (Defeaturing), tilt the face, then fillet again.
- **Planes and coaxial cylinders only.** Any other pair gets a message
  saying so.
- **A tilt works on one picked plane at a time, and by at most 80 degrees.**
  To reach a steeper angle, tilt in steps; keep an eye on the neighbouring
  faces, which a steep tilt can use up.
- **Several picked faces moved by a distance must all be the same distance
  from the target**, or KodaCAD says they would each have to move a
  different amount.
- **The target cannot be a face that moves with the picked ones** (a face
  tangent to a picked face), because the gap would have no meaning.

A refused move changes nothing: the part is altered only when you press
Apply. Unlike Booleans, the tilt is not run in a separate helper process,
so it has no time limit or Cancel; on ordinary parts it takes a fraction
of a second.

## Related

- [Writing and organizing the docs](../WRITING_DOCS.md) -- where this page
  sits and why.
