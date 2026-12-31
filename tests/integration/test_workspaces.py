from tests.integration.conftest import upload


def test_creating_the_same_name_twice_returns_the_same_workspace(client, workspace):
    again = client.post("/documents/workspaces", json={"name": workspace["name"]})

    assert again.json()["id"] == workspace["id"]


def test_search_finds_part_of_a_name_and_treats_percent_literally(client, workspace):
    part = workspace["name"][5:15]

    found = client.get("/documents/workspaces/search", params={"q": part.upper()}).json()
    none = client.get("/documents/workspaces/search", params={"q": "%"}).json()

    assert [item["id"] for item in found] == [workspace["id"]]
    assert none == []


def test_deleting_a_workspace_deletes_everything_in_it(client, workspace, llm_calls):
    document = upload(client, workspace, ("a.txt", "Postgres stores rows.")).json()[0]
    chat = client.post(
        "/chat", json={"question": "Postgres rows?", "workspace_id": workspace["id"]}
    ).json()

    response = client.delete(f"/documents/workspace/{workspace['id']}")

    assert response.json()["deleted_files"] == 1
    assert client.get(f"/documents/{document['id']}").status_code == 404
    assert client.get(f"/chat/sessions/{chat['session_id']}/messages").status_code == 404
    listed = client.get("/documents", params={"workspace_id": workspace["id"]})
    assert listed.status_code == 404
