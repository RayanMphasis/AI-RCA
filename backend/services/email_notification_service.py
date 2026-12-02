
import logging
import os

logger = logging.getLogger("AI-RCA-EMAIL")


def send_email_notification(
    recipients,
    subject,
    message
):
    """
    Configurable email notification service.

    Email delivery remains disabled until an
    authorized SMTP provider is configured.
    """

    email_enabled = (
        os.getenv("EMAIL_ENABLED", "false").lower()
        == "true"
    )

    if not email_enabled:
        logger.info(
            "Email notifications are disabled. "
            "No email was sent."
        )
        return False

    # SMTP integration will be enabled after an
    # authorized company email provider is configured.
    logger.warning(
        "Email provider configuration is pending."
    )

    return False
