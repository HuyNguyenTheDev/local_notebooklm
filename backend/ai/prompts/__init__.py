"""The instructions for the models, one Markdown file each.

The code relies on some of them. For example, chat.md asks for citations such as [c1], which
`backend/ai/rag/citations.py` reads. Keep both sides the same.
"""

from pathlib import Path


def load_prompt(name: str) -> str:
    return (Path(__file__).parent / f"{name}.md").read_text(encoding="utf-8")
