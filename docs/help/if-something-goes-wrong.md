# If something goes wrong: what to send

If KodaCAD stops unexpectedly, or an operation fails, a few details make it
much easier to find the cause.

A crash closes the terminal along with the program, so KodaCAD also writes
crash information to **kodacad-crash.log**, next to `kodacad.py`.

1. Open `kodacad-crash.log` in any text editor. Each run adds a start-up
   line (`=== KodaCAD started ... ===`); the last block (before the next
   start-up line) is the crash.
2. Open an Issue on GitHub and attach that file. Say which KodaCAD version
   it was (it is in the title bar) and what you were doing, and attach the
   STEP file too if you can share it.
3. If an operation failed without a crash, copy the message from the status
   bar or the terminal into the Issue.

The log is ignored by git and can be deleted at any time; KodaCAD creates it
again at the next start.

<!-- help
group: General
order: 3
-->
