
import os
import logging
import requests

from pathlib import Path
from dotenv import load_dotenv

# --------------------------------------------------
# ENVIRONMENT CONFIGURATION
# --------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"

load_dotenv(ENV_FILE)

logger = logging.getLogger("AI-RCA-NTFY")

NTFY_TOPIC = os.getenv("NTFY_TOPIC", "").strip()

NTFY_URL = (
    f"https://ntfy.sh/{NTFY_TOPIC}"
    if NTFY_TOPIC
    else None
)


# --------------------------------------------------
# SEND NTFY NOTIFICATION
# --------------------------------------------------

def send_ntfy_notification(
    title,
    message,
    priority="high"
):
    """
    Send AI-RCA alert notifications to the developer
    through the configured ntfy topic.
    """

    if not NTFY_TOPIC or not NTFY_URL:
        logger.error(
            "NTFY_TOPIC is missing in backend/.env"
        )
        return False

    try:
        response = requests.post(
            NTFY_URL,
            data=message.encode("utf-8"),
            headers={
                "Title": title,
                "Priority": priority,
                "Tags": "warning"
            },
            timeout=15
        )

        response.raise_for_status()

        logger.info(
            "ntfy notification sent successfully."
        )

        return True

    except requests.RequestException as error:

        logger.exception(
            "ntfy notification failed: %s",
            error
        )

        return False

    except Exception as error:

        logger.exception(
            "Unexpected ntfy error: %s",
            error
        )

        return False
