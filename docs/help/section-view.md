# Section view: cut the display open with the Clipping controls

Slices the display with a plane along X, Y or Z so you can see inside a
part, for example to check that a shell has the wall you meant. It changes
only what is displayed; the model is not touched. The controls are the
**Clipping** table in the right-hand toolbar, below the 2D tools: one row
for each of X, Y and Z, with three columns.

1. Tick **Dir** in a row to show the section along that axis. The cut face
   is filled in so the wall shows as solid material. With no **Dir** box
   ticked you are back to the normal view.
2. Tick **Rev** to cut away the other side of the plane. **Rev** is
   available only while **Dir** is ticked, and unticking **Dir** resets it.
3. Tick **Pos** to get a handle on the plane, then drag the handle along
   its axis to move the cut. **Pos** is available only while **Dir** is
   ticked, and only one row can have it ticked at a time. The handle starts
   at the middle of the parts that are showing.
4. Untick **Pos** when you are done dragging.

You can tick **Dir** in two or three rows at once. A point stays visible only
if it is on the kept side of every ticked plane, so two planes cut away a
quarter of the space and three planes cut away an eighth.

KodaCAD remembers where you left each plane, even after you untick and tick
its **Dir** again.

More: [Sketching a Jack-o'-Lantern](../../tutorials/jack/README.md) -- Step 5
checks a shelled part with a section view.

<!-- help
group: Views
order: 2
-->
