"""Configure an isolated database before ANY test module imports application settings."""
import os
import tempfile
from pathlib import Path

_TEST_DIRECTORY=tempfile.TemporaryDirectory(prefix="journalsetu-pytest-")
TEST_DATABASE_PATH=Path(_TEST_DIRECTORY.name)/"test.db"
TEST_DATABASE_URL=f"sqlite:///{TEST_DATABASE_PATH}"
os.environ["DATABASE_URL"]=TEST_DATABASE_URL
