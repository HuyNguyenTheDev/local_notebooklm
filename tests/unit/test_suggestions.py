import pytest

from backend.ai.agents.suggestions import SuggestionFilter, split_suggestions

BLOCK = "<next_questions>\nWhy?\nHow?\n</next_questions>"


@pytest.mark.parametrize("size", [1, 2, 7, 1000])
@pytest.mark.parametrize(
    ("text", "shown"),
    [
        (f"An answer.\n\n{BLOCK}", "An answer.\n\n"),
        ("No suggestions.", "No suggestions."),
        ("1 < 2 and <b>bold</b> <next", "1 < 2 and <b>bold</b> <next"),
        ("<<next_questions>\nWhy?", "<"),
    ],
)
def test_the_block_is_never_shown_however_the_text_is_cut(text, shown, size):
    suggestions = SuggestionFilter()
    parts = [suggestions.feed(text[n : n + size]) for n in range(0, len(text), size)]

    assert "".join(parts) + suggestions.finish() == shown


def test_text_without_a_tag_is_not_held_back():
    assert SuggestionFilter().feed("Hello ") == "Hello "


@pytest.mark.parametrize(
    ("block", "questions"),
    [
        (BLOCK, ["Why?", "How?"]),
        ("<next_questions>\n- Why?\n2. How? [c1]\n\n3) When?", ["Why?", "How?", "When?"]),
        ("<next_questions>A?\nA?\nB?\nC?\nD?</next_questions> bye", ["A?", "B?", "C?"]),
        (f"<next_questions>\n{'x' * 201}\n2024 was good?", ["2024 was good?"]),
        ("", []),
    ],
)
def test_questions_are_cleaned_up(block, questions):
    assert split_suggestions(f"An answer.\n\n{block}") == ("An answer.", questions)
