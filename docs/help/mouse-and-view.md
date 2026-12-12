# Mouse and view

Moving around the model with the mouse.

| Gesture | What it does |
|---|---|
| **MMB drag** | orbit |
| **Ctrl + MMB drag** | pan |
| **Shift + MMB drag** | zoom |
| **MMB drag near the edge** (the outer ring) | spin about the line of sight, like turning a map |
| **Mouse wheel** | zoom |
| **LMB click** / **LMB drag** | select / box-select |
| **MMB click** (no drag) | end the current operation |
| **RMB click** | opens the viewport menu |

**Viewport menu (RMB click)**
- **Fit**: fit everything in the window.
- **View by Curr WP**: look straight down the active workplane, U to the
  right. Works in the middle of an operation too.
- **Level View (Z up)**: roll the view so Z points up the screen again.
- **Select Mode**: Vertex, Edge, Face, Shape or Neutral. A holdover from
  the early days: the tools choose the mode they need, so you rarely
  need it.
- **Clear Callback**: the same as End Operation.

**View cube (corner of the viewport).** Click a face, an edge or a corner
of the cube to look from that direction. The view turns but is not
re-fitted; use **Fit** for that. During some operations the view cube is
not responsive; ending the operation restores its normal operation. **View
by Curr WP** also works in the middle of an operation (it needs an
active workplane).

More: [Selecting and organizing groups of parts](../concepts/selecting-groups.md)

<!-- help
group: Views
order: 1
-->
