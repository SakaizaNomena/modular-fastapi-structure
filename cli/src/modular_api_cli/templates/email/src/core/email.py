from email.message import EmailMessage

import aiosmtplib
from pydantic_settings import BaseSettings, SettingsConfigDict


class EmailSettings(BaseSettings):
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@example.com"
    SMTP_STARTTLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT: float = 10.0

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


def _recipients(value: str | list[str] | tuple[str, ...]) -> list[str]:
    if isinstance(value, str):
        return [value]

    return list(value)


class EmailService:

    def __init__(self, settings: EmailSettings | None = None):
        self.settings = settings or EmailSettings()

    async def send_email(
        self,
        *,
        to: str | list[str] | tuple[str, ...],
        subject: str,
        body: str,
        html: str | None = None,
        cc: str | list[str] | tuple[str, ...] | None = None,
        bcc: str | list[str] | tuple[str, ...] | None = None,
    ) -> None:
        recipients = _recipients(to)
        cc_recipients = _recipients(cc) if cc else []
        bcc_recipients = _recipients(bcc) if bcc else []
        all_recipients = [*recipients, *cc_recipients, *bcc_recipients]

        if not all_recipients:
            raise ValueError("At least one recipient is required")

        if not self.settings.SMTP_FROM:
            raise ValueError("SMTP_FROM is required")

        if self.settings.SMTP_STARTTLS and self.settings.SMTP_USE_SSL:
            raise ValueError(
                "SMTP_STARTTLS and SMTP_USE_SSL cannot both be enabled"
            )

        message = EmailMessage()
        message["From"] = self.settings.SMTP_FROM
        message["To"] = ", ".join(recipients)

        if cc_recipients:
            message["Cc"] = ", ".join(cc_recipients)

        message["Subject"] = subject
        message.set_content(body)

        if html:
            message.add_alternative(html, subtype="html")

        await aiosmtplib.send(
            message,
            recipients=all_recipients,
            hostname=self.settings.SMTP_HOST,
            port=self.settings.SMTP_PORT,
            username=self.settings.SMTP_USERNAME or None,
            password=self.settings.SMTP_PASSWORD or None,
            start_tls=self.settings.SMTP_STARTTLS,
            use_tls=self.settings.SMTP_USE_SSL,
            timeout=self.settings.SMTP_TIMEOUT,
        )
