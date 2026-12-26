# Huge files: Accurate Picking

A STEP file with hundreds of parts can take many minutes to display. Much
of that time goes to a display-only step that makes the curved faces of
imported parts (cylinders and cones) pick in the right place.
**Utility -> Accurate Picking** controls that step. It starts **unticked**
each time KodaCAD runs, so a big file shows much sooner.

**While it is unticked**, parts, assemblies and flat faces pick as usual. A cylinder
or cone face of an imported part may highlight in the wrong place, or a
click may miss it. A box selection can also miss a part, or include one it
should not, near curved faces.

**A routine for a huge file**

1. Leave **Utility -> Accurate Picking** unticked, then load or import the
   file.
2. In the tree, untick everything except the sub-assembly you will work on.
3. Choose **Utility -> Refine Picking of Visible Parts**. KodaCAD prepares
   just those parts for accurate picking; the status bar says how many.
4. Work as usual. Tick **Accurate Picking** again if you want every part
   drawn from now on to be prepared this way.

**Things to know**

- The tick only affects parts drawn after you change it. Refine Picking
  deals with the parts already shown.
- A part that has been refined stays refined until you change it (a
  fillet, a move). A changed part is redrawn the way the tick says.
- Hiding a part only switches its picture off, so showing it again is
  quick. A part that was hidden when the file loaded has no picture yet,
  so its first show takes longer; after that it is quick too.
- Moving parts to another assembly does not mesh them again. KodaCAD keeps
  one prepared shape per part definition and every copy of that part shows
  it. The terminal prints a `[cache]` line saying how many parts were
  shown that way and how many had to be prepared from scratch.
- The terminal prints `[redraw]` progress and `[perf]` timing lines on big
  files. Include them if you report a slow case.

<!-- help
group: Utility
order: 2
-->
