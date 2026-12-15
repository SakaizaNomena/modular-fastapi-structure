import asyncio

import pytest

from src.core.email import EmailService, EmailSettings


def test_send_email_builds_message(monkeypatch):
    calls = {}

    async def fake_send(message, **kwargs):
        calls["message"] = message
        calls["kwargs"] = kwargs

    monkeypatch.setattr("src.core.email.aiosmtplib.send", fake_send)

    service = EmailService(
        EmailSettings(
            _env_file=None,
            SMTP_HOST="smtp.example.com",
            SMTP_PORT=2525,
            SMTP_USERNAME="user",
            SMTP_PASSWORD="secret",
            SMTP_FROM="from@example.com",
            SMTP_STARTTLS=False,
            SMTP_USE_SSL=False,
            SMTP_TIMEOUT=5,
        )
    )

    asyncio.run(
        service.send_email(
            to="to@example.com",
            subject="Hello",
            body="Plain text",
            html="<p>HTML</p>",
            cc="cc@example.com",
            bcc="bcc@example.com",
        )
    )

    message = calls["message"]
    kwargs = calls["kwargs"]

    assert message["From"] == "from@example.com"
    assert message["To"] == "to@example.com"
    assert message["Cc"] == "cc@example.com"
    assert message["Subject"] == "Hello"
    assert message.get_body(preferencelist=("plain",)).get_content().strip() == (
        "Plain text"
    )
    assert message.get_body(preferencelist=("html",)).get_content().strip() == (
        "<p>HTML</p>"
    )
    assert kwargs["recipients"] == [
        "to@example.com",
        "cc@example.com",
        "bcc@example.com",
    ]
    assert kwargs["hostname"] == "smtp.example.com"
    assert kwargs["port"] == 2525
    assert kwargs["username"] == "user"
    assert kwargs["password"] == "secret"
    assert kwargs["start_tls"] is False
    assert kwargs["use_tls"] is False
    assert kwargs["timeout"] == 5


def test_send_email_rejects_conflicting_tls_modes():
    service = EmailService(
        EmailSettings(
            _env_file=None,
            SMTP_FROM="from@example.com",
            SMTP_STARTTLS=True,
            SMTP_USE_SSL=True,
        )
    )

    with pytest.raises(ValueError, match="cannot both be enabled"):
        asyncio.run(
            service.send_email(
                to="to@example.com",
                subject="Hello",
                body="Plain text",
            )
        )
