from frcbook import order, reading, wrap


def test_a_line_over_100_columns_is_reported_with_its_width() -> None:
    text = "short\n" + "word " * 21 + "\n"
    assert wrap.violations(text) == [(2, 105)]


def test_tables_fences_and_one_long_token_are_exempt_from_the_wrap() -> None:
    long = "x" * 120
    text = f"| {'a ' * 60}|\n```\n{'b ' * 60}\n```\n{long}\n"
    assert wrap.violations(text) == []


def test_a_short_paragraph_is_not_scored() -> None:
    assert reading.grade("The robot drives.") is None


def test_a_hard_paragraph_scores_above_grade_8_and_a_plain_one_does_not() -> None:
    hard = (
        "Notwithstanding the aforementioned considerations, the instantaneous configuration of "
        "the holonomic drivetrain necessitates simultaneous computation of individual module "
        "velocities, orientations, and accelerations, thereby demanding considerable "
        "computational sophistication from inexperienced programmers."
    )
    plain = (
        "Push the left stick forward. The robot drives forward. Let go of the stick. The robot "
        "stops. Now push the stick back. The robot drives back to where it started."
    )
    assert (reading.grade(hard) or 0.0) > reading.THRESHOLD
    assert (reading.grade(plain) or 99.0) <= reading.THRESHOLD


def test_paragraphs_skip_fenced_code_and_headings() -> None:
    text = "# 003 welcome\n\nOne line.\nTwo lines.\n\n```python\nx = 1\n```\n"
    assert list(reading.paragraphs(text)) == [(3, "One line. Two lines.")]


def test_a_title_starts_with_its_number_and_type() -> None:
    assert order.title_problem("l020", "020 lesson: read the sticks") == ""
    assert order.title_problem("b003", "003 welcome") == ""
    assert order.title_problem("l020", "020 read the sticks") != ""
    assert order.title_problem("b003", "003 ") != ""


def test_the_front_page_lists_pages_in_number_order() -> None:
    good = "```{toctree}\n:caption: a\n\ntasks/b003\ntasks/l020\n```\n"
    bad = "```{toctree}\ntasks/l020\n```\n```{toctree}\ntasks/b003\n```\n"
    assert order.order_problems(good) == []
    assert order.order_problems(bad) == [
        "source/index.md: `tasks/b003` comes after a page numbered 020"
    ]
