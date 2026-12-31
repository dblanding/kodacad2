# Workplane: On face

Makes a workplane lying on a flat face of a part. The new workplane becomes
the active one.

1. **Select the face** the workplane lies on. Its normal becomes the
   workplane's W direction, and the workplane's origin is placed at the
   face's geometric center.
2. **Select a second face**. Its normal sets the workplane's **U**
   direction (the horizontal axis of the sketch). Pick a face that is
   perpendicular to the first, such as the adjacent side of a block.
   If it is parallel to the first (or is the same face), KodaCAD
   says so in the status bar and waits for another face.

The workplane starts with the size of the face and can be positioned
afterwards. The tool ends by itself when the workplane is made.

<!-- help
group: Workplanes
order: 2
tool: wpOnFace
-->
