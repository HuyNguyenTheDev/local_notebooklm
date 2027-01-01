"""The tools that the chat model can call, as it sees them."""

SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_documents",
        "description": "Search the user's uploaded documents and return the best passages.",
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
