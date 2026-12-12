# Color: what is saved and what is only display

KodaCAD colors things in several ways, and they differ in one important
respect: whether the color is **saved with the model**.

## Saved colors

These are written into the document. They survive Save and Load, and other
CAD programs see them in an exported STEP file.

- **Set Color...** gives a part a color of your choosing.
- **Paint with Pen Color** gives a part the color currently held by the
  pen (see below). It is the same as Set Color, only faster.

Both act on **every selected part** when you right-click one of several
selected rows in the Tree.

## Display-only colors

These exist for this session only and are not saved:

- **Color Faces (display only)...** colors individual faces of any
  displayed part, to help you see what you are working on.
- **Set Transparent** and **Set Opaque** change how a part is displayed.

## The pen

Matching an existing color by eye in the color picker is slow. Instead,
right-click a part and choose **Take Color as Pen**. The status bar shows
a swatch of the color and its hex value. Then right-click any other part
(or one of a group of selected parts) and choose **Paint with Pen Color**.

The pen itself is **not saved**: it is empty at the start of each session,
and the status bar says "Pen: none" until you take a color.

## Related

- [Selecting and organizing groups of parts](selecting-groups.md) -- how to
  select many parts to color at once.
- [Sessions and files: .kcad, STEP, Load, Import](sessions-and-files.md) --
  what a saved session holds.
