import logging
import os

log_file = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "application.log"
)

logging.basicConfig(
    filename=log_file,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("AI-RCA")