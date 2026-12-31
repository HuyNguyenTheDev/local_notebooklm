from tests.integration.conftest import create_workspace, upload


def test_names_are_unique_per_user(client, other_client):
    create_workspace(client, "Notes")

    assert client.post("/workspaces", json={"name": " Notes "}).status_code == 409
    assert other_client.post("/workspaces", json={"name": "Notes"}).status_code == 201


def test_blank_name_is_rejected(client):
    assert client.post("/workspaces", json={"name": "  "}).status_code == 422


def test_list_shows_only_my_workspaces_newest_first(client, other_client):
    create_workspace(client, "First")
    create_workspace(client, "Second")
    create_workspace(other_client, "Not mine")

    assert [item["name"] for item in client.get("/workspaces").json()] == ["Second", "First"]


def test_search_finds_part_of_a_name_and_treats_percent_literally(client):
    create_workspace(client, "Machine Learning")
    create_workspace(client, "Cooking")

    def search(query):
        return [item["name"] for item in client.get("/workspaces", params={"q": query}).json()]

    assert search("learn") == ["Machine Learning"]
    assert search("%") == []


def test_deleting_a_workspace_deletes_everything_in_it(client, workspace, llm_calls):
    upload(client, workspace, ("a.txt", "Postgres stores rows."))
    client.post(f"{workspace}/chat", json={"question": "Postgres rows?"})

    assert client.delete(workspace).status_code == 204

    assert client.get(workspace).status_code == 404
    assert client.get("/workspaces").json() == []
