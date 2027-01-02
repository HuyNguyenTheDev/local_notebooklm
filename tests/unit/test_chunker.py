import re
from pathlib import Path

import pytest

from backend.ai.rag.chunking import searchable_text, split_pages
from backend.core.config import get_settings

FIXTURE = Path(__file__).parents[1] / "fixtures" / "efficientnet_extract.txt"


@pytest.fixture(autouse=True)
def chunk_size(monkeypatch):
    monkeypatch.setattr(get_settings(), "chunk_size", 1024)


def sentences(count, word="Point"):
    return " ".join(f"{word} {n} explains one more detail of this part." for n in range(count))


@pytest.mark.parametrize("text", ["", "   ", "\n\n"])
def test_blank_text_produces_no_chunks(text):
    assert split_pages([text]) == []


def test_word_hyphenated_across_lines_is_rejoined():
    assert split_pages(["we sys-\ntematically study"])[0].content == "we systematically study"


def test_blank_line_keeps_paragraphs_separate():
    assert split_pages(["First part\n\nSecond part"])[0].content == "First part\n\nSecond part"


def test_null_characters_are_removed():
    assert split_pages(["abc\x00def"])[0].content == "abcdef"


def test_real_pdf_text_is_split_without_losing_the_start_or_end():
    chunks = split_pages([FIXTURE.read_text(encoding="utf-8")])

    assert len(chunks) > 10
    assert all(chunk.content.strip() for chunk in chunks)
    assert "Rethinking Model Scaling" in chunks[0].content
    assert "log-scale" in chunks[-1].content
    assert {(chunk.page_start, chunk.page_end) for chunk in chunks} == {(1, 1)}


def test_chunks_know_their_pages():
    pages = [" ".join(f"p{page}w{word}" for word in range(400)) for page in (1, 2, 4)]
    pages.insert(2, "")  # For example a page with only a picture

    chunks = split_pages(pages)

    assert chunks[0].page_start == 1
    assert chunks[-1].page_end == 4
    assert 3 not in {chunk.page_start for chunk in chunks}
    for chunk in chunks:
        words = chunk.content.split()
        assert words[0].startswith(f"p{chunk.page_start}w")
        assert words[-1].startswith(f"p{chunk.page_end}w")


def test_a_chunk_can_continue_on_the_next_page():
    [chunk] = split_pages(["The end of one page", "and the start of another."])

    assert (chunk.page_start, chunk.page_end) == (1, 2)


def test_a_law_is_split_at_its_articles_in_any_language():
    articles = [
        f"Điều {n}\n1. {sentences(9, 'Khoản')}\n2. {sentences(4, 'Mục')}" for n in range(1, 7)
    ]
    text = "\n".join(
        ["LỜI NÓI ĐẦU", sentences(14, "Lời"), "CHƯƠNG I", "QUY ĐỊNH CHUNG", *articles[:2]]
        # The name of this chapter takes two lines
        + ["CHƯƠNG II", "HỌC PHÍ, HỌC BỔNG", "VÀ HỖ TRỢ", *articles[2:4]]
        + ["CHƯƠNG III", "KỶ LUẬT", *articles[4:]]
    )

    chunks = split_pages([text])

    assert [chunk.heading for chunk in chunks] == [
        "LỜI NÓI ĐẦU",
        "CHƯƠNG I QUY ĐỊNH CHUNG > Điều 1",
        "CHƯƠNG I QUY ĐỊNH CHUNG > Điều 2",
        "CHƯƠNG II HỌC PHÍ, HỌC BỔNG VÀ HỖ TRỢ > Điều 3",
        "CHƯƠNG II HỌC PHÍ, HỌC BỔNG VÀ HỖ TRỢ > Điều 4",
        "CHƯƠNG III KỶ LUẬT > Điều 5",
        "CHƯƠNG III KỶ LUẬT > Điều 6",
    ]
    assert chunks[3].content.startswith("CHƯƠNG II\nHỌC PHÍ")


