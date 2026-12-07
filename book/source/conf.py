"""Sphinx configuration for Corbels FRC Programming Lessons in Python.

MyST Markdown and Furo, as the Java book uses, built with -W so a broken link or a missing image
fails the build.
"""

project = "Corbels FRC Programming Lessons in Python"
author = "Mike Stitt"
copyright = "2026, Mike Stitt"

extensions = ["myst_parser"]
myst_enable_extensions = ["attrs_block", "colon_fence", "deflist"]

html_theme = "furo"
html_title = project
# answers/ is each lesson's code, which frcbook.answers writes and the pages include.
exclude_patterns = ["_build", "answers"]
