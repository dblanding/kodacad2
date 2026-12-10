# Units: what you see and what is stored

KodaCAD keeps every length in **millimeters**, always. The **Units**
setting changes only how lengths are *shown and typed*. This is how most
CAD programs work: one fixed internal unit, and a conversion layer in front
of it.

## The setting

The **Units** button at the right of the status bar shows the current
units. Click it to choose **mm**, **in**, **ft** or **m**. The setting is
not part of the model and is not saved with it. KodaCAD starts in
millimeters, and only you change the setting: loading a session never
changes it, whatever units you were using when the session was saved.

| Unit | Millimeters per unit |
|------|----------------------|
| mm | 1 |
| in | 25.4 |
| ft | 304.8 |
| m | 1000 |

Pick whatever suits the job: inches for lumber, millimeters for a machined
bracket, feet or meters for a building. The model does not change when you
switch, only the numbers you see and type.

## What follows the setting

Everything you type or read as a **length**:

- distances and offsets in dialogs (Move Face, Pull, Fillet, Chamfer, Shell,
  Create Array, Position);
- sketch coordinates and measurements, and the Calculator's measuring
  buttons;
- areas and volumes shown in a preview, in the square or cubic version of the
  current unit (Move Face reports its volume change in cubic inches when the
  units are inches).

A number means whatever the units are **when it is used**, so set the units
first, then type.

## What does not

- **Angles** are always degrees.
- **Ratios and counts**, such as the Number in an array.
- **The model itself.** Changing units never moves or resizes anything, and
  an edit made in inches is exactly the same edit if you make it in
  millimeters: a 2x8 rafter is 1.5 in thick, or 38.1 mm.

## STEP files

KodaCAD writes STEP files in millimeters, and the file says so. A STEP
file from another program is converted to millimeters when it is
imported, whatever units it was written in. **[CONFIRM: imported file
units]** So the Units setting never has to match a file, and importing a
file in inches does not make the model 25.4 times too big.

## Gotchas

- **Typed arithmetic is in the current units.** To space rafters 16 inches
  apart while working in millimeters, the Calculator can do the
  conversion: `16 * 25.4`, which is 406.4. With the units set to inches
  you just type 16.
- **Terminal messages are for developers** and may show millimeters
  whatever the setting.
- **Large models.** Feet or meters keep numbers short; the workplane label
  stays a sensible size at any scale.

## Related

- [Sessions and files: .kcad, STEP, Load, Import](sessions-and-files.md)
  -- how a model is saved and read back.
- [Writing and organizing the docs](../WRITING_DOCS.md) -- where this page
  sits and why.
