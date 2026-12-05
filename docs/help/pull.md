# Pull

Sweeps the active workplane's profile(s) into a solid and **adds it to**
or **removes it from** the active part. The workplane and profile are
always kept; delete them separately if you no longer need them.

1. Make the part active (tree: right-click -> Set Active) and the
   workplane holding the profile active.
2. Select **Create/Modify -> Pull**.
3. Choose **Add Material** or **Remove Material** (Operation).
4. Choose **Linear** or **Angular**, set it up as below, then type the
   distance or angle.
5. Press the check mark. Done is one undo step (Ctrl+Z).

**Linear:** the profile is extruded along the workplane normal (W).
**+W** / **-W** choose the side; **Both** splits the distance equally
about the workplane. Direction follows the Operation (+W to add, -W to
remove) until you choose one yourself.

**Angular:** the profile is revolved about an axis in the workplane.
Click **Pick**, then the axis's **tail** and its **head** (a workplane
catch or a part vertex; they need not be on the part). A positive angle
turns by the right-hand rule about tail -> head; for the opposite
rotation pick the points in the other order. There is no Direction
choice, since the axis direction already fixes it.

An open profile is reported with red markers at its unconnected ends.

<!-- help
group: 3D tools
order: 1
-->
