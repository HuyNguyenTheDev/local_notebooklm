"""Check every endpoint in the app, including ones added after this test was written."""

import pytest
from fastapi.routing import APIRoute

from backend.main import app
from tests.integration.conftest import ask, create_quiz, create_workspace, upload

PUBLIC = {"/", "/auth/register", "/auth/login", "/auth/refresh", "/auth/logout"}
PRIVATE = [
    pytest.param(method, route.path, id=f"{method} {route.path}")
    for route in app.routes
    if isinstance(route, APIRoute) and route.path not in PUBLIC
    for method in sorted(route.methods)
]
IN_WORKSPACE = [param for param in PRIVATE if "{workspace_id}" in param.values[1]]
NESTED = [param for param in IN_WORKSPACE if param.values[1].count("{") > 1]


@pytest.fixture
def ids(client, workspace, llm_calls, quiz_calls):
    """Real IDs, so a 404 can only come from the permission check."""
    document = upload(client, workspace, ("secret.txt", "Secret text."))[0]
    chat = ask(client, workspace, "Secret?")[0]
    quiz = create_quiz(client, workspace)
    attempt = client.post(f"{quiz}/attempts", json={}).json()
    return {
        "workspace_id": workspace.rsplit("/", 1)[1],
        "document_id": document["id"],
        "session_id": chat["session_id"],
        "artifact_id": quiz.rsplit("/", 1)[1],
        "attempt_id": attempt["id"],
    }


@pytest.mark.parametrize("method, path", PRIVATE)
def test_endpoint_requires_login(new_browser, ids, method, path):
    assert new_browser().request(method, path.format(**ids)).status_code == 401


@pytest.mark.parametrize("method, path", IN_WORKSPACE)
def test_endpoint_hides_other_users_workspaces(other_client, ids, method, path):
    assert other_client.request(method, path.format(**ids)).status_code == 404


@pytest.mark.parametrize("method, path", NESTED)
def test_endpoint_rejects_an_item_from_another_workspace(client, ids, method, path):
    # Same user, but the document or chat belongs to a different workspace.
    ids["workspace_id"] = create_workspace(client).rsplit("/", 1)[1]

    assert client.request(method, path.format(**ids)).status_code == 404


def test_the_route_lists_are_not_empty():
    assert len(PRIVATE) > len(IN_WORKSPACE) > len(NESTED) > 0


def test_chat_cannot_continue_a_session_from_another_workspace(client, other_client, ids):
    body = {"question": "Continue?", "session_id": ids["session_id"]}

    for browser in (client, other_client):
        response = browser.post(f"{create_workspace(browser)}/chat", json=body)
        assert response.status_code == 404
