# Tutorial: Framing a Roof Valley (`rafters.stp`)

A roof valley is a hard place to frame. Where two roof planes meet in an
inside corner, every short rafter (a *stub*, or jack rafter) must end in a
**compound-angle cut**: one angle for the slope of the roof and another for
the 45-degree line of the valley. On paper that is a trigonometry problem,
repeated for every rafter. In KodaCAD it is a click sequence: tell the
stub's end face to **align to** the valley's side face, and the cut is
worked out for you.

This tutorial uses a partly framed roof (`rafters.stp`) to teach two
things that are worth learning together:

1. **Shared instances and copies.** Most of the rafters are identical, so
   they are *shared instances* of one part; the valley stubs all end
   differently, so each is its own *copy*. Choosing between them is the
   modeling decision this roof is built on.
2. **Move Face -> To Face**, used to cut the compound angle on each stub.

## What you'll need

A fresh (empty) KodaCAD session. `rafters.stp`, in this folder, is the
roof. Its parts, in inches (the model itself is in millimeters):

| Part | Size |
|------|------|
| plates | 2x6 (1.5 x 5.5) |
| ridge beams | a pair of 2x10 |
| valleys | 2x10 |
| rafters and stubs | 2x8, on 16-inch centers (406.4 mm) |

The roof pitch is 8 in 12. The main roof and the wing roof meet at 90
degrees, so there are two valleys.

## What this exercises

The assembly tree and **Utility -> XDE Label Hierarchy...**, to see which
parts are shared; **Set Active**; **Create Array** with **Share** and with
**Copy**; **Create/Modify -> Move Face...** in **To Face** mode, with a
tilted target; Undo. See [Aligning one face to another](../../docs/concepts/aligning-faces.md)
for what To Face does and does not do, and [The active
part](../../docs/concepts/the-active-part.md) for Set Active.

---

## Step 1 -- Load the roof and look at its structure

> **[SCREENSHOT r0.png]** The whole roof in an isometric view: the main
> roof with its ridge, the wing roof crossing it at 90 degrees, and the two
> valleys. Hide nothing.

**File -> Import STEP**, and choose `rafters.stp`.

Expand the tree. The roof assembly (`roof-asy_1`) holds the main roof
(`main-roof_1`), the wing roof (`wing-roof_1`), and the two valleys
(`valley_1`, `valley_2`). The main roof holds its plates, its ridge, and
two groups of rafters:

* `full-rafters_1` -- the rafters that run the full distance from the ridge
  to the plate. There are 33 of them.
* `valley-rafters_1` -- the rafters on each side of the valley that stop
  against it: nine complete ones (`rafter_30` to `rafter_38`) and a row of
  uncut stubs (`rafter_39` to `rafter_48`).

*Exercises: STEP import; the assembly tree.*

## Step 2 -- Which parts are shared, and which are copies

> **[SCREENSHOT r1.png]** **Utility -> XDE Label Hierarchy...** with
> `full-rafters_1` and `valley-rafters_1` both expanded, showing the
> `=>` column: the same label on every full rafter, a different label on
> each valley rafter.

Open **Utility -> XDE Label Hierarchy...**. Each line is one part in the
tree, and after the `=>` is the label it refers to. Compare the two groups:

* Every rafter under `full-rafters_1` ends in the **same** label, `=> 0:1:1:10`.
  They are *instances* of one rafter. Change that rafter and all 33 change,
  and the file stores its shape only once. That is exactly right for rafters
  that really are identical.
* Every rafter under `valley-rafters_1` ends in a **different** label
  (`=> 0:1:1:12`, `=> 0:1:1:13`, ...). Each is a part of its own, a *copy*.
  Changing one changes nothing else.

The rule of thumb: **share what is identical, copy what will be edited
one at a time.** Each valley stub is cut differently, so if the stubs were
shared instances, trimming one would trim them all.

*Exercises: telling shared instances from copies.*

## Step 3 -- A finished valley, for reference

> **[SCREENSHOT r2.png]** Close view of the finished side of one valley:
> `rafter_30` to `rafter_38` seated against the valley, with the stagger of
> their ends visible.

`rafter_30` to `rafter_38` are already cut and form one complete sloped
area. Look at it before cutting your own: each stub ends flat against the
side of the valley, and each end is a compound-angle cut. The next steps
produce this same result for the stubs `rafter_40` to `rafter_48` on the
other side of `valley_2`.

## Step 4 -- How the stubs were made: a linear array of copies

> **[SCREENSHOT r3.png]** The Create Array dialog open on a stub with
> Linear, Copy, the offset and the preview ghosts showing.

The ten stubs `rafter_39` to `rafter_48` came from one stub and a
**Create Array**: right-click the stub in the tree and choose
**Create Array...**, then

