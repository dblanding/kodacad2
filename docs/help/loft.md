# Loft

Builds one solid through the profiles sketched on every workplane of a
**Workplane Set**, in the set's own order, and **adds it to the active
part**. An empty part becomes the loft; a part that has shape gets the
loft fused in.

1. Make a Workplane Set (Workplane -> Set..., or the tree's Make
   Workplane Set) and sketch **one closed profile** on each workplane.
2. To hollow the loft, also sketch **holes**: closed loops inside the
   outer profile, the **same number** on every workplane (they are matched
   in the order they were drawn).
3. Make the target part active (an empty part is fine).
4. Make one of the set's workplanes active, or select the set (or one of
   its workplanes) in the tree.
5. Select **Create/Modify -> Loft**.

The status bar reports the result; Ctrl+Z undoes it in one step.

**Will not do:** a workplane with no profile, an open chain or two
separate outer profiles; a profile inside a hole (an island); a set with
fewer than 2 workplanes. The status bar says which workplane is at fault.
Cutting holes and fusing run in a separate helper process (a busy box with
**Cancel** appears if they take long).

More: [Workplane Sets](wp-set.md)

<!-- help
group: 3D tools
order: 5
-->
