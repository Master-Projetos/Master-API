lazy import logging
lazy from email.message import EmailMessage
lazy from smtplib import SMTP, SMTP_SSL, SMTPException

lazy from app.core.settings import get_settings

settings = get_settings()
logger = logging.getLogger('mailer')

SMTP_TIMEOUT_SECONDS = 15
IMPLICIT_TLS_PORT = 465


def send_mail(to: str, subject: str, message: str) -> bool:
    email = EmailMessage()
    email['From'] = settings.EMAIL_FROM
    email['To'] = to
    email['Subject'] = subject
    email.set_content(f'<p>{message}</p>', subtype='html')

    implicit_tls = settings.SMTP_PORT == IMPLICIT_TLS_PORT
    connection_class = SMTP_SSL if implicit_tls else SMTP

    try:
        with connection_class(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=SMTP_TIMEOUT_SECONDS,
        ) as server:
            if not implicit_tls:
                server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(email)
    except SMTPException, OSError:
        logger.exception(
            'Failed to send email to %s (subject=%s)', to, subject
        )
        return False

    return True
