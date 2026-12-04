# Rotate

Rotates selected geometry elements about a point, or makes an angular array
of them. Works on lines, circles and arcs of the active workplane;
construction lines and circles are left alone.

1. **Select** the elements: click, or box select. They turn orange. Click a
   selected element again to un-select it.
2. **For an array**, type the **total** number of items (the original counts
   as one) and press Enter. Plain Enter means 1: just rotate. The number can
   be typed before or after selecting.
3. Press **Enter** when the selection is complete.
4. Pick the **center** of rotation.
5. Type the **angle** in degrees (counter-clockwise is positive, looking
   down the workplane) and press Enter. A yellow preview shows the result;
   press Enter again to apply, or type another angle. In an array the angle
   is the step between items.

Points can also be typed as `x,y`.

**Example:** six slots round a circle: type `6`, select one slot, Enter,
pick the center, type `60`, Enter, Enter.

Rotate cannot be undone with Ctrl+Z. Middle-click ends the tool.

<!-- help
group: 2D editing
order: 3
tool: rotate
-->
