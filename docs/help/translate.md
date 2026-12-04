# Translate

Moves selected geometry elements, or makes an array of them. Works on
lines, circles and arcs of the active workplane; construction lines and
circles are left alone.

1. **Select** the elements: click, or box select. They turn orange. Click a
   selected element again to un-select it.
2. **For an array**, type the **total** number of items (the original counts
   as one) and press Enter. Plain Enter means 1: just move. The number can
   be typed before or after selecting.
3. Press **Enter** when the selection is complete.
4. Pick the **FROM** point, then the **TO** point. A yellow preview follows
   the cursor. In an array, FROM to TO is the spacing between items.

Points can also be typed as `x,y`.

**Example:** a slot copied 3 times, 20 mm apart: type `4`, select the slot,
Enter, pick two points 20 mm apart.

Translate cannot be undone with Ctrl+Z. Middle-click ends the tool.

<!-- help
group: 2D editing
order: 2
tool: translate
-->
