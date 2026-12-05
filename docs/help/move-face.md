# Move Face

Moves faces of the **active part** along their outward normal. The
neighbouring faces are extended or trimmed to follow.

1. Make the part active (tree: right-click -> Set Active).
2. Select **Create/Modify -> Move Face...**.
3. Click the face(s) to move; they turn **orange**. Box-select picks
   several, Ctrl+click on a picked face unpicks it, **Clear** drops all.
4. Type the **Distance**. **+** adds material (grows a boss, narrows a
   slot or hole); **-** removes it (widens a slot or hole). With **Live
   Preview** ticked, a ghost shows the result as you type.
5. Press **Apply**. The dialog stays open for the next move, and each
   Apply is one undo step (Ctrl+Z). **Done** ends the session.

**Colors.** *Orange*: picked. *Yellow*: also moves, because it is tangent
to a picked face (pick one wall of a slot and the other wall and the
round end follow it). *Red*: a suspect narrow face; the advice is in
this window.

**To Face.** Instead of typing a distance, tick **To Face**, pick the
face to move (while it is ticked a plain click replaces the previous
pick), press **Pick** and click the **target** face (any part; it
turns cyan). The distance needed to reach it is filled in. A parallel
plane or a coaxial cylinder works. A target plane that is not parallel
tilts the one picked plane onto it, and no distance is used. It is a
one-time move, not a lasting constraint.

**Will not do:** faces bounded by fillets (blends). Remove them first
(Defeaturing), move the face, then fillet again. A move that would erase
a face is refused, and a refused move changes nothing.

More: [Aligning one face to another](../concepts/aligning-faces.md)

<!-- help
group: 3D tools
order: 8
-->
