from uuid import uuid4

from backend.ai.workflows.sections import Passage, divide


def document(passages, tokens=1000):
    return [Passage(uuid4(), tokens) for _ in range(passages)]


def size(passages):
    return sum(passage.tokens for passage in passages)


def flat(sections):
    return [passage for section in sections for passage in section]


def test_everything_is_read_in_order_if_it_fits():
    first, second = document(5), document(3)

    sections = divide([first, second], 40_000)

    assert flat(sections) == [*first, *second]
    assert [len(section) for section in sections] == [4, 4]


def test_a_passage_that_is_too_long_gets_its_own_section():
    long = document(1, tokens=9000)

    assert [len(s) for s in divide([document(1), long, document(1)], 40_000)] == [1, 1, 1]


def test_a_long_document_is_read_from_the_beginning_to_the_end():
    long = document(200)

    passages = flat(divide([long], 40_000))

    assert size(passages) == 40_000
    places = [long.index(passage) for passage in passages]
    assert places == sorted(places)
    assert (places[0], places[-1]) == (0, 199)
    assert 90 <= sum(place < 100 for place in places) / len(places) * 200 <= 110


def test_every_document_gets_a_place_and_a_longer_one_gets_more():
    short, medium, long = document(2), document(40), document(160)

    passages = flat(divide([short, medium, long], 40_000))

    read = [sum(p in document for p in passages) for document in (short, medium, long)]
    assert read[0] == 2
    assert read[0] < read[1] < read[2]
    assert size(passages) <= 40_000


def test_many_documents_share_sections():
    documents = [document(10, tokens=200) for _ in range(40)]

    sections = divide(documents, 40_000)

    assert all(any(p in document for p in flat(sections)) for document in documents)
    assert size(flat(sections)) <= 40_000
    assert len(sections) <= 11


def test_nothing_to_read():
    assert divide([], 40_000) == []
    assert divide([[]], 40_000) == []
