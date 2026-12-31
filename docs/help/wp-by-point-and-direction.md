# Workplane: Point & Direction

Makes a workplane from a point and the directions of two faces. The new
workplane becomes the active one.

1. Click a **point**: a vertex of a part, or a catch on the active
   workplane. It becomes the workplane's **origin**.
2. Click a **face**: its normal becomes **+W**, the workplane's normal.
3. Click another **face**: its normal becomes **+U**, the horizontal axis
   of the sketch. A face parallel to the first (or the same face) is
   refused with a message; click another.

Unlike *On face*, the origin does not have to lie on the first face, so the
workplane can sit away from the part it was aimed with. The tool ends by
itself when the workplane is made.

<!-- help
group: Workplanes
order: 4
tool: wpByPtDir
-->
