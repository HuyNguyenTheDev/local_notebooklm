from uuid import uuid4

import pytest

from backend.ai.workflows.mindmap import (
    Branch,
    FoundIdea,
    Group,
    Idea,
    Mindmap,
    Node,
    Tree,
    build_branches,
    find_forgotten,
    find_problems,
    show_mindmap,
    start_sections,
)


def found(count):
    return [FoundIdea(f"Idea {n}", "a.txt", [uuid4()]) for n in range(1, count + 1)]


def tree(*branches, repeated=()):
    return Tree(title="All", branches=list(branches), repeated=list(repeated))


def test_a_good_tree_has_no_problems():
    branch = Branch(title="A", ideas=[1], groups=[Group(title="B", ideas=[2, 3])])

    assert find_problems(tree(branch, repeated=[4]), 4) == []


def test_problems_are_explained_to_the_model():
    bad = tree(Branch(title="A", ideas=[1, 9], groups=[Group(title="B", ideas=[1, 0])]))
    assert find_problems(bad, 3) == [
        "these numbers do not exist: [0, 9]",
        "these numbers are missing: [2, 3]",
        "these numbers are used more than once: [1]",
    ]

    assert find_problems(tree(), 2) == ["these numbers are missing: [1, 2]"]
    assert find_problems(tree(repeated=[1, 2]), 2) == ["no idea is left in the tree"]

    full = tree(Branch(title="A", ideas=list(range(1, 10)), groups=[]))
    assert find_problems(full, 9) == ["one box has 9 boxes below it, at most 8 fit"]


def test_numbers_become_ideas_with_their_sources():
    ideas = found(3)
    groups = [Group(title="B", ideas=[1, 2])]

    [branch], forgotten = build_branches(tree(Branch(title="A", ideas=[3], groups=groups)), ideas)

    assert [child.title for child in branch.children] == ["Idea 3", "B"]
    assert branch.children[0].passage_ids == ideas[2].passage_ids
    assert [child.title for child in branch.children[1].children] == ["Idea 1", "Idea 2"]
    assert forgotten == {}


def test_wrong_numbers_and_empty_boxes_are_left_out():
    ideas = found(2)
    branches, forgotten = build_branches(
        tree(
            Branch(title="A", ideas=[1, 7], groups=[Group(title="Empty", ideas=[1])]),
            Branch(title="Empty", ideas=[1], groups=[]),
        ),
        ideas,
    )

    assert [(b.title, [child.title for child in b.children]) for b in branches] == [
        ("A", ["Idea 1"])
    ]
    assert forgotten == {2: ideas[1]}


@pytest.mark.parametrize("sections, max_ideas", [(1, 16), (12, 16), (50, 4), (150, 2)])
def test_more_sections_give_fewer_ideas_each(sections, max_ideas):
    sends = start_sections({"sections": [[]] * sections})

    assert len(sends) == sections
    assert {send.arg["max_ideas"] for send in sends} == {max_ideas}


def test_passages_without_an_idea_are_noticed():
    ideas = [Idea(title="A", evidence=[1, 3]), Idea(title="B", evidence=[3, 9])]

    assert find_forgotten(ideas, [5], 6) == [2, 4, 6]
    assert find_forgotten(ideas, [2, 4, 5, 6], 6) == []


def test_every_source_is_shown_once():
    first, second = uuid4(), uuid4()
    leaf = Node(title="Idea", passage_ids=[first, second])
    group = Node(title="Group", children=[Node(title="Other", passage_ids=[first])])
    mindmap = Mindmap(
        title="All",
        branches=[Node(title="A", children=[leaf, group])],
        passage_count=2,
        idea_count=2,
        repeated_count=0,
    )

    assert show_mindmap(mindmap).passage_ids == [first, second]
