import importlib
import os
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import database


class DatabaseConfigTests(unittest.TestCase):
    def test_build_database_url_uses_mysql_env(self):
        os.environ["DATABASE_URL"] = ""
        os.environ["MYSQL_HOST"] = "localhost"
        os.environ["MYSQL_DATABASE"] = "ai_rca"
        os.environ["MYSQL_USER"] = "root"
        os.environ["MYSQL_PASSWORD"] = "root@39"

        importlib.reload(database)

        self.assertEqual(
            database.DATABASE_URL,
            "mysql+pymysql://root:root%4039@localhost:3306/ai_rca?charset=utf8mb4",
        )

    def test_init_db_is_available(self):
        self.assertTrue(hasattr(database, "init_db"))


if __name__ == "__main__":
    unittest.main()
