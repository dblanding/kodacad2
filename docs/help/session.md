# Save and Load Session

**File -> Save Session** writes a **.kcad** file holding the 3D model
*and* your workplanes (with their sketches). **File -> Load Session**
brings one back.

**Save Session**
1. Choose **File -> Save Session** and name the file (`.kcad` is added if
   you leave it off).
2. The file is written under a temporary name and swapped into place only
   when complete, so a failed save never damages an existing file.

**Load Session**
1. Choose **File -> Load Session** and pick a `.kcad` file, or a plain
   STEP file.
2. It **replaces the whole 3D document**: whatever was open is gone, and
   the undo history starts empty.
3. A `.kcad` file brings its own workplanes and replaces the ones on
   screen. A plain STEP file has none, so your current workplanes are
   left alone.

**Not saved:** the undo history, display-only face colors (Color Faces...),
a workplane's link to the face it was placed on (it keeps its
position), and the Units setting.

**Save before experimenting with sketches.** Ctrl+Z does not undo
workplane or 2D changes, so the saved `.kcad` is your way back.

More: [Sessions and files](../concepts/sessions-and-files.md)

<!-- help
group: File
order: 1
-->
