# frc-lessons-python

Corbels FRC Programming Lessons in Python: a book that teaches programming FRC robots in Python on
WPILib 2027, on a Romi and then a REV swerve robot, with the code a student types.

- `book/`: the book's pages, in MyST Markdown for Sphinx. `book/WRITING.md` says how a page is
  written.
- `src/frcbook/`: the book's checks.
- `spikes/`: the plan's spikes, each with its own README, not lesson code.

## Checking it

With `uv` and `ninja` installed:

```sh
ninja check
```

builds the book into `book/build/html` and runs the checks. GitHub Actions runs the same on Linux.
