from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib

from daily_summary_agent.config import settings
from daily_summary_agent.interfaces import NotificationService


class EmailService(NotificationService):
    async def send_daily_summary(self, subject: str, content_html: str) -> None:
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = settings.email_from
        message["To"] = settings.email_to

        part = MIMEText(content_html, "html")
        message.attach(part)

        try:
            await aiosmtplib.send(
                message,
                hostname=settings.smtp_server,
                port=settings.smtp_port,
                username=settings.smtp_username,
                password=settings.smtp_password,
                start_tls=True
            )
        except Exception as e:
            print(f"Failed to send email: {e}")
            raise
