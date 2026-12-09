"""Test syntax checking without executing submitted source code."""

import pytest

from syntax_checker import check_syntax


@pytest.mark.parametrize(
    "source",
    [
        "",
        "value = 3\nprint(value)\n",
        'raise RuntimeError("This code must not run")\n',
    ],
)
def test_accepts_valid_source_without_execution(source: str) -> None:
    result = check_syntax(source)

    assert result.is_valid is True
    assert result.message == "No syntax errors found."
    assert result.line is None


@pytest.mark.parametrize(
    ("source", "expected_line"),
    [
        ("value = 1\nif value > 0\n    print(value)\n", 2),
        ("if True:\nprint('hello')\n", 2),
        ("print('hello'\n", 1),
        ("return 42\n", 1),
    ],
)
def test_reports_syntax_error_with_line(
    source: str,
    expected_line: int,
) -> None:
    result = check_syntax(source)

    assert result.is_valid is False
    assert result.message
    assert result.line == expected_line


def test_reports_null_character_without_inventing_a_line() -> None:
    result = check_syntax("value = 1\n\x00")

    assert result.is_valid is False
    assert result.message
    assert result.line is None