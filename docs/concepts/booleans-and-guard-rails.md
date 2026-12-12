# Booleans and their guard rails

A Boolean (Fuse or Subtract) asks OpenCascade to combine two solids.
Usually it answers in a blink. Occasionally the geometry is so awkward that
the calculation runs for minutes, eats all the memory, or returns a wrong
answer. KodaCAD wraps every Boolean in guard rails so that none of these can
hurt your session.

## Which operations are guarded

Every Boolean KodaCAD performs, including the ones hidden inside other
tools:

- **Boolean** itself (Fuse or Subtract).
- **Pull**, because adding and removing material are Booleans underneath.
- **Loft**, for cutting its holes and for fusing onto an existing part.

## What the guard rails do

- **A separate helper process.** The Boolean runs outside the program, so
  a crash inside OpenCascade takes down only the helper, never KodaCAD.
- **A Working box with Cancel.** If the Boolean takes longer than about half
  a second, a box appears showing the elapsed time and the helper's memory
  use. The window stays alive, and **Cancel** stops the calculation.
- **A time limit and a memory limit.** Currently three minutes, and half of
  the computer's memory. When either is exceeded the helper is stopped and
  you get a plain message.
- **A sanity check on the answer.** The volume of the result has to make
  sense: a fuse cannot be smaller than its largest input or larger than
  the two together, and a subtraction cannot be bigger than the blank. A
  result that fails (a part has gone missing, say) is thrown away.

In every one of these cases **nothing changes**: the parts are exactly as
they were.

## When a Boolean is stopped or rejected

The usual cause is geometry that is *almost* degenerate. Two cases come up
again and again:

- **Round parts of exactly equal diameter whose axes cross**, such as
  two equal bars crossing at right angles. The surfaces meet along
  curves OpenCascade cannot resolve reliably.
- **Surfaces that only just touch**, or coincide.

The remedy is the same: change one dimension slightly (a diameter by a
hair), or overlap the parts a little more, then try again.

## What the sanity check does not do

It tests the volume only. A result can pass and still have a defect that
volume does not show, such as a small sliver. It is a net for the failures
that lose whole parts, which are the ones that matter. Its tolerance is
deliberately loose.

## Related

- [Parts, instances and the document model](parts-and-instances.md) -- what
  the parts a Boolean works on are.
