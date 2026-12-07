# How the book is written

**Status: illustrative.** Written 2026-12-06 for `ftc-claude`'s plan
`.docs/2026-12-06-frc-python-lessons.md`, `frcpy.book`, while the Developer was away. It becomes
controlling at the Developer's agreement.

The Java book's rules hold here: `msb-stitt/ftc31459-26-27-biobuzz`'s `book/WRITING.md` at
`1d8550eb`. The register and the voice belong to `ftc-claude`'s
`.claude/rules/parts/prose-style.md`. What is here is only what differs.

## One book, the student's

There is no mentor edition, so nothing on a page is marked mentor-only, and the Java rules about
what each book shows do not apply.

## The code a student copies is plain Python on RobotPy 2027

The names are RobotPy's own, in snake_case, and the code calls the vendor's API with nothing
between. A code block names the file its code goes in. Each function a student writes has its
types.

## Use PyCharm's, `uv`'s and RobotPy's own words

PyCharm's things by PyCharm's names, such as the Run pane and a run configuration. A command a
student types in a terminal runs through `uv`, as `uv run robotpy sim`.

## Say which simulation a step runs

WPILib's own, which needs nothing but the project, or `mujocobiobuzz`'s server, which a how-to
starts first.

## Running the gate

`ninja check`, from the repository's root, builds the book with every warning an error, and checks
the wrap at 100 columns, the student pages at grade 8 or below, and each page's name, title and
place in the order. It runs the tools' own lint, types and tests too. The Java book's other checks
come here when a page needs them.
