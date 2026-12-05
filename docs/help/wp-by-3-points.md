# Workplane: By 3 points

Makes a workplane from three points. The new workplane becomes the active
one.

1. Pick **point 1**: the workplane's **origin**.
2. Pick **point 2**: the direction from point 1 to point 2 is **+W**, the
   workplane's normal.
3. Pick **point 3**: the direction from point 1 to point 3 sets **+U**, the
   horizontal axis of the sketch. It need not be exactly perpendicular to
   W.

Each point may be a **vertex of a part**, or a **catch on the active
workplane** (an endpoint, an intersection, or with Ctrl+Shift a center or
midpoint), so you can build a workplane from lines sketched on the current
one. The three points must not lie in a line. The tool ends by itself when
the workplane is made.

<!-- help
group: Workplanes
order: 3
tool: wpBy3Pts
-->
