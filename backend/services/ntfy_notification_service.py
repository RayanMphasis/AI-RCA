
import os
import logging
import time
import requests

from pathlib import Path
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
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

MAX_RETRIES = 3
BASE_RETRY_DELAY = 5
MAX_RETRY_DELAY = 60


# --------------------------------------------------
# RETRY DELAY
# --------------------------------------------------

def get_retry_delay(response, attempt):
    retry_after = response.headers.get("Retry-After")

    if retry_after:
        try:
            return min(
                max(float(retry_after), 1),
                MAX_RETRY_DELAY
            )
        except ValueError:
            try:
                retry_time = parsedate_to_datetime(retry_after)

                if retry_time.tzinfo is None:
                    retry_time = retry_time.replace(
                        tzinfo=timezone.utc
                    )

                seconds = (
                    retry_time - datetime.now(timezone.utc)
                ).total_seconds()

                return min(
                    max(seconds, 1),
                    MAX_RETRY_DELAY
                )
            except (ValueError, TypeError, OverflowError):
                pass

    return min(
        BASE_RETRY_DELAY * (2 ** attempt),
        MAX_RETRY_DELAY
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
    Send AI-RCA notifications through ntfy.

    Retries temporary HTTP 429 rate-limit responses
    using Retry-After or exponential backoff.
    """

    if not NTFY_TOPIC or not NTFY_URL:
        logger.error(
            "NTFY_TOPIC is missing in backend/.env"
        )
        return False

    headers = {
        "Title": str(title),
        "Priority": str(priority),
        "Tags": "warning"
    }

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.post(
                NTFY_URL,
                data=str(message).encode("utf-8"),
                headers=headers,
                timeout=15
            )

            if response.status_code == 429:
                if attempt >= MAX_RETRIES:
                    logger.error(
                        "ntfy rate limit persisted after %s retries.",
                        MAX_RETRIES
                    )
                    return False

                delay = get_retry_delay(response, attempt)

                logger.warning(
                    "ntfy rate limited the request. "
                    "Retry %s/%s in %.1f seconds.",
                    attempt + 1,
                    MAX_RETRIES,
                    delay
                )

                time.sleep(delay)
                continue

            response.raise_for_status()

            logger.info(
                "ntfy notification sent successfully."
            )

            return True

        except requests.RequestException as error:
            logger.error(
                "ntfy notification request failed: %s",
                error
            )
            return False

        except Exception:
            logger.exception(
                "Unexpected ntfy notification error."
            )
            return False

    return False
