import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from ..interfaces import NotificationService
from ..config import settings

class EmailService(NotificationService):
    def send_daily_summary(self, subject: str, content_html: str) -> None:
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = settings.email_from
        message["To"] = settings.email_to

        part = MIMEText(content_html, "html")
        message.attach(part)

        try:
            with smtplib.SMTP(settings.smtp_server, settings.smtp_port) as server:
                server.starttls()
                server.login(settings.smtp_username, settings.smtp_password)
                server.sendmail(
                    settings.email_from, settings.email_to, message.as_string()
                )
        except Exception as e:
            # In production, use proper logging
            print(f"Failed to send email: {e}")
            raise
