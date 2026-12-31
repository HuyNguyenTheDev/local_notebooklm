import os

# The app refuses to start without these. Unit tests never connect to a database.
os.environ["POSTGRES_PASSWORD"] = "unused"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-0000"
os.environ["COOKIE_SECURE"] = "false"  # The test client talks plain HTTP
os.environ["OPENROUTER_API_KEY"] = "unused"  # Tests never call the real service
