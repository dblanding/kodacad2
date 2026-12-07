# Workplanes and workplane sets

A **workplane** is a flat sheet in 3D space where you sketch. A
**Workplane Set** is an ordered group of them, which Loft passes a solid
through.

## A workplane

Every workplane has an **origin** and three directions: **U** and **V** lie
in the plane, and **W** is the normal. They form a right-handed set, so V
is W turned toward U. Everything you sketch is stored in the workplane's own
(u, v) coordinates, so **a sketch travels with its workplane**: reposition
the workplane and the profile goes with it, unchanged.

A sketch holds two kinds of element. *Construction* elements (dashed
magenta) are guides to snap to and are never used to make a part.
*Geometry* elements (black) form the **profiles** that Pull and Loft use.

Four ways to make a workplane, all under the **Workplane** menu:
- **At Origin, XY Plane**: U, V and W along X, Y and Z.
- **On face**: on a face of a part, with its origin at the face's
  geometric center and W along the face's normal; a second face's normal
  sets U.
- **By 3 points**: an origin, a point along +W and a point along +U.
- **Point & Direction**: a point, then two faces whose normals give W and U.

**Position -> Workplane** later moves an existing one onto a face.

## Scaffolding, not part of the model

Workplanes are construction scaffolding rather than the model. They are not
in the 3D document, so they are not in STEP files or in Undo and Redo, and
they are saved only in a session (`.kcad`) file. The checkbox beside one
in the tree shows or hides it, and that is saved too.

## A workplane set

A set has members **in order**, the order the workplanes were created, and
that order is the order Loft passes through them. A workplane belongs to at
most one set; adding it to a new set moves it out of the old one.

There are two ways to make a set:
- **Workplane -> Set...** makes N new parallel workplanes, evenly spaced
  from the active workplane along its +W (a negative spacing goes the other
  way). They start empty, for you to sketch on. It needs an active
  workplane to measure from.
- **Make Workplane Set** (tree: select two or more workplanes, right-click)
  groups workplanes you already have, in any arrangement.

A set appears as its own node in the tree. **Deleting the set deletes every
workplane in it** (after asking). Deleting one member just removes it, and
a set left with no members disappears.

## Related

- [The active part (and the active workplane)](the-active-part.md) -- which
  workplane your sketching goes onto.
- [Sessions and files](sessions-and-files.md) -- what a `.kcad` file holds.
- [Undo and Redo](undo-redo.md) -- why workplanes are outside it.
- [Writing and organizing the docs](../WRITING_DOCS.md) -- where this page
  sits and why.
