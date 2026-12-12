# Boolean

Combines the **active part** (the *blank*) with one or more other parts
(the *tools*).

1. Make the blank the active part (tree: right-click -> Set Active).
2. Select **Create/Modify -> Boolean...**.
3. Choose **Fuse** or **Subtract**.
   - **Fuse** joins every tool into the blank, giving one part.
   - **Subtract** removes each tool's volume from the blank. A tool that does
     not overlap the blank changes nothing.
4. Pick the **tools**: select parts in the tree (Ctrl/Shift-click) or
   box-select them in the viewport. Selecting an assembly row picks all
   of its parts.
5. Tick **Keep Tool** if you want them to survive; otherwise they are
   consumed (removed from the assembly).
6. **Merge Seams** (on by default) merges faces that the join split into
   pieces of one surface.
7. Press the check mark. One undo step (Ctrl+Z) restores everything.

More: [Booleans and their guard rails](../concepts/booleans-and-guard-rails.md)

<!-- help
group: 3D tools
order: 6
-->
