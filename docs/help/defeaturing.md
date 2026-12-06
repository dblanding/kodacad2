# Defeaturing

Removes a feature (a hole, a pocket, a boss) from the **active part** by
picking its faces.

1. Make the part active (tree: right-click -> Set Active).
2. Select **Create/Modify -> Defeaturing...**.
3. Choose the **Method**:
   - **Remove Hole**: click the hole's cylindrical face.
   - **Manual (pick every face)**: click every face of the feature.
   - **Auto (pick capping face(s))**: click the face capping the feature.
     For a feature open at both ends (a through-hole), also click its other
     capping face.
4. Faces are picked in the viewport and turn **orange**. Box-select adds
   every face inside the box; Ctrl+click on a picked face unpicks it.
5. Press the check mark. The dialog stays open so you can remove one
   feature after another, and each Apply is one undo step (Ctrl+Z). The
   cross ends the session.

Changing the Method clears the picks.

Defeaturing is also the first step for moving a face that is bounded by a
fillet: remove the fillets, move the face (**Move Face**), then fillet
again.

<!-- help
group: 3D tools
order: 7
-->