def test_every_project_of_a_cv_stays_in_one_chunk():
    def project(name):
        return f"{name}\nPython, SQL\n" + "\n".join(f"• {sentences(2, name)}" for _ in range(7))

    text = f"SUMMARY\n{sentences(12)}\nPROJECTS\n{project('Alpha')}\n{project('Beta')}"

    summary, alpha, beta = split_pages([text])

    assert summary.heading == "SUMMARY"
    assert (alpha.heading, beta.heading) == ("PROJECTS > Alpha", "PROJECTS > Beta")
    assert "Beta" not in alpha.content and "Alpha" not in beta.content


def test_a_paper_knows_its_numbered_sections():
    text = "\n".join(
        ["I. INTRODUCTION", sentences(15), "II. METHOD", "A. Data", sentences(15)]
        + ["B. Training", sentences(15), "REFERENCES", sentences(15)]
    )

    headings = [chunk.heading for chunk in split_pages([text])]

    assert headings == [
        "I. INTRODUCTION",
        "II. METHOD > A. Data",
        "II. METHOD > B. Training",
        "REFERENCES",
    ]


def test_a_numbered_list_is_not_a_list_of_headings():
    [chunk] = split_pages(["Shopping\n1. Milk\n2. Bread\n3. Eggs"])

    assert chunk.heading == ""


def test_code_keeps_its_lines_and_its_comments_are_not_headings():
    code = "```bash\n# install first\nnpm install\n\nif true; then\n    npm start\nfi\n```"
    text = f"# Guide\n\n## Install\n\n{sentences(18)}\n\n{code}\n\n## Use\n\n{sentences(18)}"

    chunks = split_pages([text], markdown=True)

    assert [chunk.heading for chunk in chunks] == ["Guide > Install", "Guide > Use"]
    assert code in chunks[0].content


def test_every_piece_of_a_long_table_says_what_its_columns_mean():
    head = "| Code | Meaning |\n|---|---|"
    rows = [f"| E{n} | {sentences(1)} |" for n in range(60)]
    text = "# Errors\n\n" + "\n".join([head, *rows])

    chunks = split_pages([text], markdown=True)

    assert len(chunks) > 1
    assert all(head in chunk.content for chunk in chunks)
    assert [
        row for chunk in chunks for row in chunk.content.split("\n") if row.startswith("| E")
    ] == rows


def test_headers_and_page_numbers_of_slides_are_left_out():
    pages = [f"Statistics 101\n{sentences(6, f'Slide{n}')}\n{n + 1}" for n in range(6)]

    text = "\n".join(chunk.content for chunk in split_pages(pages))

    assert "Statistics 101" not in text
    assert not re.search(r"^\d+$", text, re.MULTILINE)
    assert all(f"Slide{n} 5" in text for n in range(6))


def test_repeated_lines_of_one_page_are_content():
    [chunk] = split_pages(["Verse one\nAnd the chorus\nVerse two\nAnd the chorus"])

    assert chunk.content.count("the chorus") == 2


@pytest.mark.parametrize(
    "text",
    [
        sentences(100),
        "word " * 2000,
        "x" * 5000,
        "```\n" + "y" * 3000 + "\n```",
        "| a |\n|---|\n| " + "z" * 3000 + " |",
        "```\nnever closed\n" + sentences(40),
        "# Only\n\n## Headings",
    ],
)
def test_nothing_is_lost_and_no_chunk_is_too_long(text):
    chunks = split_pages([text], markdown=True)

    def letters(value):
        return sum(value.count(char) for char in "xyzwP")

    assert letters(" ".join(chunk.content for chunk in chunks)) == letters(text)
    assert max(len(chunk.content) for chunk in chunks) <= 1024 * 1.1


def test_no_heading_is_left_at_the_end_of_a_chunk():
    text = "\n\n".join(f"## Part {n}\n\n{sentences(3 + 7 * (n % 4))}" for n in range(30))

    for chunk in split_pages([text], markdown=True):
        assert not chunk.content.split("\n")[-1].startswith("#")


def test_the_search_index_also_knows_the_headings():
    assert searchable_text("Chapter 2 > Article 5", "2. Within a week.") == (
        "Chapter 2 > Article 5\n2. Within a week."
    )
    assert searchable_text(None, "Plain.") == "Plain."
