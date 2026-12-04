
import os


LOG_FILE_PATH = os.getenv(
    "LOG_FILE_PATH",
    "../logs/application.log"
)

DEFAULT_SEVERITY = "High"

# Alert thresholds are percentages.
ERROR_THRESHOLD = float(
    os.getenv("ERROR_THRESHOLD", "50")
)

WARNING_THRESHOLD = float(
    os.getenv("WARNING_THRESHOLD", "20")
)

if not 0 <= WARNING_THRESHOLD <= 100:
    raise ValueError(
        "WARNING_THRESHOLD must be between 0 and 100."
    )

if not 0 <= ERROR_THRESHOLD <= 100:
    raise ValueError(
        "ERROR_THRESHOLD must be between 0 and 100."
    )

if WARNING_THRESHOLD > ERROR_THRESHOLD:
    raise ValueError(
        "WARNING_THRESHOLD cannot exceed ERROR_THRESHOLD."
    )
