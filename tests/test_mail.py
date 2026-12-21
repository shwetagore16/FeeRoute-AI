import re
import smtplib
from unittest.mock import MagicMock

import pytest

from scripts.configure_gmail import app_password_error, normalize_app_password
from server import accounts, gmail
from test_workspace import browser, body


@pytest.mark.parametrize(
    "entry",
    [
        "abcdefghijklmnop",
        "abcd efgh ijkl mnop",
        "\u2066abcd\u200befgh\u00a0ijkl\t mnop\u2069\r\n",
    ],
)
def test_google_app_password_paste(entry):
    password = normalize_app_password(entry)
    assert password == "abcdefghijklmnop"
    assert app_password_error(password) == ""


@pytest.mark.parametrize("length", [0, 6, 15, 17, 32])
def test_google_app_password_length_feedback(length):
    password = "x" * length
    message = app_password_error(password)
    assert f"counted {length} characters" in message
    assert "Google generates 16" in message
    assert not password or password not in message


@pytest.mark.parametrize("unexpected", ["é", "\x00"])
def test_unexpected_app_password_characters(unexpected):
    password = normalize_app_password("a" * 15 + unexpected)
    message = app_password_error(password)
    assert "unexpected character" in message
    assert password not in message


def test_resend_uses_gmail_and_preserves_old_link_on_failure(environment, monkeypatch):
    sender = ("sender@example.test", "fixture-only")
    monkeypatch.setattr(accounts, "windows_sender", lambda: sender)
    factory = MagicMock()
    monkeypatch.setattr(gmail.smtplib, "SMTP", factory)
    smtp = factory.return_value.__enter__.return_value
    client = browser()
    email = {"email": "student@example.test"}
    path = "/api/v1/auth/"
    body(
        client.post(
            path + "register",
            json={
                **email,
                "name": "Student",
                "role": "student",
                "password": "long-testing-password",
            },
        )
    )
    factory.assert_called_with(
        "smtp.gmail.com", 587, local_hostname="localhost", timeout=12
    )
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with(*sender)
    first = smtp.send_message.call_args.args[0]
    assert first["To"] == email["email"] and sender[0] in first["From"]
    assert not (environment / "mail").exists()
    original = re.search(r"token=([A-Za-z0-9_-]+)", first.get_content())[1]
    smtp.send_message.side_effect = smtplib.SMTPServerDisconnected("test-only")
    assert client.post(path + "resend", json=email).status_code == 503
    body(client.post(path + "verify", json={"token": original}))
    count = smtp.send_message.call_count
    verified = body(client.post(path + "resend", json=email))
    unknown = body(client.post(path + "resend", json={"email": "unknown@example.test"}))
    assert verified == unknown and smtp.send_message.call_count == count


def test_resend_replaces_token_once(environment):
    from test_workspace import token_from_mail

    client = browser()
    path = "/api/v1/auth/"
    email = {"email": "resend@example.test"}
    result = body(
        client.post(
            path + "register",
            json={
                **email,
                "name": "Resend",
                "role": "student",
                "password": "long-testing-password",
            },
        )
    )
    assert "on this PC" in result["message"]
    first = token_from_mail(environment, email["email"])
    body(client.post(path + "resend", json=email))
    second = token_from_mail(environment, email["email"])
    assert first != second
    body(client.post(path + "resend", json=email))
    assert token_from_mail(environment, email["email"]) == second
    assert client.post(path + "verify", json={"token": first}).status_code == 400
    body(client.post(path + "verify", json={"token": second}))


def test_gmail_activation_after_local_resend(environment, monkeypatch):
    client = browser()
    email = {"email": "switch@example.test"}
    body(
        client.post(
            "/api/v1/auth/register",
            json={
                **email,
                "role": "student",
                "name": "Switch",
                "password": "synthetic-password",
            },
        )
    )
    assert body(client.post("/api/v1/auth/resend", json=email))["delivery"] == "local"
    smtp = MagicMock()
    monkeypatch.setattr(
        accounts, "windows_sender", lambda: ("sender@example.test", "fixture")
    )
    monkeypatch.setattr(gmail.smtplib, "SMTP", smtp)
    assert body(client.post("/api/v1/auth/resend", json=email))["delivery"] == "gmail"
    smtp.return_value.__enter__.return_value.send_message.assert_called_once()
