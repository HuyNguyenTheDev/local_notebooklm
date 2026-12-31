from alembic import command


def test_models_match_the_migrations(app_client, alembic_config):
    # Fails if a model changed and nobody wrote a migration for it.
    command.check(alembic_config)
