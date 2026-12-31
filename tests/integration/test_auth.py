from datetime import timedelta
from uuid import uuid4

import pytest

from tests.integration.conftest import PASSWORD, register


@pytest.fixture
def email():
    return f"{uuid4()}@example.com"


@pytest.fixture
def browser(new_browser):
    return new_browser()


def test_register_logs_in_and_hides_the_tokens_from_javascript(browser, email):
    response = browser.post(
        "/auth/register", json={"email": email.upper(), "password": PASSWORD}
    )

    assert response.status_code == 201
    assert response.json().keys() == {"id", "email"}
    assert browser.get("/auth/me").json()["email"] == email
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 2
    assert all("HttpOnly" in cookie and "SameSite=lax" in cookie for cookie in cookies)


def test_email_can_be_registered_only_once(browser, email):
    register(browser, email)

    response = browser.post(
        "/auth/register", json={"email": email.upper(), "password": PASSWORD}
    )

    assert response.status_code == 409


@pytest.mark.parametrize("body", [{"password": "short"}, {"email": "not-an-email"}])
def test_register_rejects_weak_passwords_and_bad_emails(browser, email, body):
    body = {"email": email, "password": PASSWORD, **body}

    assert browser.post("/auth/register", json=body).status_code == 422


def test_login_fails_the_same_way_for_a_wrong_email_and_a_wrong_password(browser, email):
    register(browser, email)
    browser.cookies.clear()

    wrong_password = browser.post("/auth/login", json={"email": email, "password": "wrong"})
    wrong_email = browser.post(
        "/auth/login", json={"email": f"x{email}", "password": PASSWORD}
    )

    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json() == wrong_email.json()
    assert not browser.cookies

    assert browser.post("/auth/login", json={"email": email, "password": PASSWORD}).is_success
    assert browser.get("/auth/me").json()["email"] == email


def test_refresh_renews_an_expired_access_token(browser, email, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr("backend.core.security.ACCESS_TOKEN_LIFETIME", timedelta(seconds=-1))
        register(browser, email)
    assert browser.get("/auth/me").status_code == 401

    assert browser.post("/auth/refresh").status_code == 204

    assert browser.get("/auth/me").status_code == 200


@pytest.fixture
def no_grace_period(monkeypatch):
    monkeypatch.setattr("backend.modules.auth.service.REUSE_GRACE_PERIOD", timedelta(seconds=-1))


def test_refresh_token_can_be_sent_twice_in_quick_succession(browser, new_browser, email):
    register(browser, email)
    second_tab = new_browser()
    second_tab.cookies.set("refresh_token", browser.cookies["refresh_token"], path="/auth")

    assert browser.post("/auth/refresh").status_code == 204
    assert second_tab.post("/auth/refresh").status_code == 204
    assert browser.post("/auth/refresh").status_code == 204


def test_reusing_a_refresh_token_ends_the_login_for_everyone(
    browser, new_browser, email, no_grace_period
):
    register(browser, email)
    thief = new_browser()
    thief.cookies.set("refresh_token", browser.cookies["refresh_token"], path="/auth")

    assert browser.post("/auth/refresh").status_code == 204
    assert thief.post("/auth/refresh").status_code == 401

    # The newer token of the same login stops working too.
    assert browser.post("/auth/refresh").status_code == 401


def test_refresh_token_theft_does_not_affect_other_logins(
    browser, new_browser, email, no_grace_period
):
    register(browser, email)
    phone = new_browser()
    phone.post("/auth/login", json={"email": email, "password": PASSWORD})
    old_token = browser.cookies["refresh_token"]
    browser.post("/auth/refresh")
    thief = new_browser()
    thief.cookies.set("refresh_token", old_token, path="/auth")
    assert thief.post("/auth/refresh").status_code == 401

    assert phone.post("/auth/refresh").status_code == 204


def test_expired_refresh_token_is_rejected(browser, email, monkeypatch):
    monkeypatch.setattr(
        "backend.modules.auth.service.REFRESH_TOKEN_LIFETIME", timedelta(seconds=-1)
    )
    register(browser, email)

    assert browser.post("/auth/refresh").status_code == 401


def test_logout_clears_the_cookies_and_revokes_the_refresh_token(browser, new_browser, email):
    register(browser, email)
    copied = new_browser()
    copied.cookies.set("refresh_token", browser.cookies["refresh_token"], path="/auth")

    assert browser.post("/auth/logout").status_code == 204

    assert not browser.cookies
    assert browser.get("/auth/me").status_code == 401
    assert copied.post("/auth/refresh").status_code == 401
