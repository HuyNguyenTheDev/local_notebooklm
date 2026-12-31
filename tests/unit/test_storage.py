from urllib.parse import parse_qs, urlparse

import pytest
from pydantic import SecretStr

from backend.core.config import get_settings
from backend.infra import storage


@pytest.fixture
def r2(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "r2_account_id", "account")
    monkeypatch.setattr(settings, "r2_bucket", "bucket")
    monkeypatch.setattr(settings, "r2_access_key_id", "key-id")
    monkeypatch.setattr(settings, "r2_secret_access_key", SecretStr("very-secret"))
    storage._get_client.cache_clear()
    yield
    storage._get_client.cache_clear()


def test_upload_url_is_short_lived_and_fixes_the_type_and_size(r2):
    url = storage.create_upload_url("folder/original", "text/plain", 5)

    query = parse_qs(urlparse(url).query)
    assert "account.r2.cloudflarestorage.com" in url
    assert query["X-Amz-Expires"] == ["300"]
    assert query["X-Amz-SignedHeaders"] == ["content-length;content-type;host"]
    assert "very-secret" not in url


def test_missing_settings_are_reported(monkeypatch):
    monkeypatch.setattr(get_settings(), "r2_account_id", "")
    storage._get_client.cache_clear()

    with pytest.raises(storage.StorageError, match="R2_"):
        storage.create_upload_url("folder/original", "text/plain", 5)


async def test_a_folder_must_end_with_a_slash():
    # "workspaces/1" would also match "workspaces/12/...".
    with pytest.raises(ValueError):
        await storage.delete_folder("workspaces/1")
