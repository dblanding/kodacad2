# Workplane Sets

A **Workplane Set** groups workplanes so that **Loft** can pass a solid
through the profiles sketched on them, in order. There are two ways to make
one.

**Workplane -> Set...: evenly spaced, parallel workplanes**

1. Make a workplane active: it is the reference.
2. Open **Workplane -> Set...**.
3. Enter **N**, the number of workplanes, and the **spacing** between them.
4. Press Done. N new workplanes, parallel to the reference and offset along
   its **+W** direction by 1, 2, ... N times the spacing, are created and
   placed in a new set. A negative spacing goes the other way. The
   reference workplane itself is not in the set, and the new ones are empty:
   sketch a profile on each.

**Tree -> Make Workplane Set: any workplanes you like**

1. Make the workplanes the way you need them (On face, By 3 points, ...)
   and sketch a profile on each.
2. Select two or more of them in the tree (Ctrl or Shift click), then
   right-click one and choose **Make Workplane Set**.
3. The members go into the set in the order they were created, which is the
   order Loft uses. A workplane that belonged to another set is moved.

Use the first way for a stack of parallel sections, the second when the
workplanes are not in a regular pattern.

More: [Workplanes and workplane sets](../concepts/workplanes-and-sets.md)

<!-- help
group: Workplanes
order: 5
tool: makeWpSet
-->