* **Linear**, **Copy** (not Share: each stub will be edited separately),
* **Number** 10 (the total, the original included) **[CONFIRM: number and direction]**,
* a **Direction** along the ridge and an **Offset** of 406.4 mm, the 16-inch
  spacing. The Calculator can fill the field: click **Offset**, then enter
  `16 * 25.4`.

You do not need to repeat this here; the stubs are already in the file. The
full rafters were made the same way with **Share**, which is why they all
point at one part.

`rafter_39` is not needed and is deleted: it sits exactly where the wing
roof's ridge beam is, so nothing can rest there. Select it in the tree and
delete it.

*Exercises: Create Array, Linear, Copy versus Share.*

## Step 5 -- Cut the first stub to the valley

> **[SCREENSHOT r4.png]** `rafter_48` with its end face orange and
> `valley_2`'s side face cyan, the Move Face dialog open with **To Face**
> ticked, and the tilt preview showing.

Work from `rafter_48`, the stub nearest the corner, and move outward.

1. Right-click `rafter_48` in the tree and choose **Set Active**.
2. Open **Create/Modify -> Move Face...**.
3. Click the **end face** of the stub that faces the valley (the lower end
   of the rafter). It turns **orange**.
4. Tick **To Face**, press **Pick**, and click the side face of `valley_2`
   that the stubs meet. It turns **cyan**.

The preview shows the stub's end swung onto the valley face, and the
dialog reports the angle: **53.96 degrees** on this roof. You did not
have to calculate it. It is the angle between the stub's square end and the
valley's vertical side, and you can check it by hand:

> cos(angle) = cos(roof slope) x cos(45 degrees)

with roof slope = atan(8/12) = 33.69 degrees, which gives 53.96 degrees.
The roof slope covers the pitch, the 45 degrees covers the valley's
direction in plan. That is the compound angle.

Click **✔** (Apply). The stub now ends flat against the valley, and
everything beyond the cut is gone. **Ctrl+Z** takes it back, and Apply is
one undo step.

*Exercises: Set Active; Move Face -> To Face with a tilted target; the
tilt preview; Undo.*

## Step 6 -- Cut the rest, each one against the last

> **[SCREENSHOT r5.png]** `rafter_47` active, its end face orange and the
> just-cut end of `rafter_48` as the cyan target, in the same view as Step 5.

The next stub does not need the valley as its target. The end you just
cut lies in the same plane as the valley's side, so it is just as good a
target, and it is next to the stub you are working on, so **the view never
has to change**.

1. Close the Move Face dialog (**✖**), right-click `rafter_47` in the tree
   and choose **Set Active**, and open **Move Face...** again. (The dialog
   names the active part when it opens and does not update that name later,
   so a dialog left open would still show `rafter_48`.)
2. Click the end face of `rafter_47`; it turns orange.
3. Tick **To Face**, press **Pick**, and click the end face you cut on
   `rafter_48`.
4. Check that the angle is again **53.96 degrees**, then Apply.

Repeat for `rafter_46`, `rafter_45`, and on down to `rafter_40`, each one
targeting the stub before it.

> **[SCREENSHOT r6.png]** The finished side: `rafter_40` to `rafter_48`
> all seated against `valley_2`, matching the finished side from Step 3.

**Why not just select all the stubs and cut them at once?** A tilt works on
one picked plane at a time, and Move Face edits one part at a time, so each
stub is its own Set Active, pick and Apply. That is why they have to be
copies.

*Exercises: using a part you just edited as the next target.*

## Step 7 -- Practice: the wing roof

> **[SCREENSHOT r7.png]** The wing roof with its two empty sloped areas
> marked, valley-rafters still missing.

The wing roof (`wing-roof_1`) has no valley rafters yet, so two sloped
areas, one on each side of its valleys, are still open. Frame them the
same way:

1. Copy a stub with a **Linear** array, **Copy**, at **406.4 mm**.
2. Cut each stub to its valley with **To Face**, the first against the
   valley and the rest each against the one before.

The result will look just like the finished side of the main roof. Which
parts should be shared and which copied? The ones you edit one at a time
are copies.

---

## Notes for whoever runs this next

* **Why a copy cannot be a shared instance here.** A modification is made
  on the part the instances all point to (the *prototype*), so every
  instance shows it. Every stub is trimmed differently, so each needs a
  part of its own.
* **The Move Face dialog and Set Active.** The dialog shows the name of
  the active part as it was when the dialog opened, and does not change it
  when you set another part active. Close and reopen the dialog after each
  Set Active, as the steps above do, so its header is right.
* **The angle is the same for every stub** because every stub has the same
  square end, and each target lies in the same vertical plane (the valley's
  side), so only the position changes, not the angle.
* **If a tilt is refused.** A face bounded by a fillet cannot be tilted,
  and the tilt is limited to 80 degrees. Neither applies to this roof;
  see [Aligning one face to another](../../docs/concepts/aligning-faces.md).
* If any menu label, dialog control name or message has drifted from what
  is written here, fix it in this document directly. Catching that drift
  is exactly what this tutorial is for.
