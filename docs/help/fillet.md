# Fillet

Rounds edges of the **active part**.

1. Make the part active (tree: right-click -> Set Active). Without an active
   part the tool refuses before you start.
2. Select **Create/Modify -> Fillet**.
3. Click the **edge(s)** to round. They must belong to the active part; the
   status bar counts them.
4. Type the **radius** in the line edit (in the current units) and press
   Enter.

The fillet is made in one undo step (Ctrl+Z undoes it), and the tool ends.
If the radius is too large for the edges, OpenCascade cannot build the
fillet and the part is left unchanged. The terminal says
`Unable to make Fillet shape. BRep_API: command not done`; try a smaller radius.

To round a corner in a 2D sketch, use **2D Fillet**.

<!-- help
group: 3D tools
order: 2
tool: fillet
-->
