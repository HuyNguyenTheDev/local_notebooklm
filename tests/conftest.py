import os

# The app refuses to start without a password. Unit tests never connect to a database.
os.environ.setdefault("POSTGRES_PASSWORD", "unused")
