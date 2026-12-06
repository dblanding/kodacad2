# Calculator

An RPN (reverse Polish) calculator with four registers, **X, Y, Z, T**,
in the style of SolidDesigner's. Open it with **Utility -> Calculator**.
Numbers are plain values in the current units (the Units button in the
status bar).

**Using it.** Key in a number (the buttons, or type in a register's
display). **ENTER** pushes it up the stack, then key the next number and
press an operator: `5 ENTER 3 *` gives 15. Operators combine **Y** and **X**
and leave the result in X. **+/-**, **1/x**, **2x**, **x/2**, **x^2**,
**Sqrt x**, **10^x**, **y^x**, **pi** and **mm -> in** / **in -> mm** work
on X. **Sin, Cos, Tan** take degrees; **ASin, ACos, ATan** return degrees.
**STO** and **RCL** keep one number; **R up**, **R dn** and **X<>Y**
rearrange the stack; **<-** deletes the last digit; **CL X** clears X and
**CLR** all four.

**Measuring.** The gray buttons put a measurement into X, in the current
units. Each stays active: measure again, until you end the operation
(middle-click or End Operation).
- **Dist**: click two points (workplane catches or part vertices).
- **Len**: click an edge or a profile line.
- **Rad**: click a circle or arc, 2D or 3D.
- **Ang**: click two lines or straight edges in one plane. In 2D the sign
  follows the workplane (counter-clockwise from the first pick to the
  second).

**Sending a value.** Click a register's button (**T, Z, Y, X**, left of
its display) to send that value:
- to a dialog's number field, if you last clicked in one (the dialog
  comes forward, so Enter or the check mark can follow);
- otherwise to the active tool, as if you had typed it.

<!-- help
group: Utility
order: 1
-->
