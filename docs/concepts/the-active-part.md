# The active part (and the active workplane)

KodaCAD works on **one part at a time**, the *active part*. The tools that
change a part, such as Pull, Fillet, Chamfer, Shell, Loft, Boolean,
Defeaturing and Move Face, always act on it. Your sketching likewise happens
on one *active workplane*. This page explains both.

## Setting and seeing it

In the model tree, right-click a part and choose **Set Active**. Its row
is shaded **gold**. The active workplane's row is shaded **light green**.
(An assembly can also be made active and is shaded light blue, but the
modeling tools act on the active *part*.)

You rarely need to do it by hand, because KodaCAD makes the likely choice
active for you:
- a part you create with **Create Empty Part** becomes active;
- a part you have just changed (Pull, Fillet, Loft, a Boolean's result)
  stays or becomes active, ready for the next operation;
- a workplane you have just made becomes active.

If a tool needs an active part and there is none, it says so before you
have picked anything: "No Active Part", with a reminder to use Set Active.
Tools that act on what you right-click instead (Create Array, Set Color,
Delete) do not need one.

## What the active part is

It is the **part itself**, not one place where it appears. A part used in
several places (a shared instance, such as the bolts of an assembly) is
still one part, so a fillet on the active part shows in every instance. To
change just one, make an independent copy first (Copy Part in the tree).

## When it is cleared

- **Undo and Redo** clear it, because the parts may have been rebuilt. If
  the same part still exists afterwards, KodaCAD makes it active again.
- **Load Session** starts with nothing active.

## The active workplane

The active workplane is where the 2D tools draw, where **Pull** takes its
profile from, and what **View by Curr WP** looks down. Making another
workplane active while a 2D tool is running ends that tool (its state
belonged to the old workplane); pick the tool again to continue on the new
one.

## Related

- [Workplanes and workplane sets](workplanes-and-sets.md) -- what a
  workplane is and how a set groups them.
- [Writing and organizing the docs](../WRITING_DOCS.md) -- where this page
  sits and why.
