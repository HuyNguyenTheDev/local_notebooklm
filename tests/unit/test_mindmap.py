from uuid import uuid4

from backend.ai.workflows.mindmap import (
    Branch,
    FoundIdea,
    Group,
    Mindmap,
    Node,
    Tree,
    build_branches,
    find_problems,
    show_mindmap,
)


def found(count):
    return [FoundIdea(f"Idea {n}", "a.txt", [uuid4()]) for n in range(1, count + 1)]


def tree(*branches):
    return Tree(title="All", branches=list(branches))


def test_a_good_tree_has_no_problems():
    good = tree(Branch(title="A", ideas=[1], groups=[Group(title="B", ideas=[2, 3])]))

    assert find_problems(good, 3) == []


def test_problems_are_explained_to_the_model():
    bad = tree(Branch(title="A", ideas=[1, 9], groups=[Group(title="B", ideas=[1, 0])]))

    assert find_problems(bad, 3) == [
        "these numbers do not exist: [0, 9]",
        "these numbers are used more than once: [1]",
    ]
    assert find_problems(tree(), 3) == ["no idea is used"]
    full = tree(Branch(title="A", ideas=list(range(1, 41)), groups=[]))
    assert find_problems(full, 40) == ["41 boxes, but at most 40 are allowed"]


def test_numbers_become_ideas_with_their_sources():
    ideas = found(3)

    [branch] = build_branches(
        tree(Branch(title="A", ideas=[3], groups=[Group(title="B", ideas=[1, 2])])), ideas
    )

    assert [child.title for child in branch.children] == ["Idea 3", "B"]
    assert branch.children[0].passage_ids == ideas[2].passage_ids
    assert [child.title for child in branch.children[1].children] == ["Idea 1", "Idea 2"]


def test_wrong_numbers_and_empty_boxes_are_left_out():
    branches = build_branches(
        tree(
            Branch(title="A", ideas=[1, 7], groups=[Group(title="Empty", ideas=[1])]),
            Branch(title="Empty", ideas=[1], groups=[]),
        ),
        found(1),
    )

    assert [(b.title, [child.title for child in b.children]) for b in branches] == [
        ("A", ["Idea 1"])
    ]


def test_every_source_is_shown_once():
    first, second = uuid4(), uuid4()
    leaf = Node(title="Idea", passage_ids=[first, second])
    group = Node(title="Group", children=[Node(title="Other", passage_ids=[first])])
    mindmap = Mindmap(
        title="All",
        branches=[Node(title="A", children=[leaf, group])],
        passages_read=2,
        passages_total=2,
    )

    assert show_mindmap(mindmap).passage_ids == [first, second]
