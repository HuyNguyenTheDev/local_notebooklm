from uuid import uuid4

from backend.ai.workflows.sections import Passage, divide


def document(passages, tokens=1000):
    return [Passage(uuid4(), tokens) for _ in range(passages)]


def flat(sections):
    return [passage for section in sections for passage in section]


def test_everything_is_read_in_order():
    first, second = document(5), document(3)

    sections = divide([first, second])

    assert flat(sections) == [*first, *second]
    assert [len(section) for section in sections] == [4, 4]


def test_a_passage_that_is_too_long_gets_its_own_section():
    long = document(1, tokens=9000)

    assert [len(section) for section in divide([document(1), long, document(1)])] == [1, 1, 1]


def test_a_large_workspace_has_longer_sections_instead_of_more():
    documents = [document(1000), document(1), document(999)]

    sections = divide(documents)

    assert flat(sections) == flat(documents)
    assert [len(section) for section in sections] == [40] * 50


def test_a_section_never_reaches_the_expensive_size():
    sections = divide([document(4000)])

    assert {len(section) for section in sections} == {60, 40}
    assert len(flat(sections)) == 4000


def test_nothing_to_read():
    assert divide([]) == []
    assert divide([[]]) == []
