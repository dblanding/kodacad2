# Chamfer

Cuts the corner off edges of the **active part**, with equal distances
along both faces.

1. Make the part active (tree: right-click -> Set Active). Without an active
   part the tool refuses before you start.
2. Select **Create/Modify -> Chamfer**.
3. Click the **edge(s)** to chamfer. They must belong to the active part;
   the status bar counts them.
4. Type the **distance** in the line edit (in the current units) and press
   Enter.

The chamfer is made in one undo step (Ctrl+Z undoes it), and the tool ends.
If the distance is too large for the edges, OpenCascade cannot build the
chamfer and the part is left unchanged. The terminal says
`Unable to make Chamfer shape. BRep_API: command not done`; try a smaller distance.

<!-- help
group: 3D tools
order: 3
tool: chamfer
-->
