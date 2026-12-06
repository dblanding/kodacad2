# Shell

Hollows the **active part**, leaving a wall of constant thickness. The
faces you pick are removed (left open).

1. Make the part active (tree: right-click -> Set Active).
2. Select **Create/Modify -> Shell...**.
3. Click the face(s) to remove; they turn **orange**. Box-select adds
   every face inside the box, Ctrl+click on a picked face unpicks it, and
   **Clear** empties the list.
4. Type the wall **Thickness** (the calculator can fill it).
5. Choose the **Wall** side:
   - **Inward**: the outside of the part stays as it is and the wall is
     cut into the inside, so the part keeps its size.
   - **Outward**: the original surface becomes the inside of the wall and
     the part grows by the thickness. A 100 mm cube with 5 mm walls
     becomes 110 mm outside, 100 mm inside.
6. Press the check mark. The dialog stays open, and each Apply is one
   undo step (Ctrl+Z). The cross ends the session.

If the shell fails (a thick wall, an awkward corner), the picks and values
are kept: try a smaller thickness, the other side, or other faces. The
terminal has the details.

<!-- help
group: 3D tools
order: 4
-->
