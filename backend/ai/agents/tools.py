"""The tools of the chat agent: how the model sees them, and how its calls are read."""

import json
from dataclasses import dataclass

SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_documents",
        "description": (
            "Search the user's documents and return the few passages that match best. "
            "Use it for questions about a fact or a detail."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "A complete question that makes sense without the conversation. "
                        "Replace words like 'it' or 'that one' with what they refer to."
                    ),
                },
                "keywords": {
                    "type": "string",
                    "description": (
                        "The key terms of the query, both in English and in the language of the "
                        "question. Keep names and codes unchanged."
                    ),
                },
            },
            "required": ["query", "keywords"],
        },
    },
}

LIST_TOOL = {
    "type": "function",
    "function": {
        "name": "list_documents",
        "description": (
            "List the user's documents: the number, the name and the length in passages. "
            "read_document needs the number."
        ),
        "parameters": {"type": "object", "properties": {}},
    },
}

READ_TOOL = {
    "type": "function",
    "function": {
        "name": "read_document",
        "description": (
            "Read a document from start to end. Use it when the answer needs the whole document, "
            "such as a summary. It costs far more than a search, so do not use it to look up a "
            "detail. The result says if there is more to read."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "document": {
                    "type": "integer",
                    "description": "The number of the document in list_documents.",
                },
                "start": {
                    "type": "integer",
                    "description": "The passage to begin with. The first passage is 1.",
                },
            },
            "required": ["document", "start"],
        },
    },
}

LIBRARY_TOOLS = [SEARCH_TOOL, LIST_TOOL, READ_TOOL]


@dataclass(frozen=True)
class SearchCall:
    query: str
    keywords: str


@dataclass(frozen=True)
class ListCall:
    pass


@dataclass(frozen=True)
class ReadCall:
    document: int
    start: int


def parse_call(call: dict) -> SearchCall | ListCall | ReadCall | None:
    """Return None if the call makes no sense. The model writes it, so anything can be wrong."""
    try:
        arguments = json.loads(call["function"]["arguments"] or "{}")
        match call["function"]["name"]:
            case "search_documents":
                query, keywords = arguments["query"], arguments["keywords"]
                if isinstance(query, str) and isinstance(keywords, str) and query.strip():
                    return SearchCall(query, keywords)
            case "list_documents":
                return ListCall()
            case "read_document":
                document, start = arguments["document"], arguments["start"]
                if type(document) is int and type(start) is int:
                    return ReadCall(document, start)
    except (ValueError, LookupError, TypeError):
        pass
    return None
