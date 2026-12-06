# Import and Export STEP

**File -> Import STEP** *adds* a STEP file to the model you are building.
**File -> Export STEP** writes the model out for other CAD programs.

**Import STEP**
1. Choose **File -> Import STEP** and pick the file.
2. It appears as a new component under `/`, alongside what is already
   open, ready to be positioned (Position -> Part/Asy) or dragged into an
   assembly in the tree.
3. One undo step (Ctrl+Z) removes it again.

To pick up where a previous session left off, use **Load Session**
instead: Import adds, Load replaces.

**Export STEP**
Writes the 3D model alone, as a plain STEP file. No workplanes are
included; for those, use **Save Session**.

To write just one assembly or part to its own STEP file, right-click it in
the tree and choose **Save as STEP (at origin)...**. It is saved with its
own frame at the origin.

More: [Sessions and files](../concepts/sessions-and-files.md)

<!-- help
group: File
order: 2
-->
