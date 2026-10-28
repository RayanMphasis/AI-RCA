from config import LOG_FILE_PATH


def read_logs():

    try:

        with open(LOG_FILE_PATH, "r") as file:
            return file.read()

    except FileNotFoundError:

        return ""