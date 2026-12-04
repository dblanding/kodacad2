# Sketching basics

How the 2D tools work in common. Each tool has its own topic.

- **The active workplane.** Every 2D tool draws on the active workplane.
- **Two kinds of element.** *Construction* elements (dashed magenta lines
  and circles) are guides: they give you things to snap to and are never
  used to make a part. *Geometry* elements (black) are the profile that
  Pull and Loft use.
- **Picking a point.** Click where the small catch square shows. By
  default it catches intersections, geometry end points and the origin; a
  click with no catch square does nothing. Hold **Ctrl+Shift** to catch the
  centers of circles and arcs and the midpoints of straight geometry
  instead. Or type the point as `x,y` in the line edit and press Enter.
- **Typed values.** Radii, distances and widths are typed in the line edit
  in the current units (the Units button in the status bar). The
  calculator can supply a value.
- **Tools repeat.** After each result the tool starts again. End it with a
  **middle click**, the **End Operation** button, or RMB -> Clear
  Callback.
- **Help.** While a tool is running, type `?` in the line edit and press
  Enter to come back to its topic.
- **No Undo.** Ctrl+Z does not undo 2D edits. Save the session before
  experimenting.

<!-- help
group: General
order: 1
-->
