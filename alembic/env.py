
from logging.config import fileConfig
import os

from dotenv import load_dotenv

from sqlalchemy import engine_from_config, pool
from alembic import context


# --------------------------------------------------
# LOAD ENVIRONMENT VARIABLES
# --------------------------------------------------

load_dotenv()

# --------------------------------------------------
# DATABASE BASE
# --------------------------------------------------

from app.database.connection import Base


# --------------------------------------------------
# IMPORT MODELS
# --------------------------------------------------

# Merchant authentication
from app.merchant.common.auth.models import Merchant

# Merchant password management
from app.merchant.common.password_management.models import (
    MerchantPasswordReset,
    MerchantRefreshSession,
)


# --------------------------------------------------
# ALEMBIC CONFIGURATION
# --------------------------------------------------

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# --------------------------------------------------
# DATABASE URL
# --------------------------------------------------

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is missing in .env"
    )

config.set_main_option(
    "sqlalchemy.url",
    DATABASE_URL.replace("%", "%%"),
)


# --------------------------------------------------
# TARGET METADATA
# --------------------------------------------------

target_metadata = Base.metadata


# --------------------------------------------------
# PREVENT UNEXPECTED DROP OPERATIONS
# --------------------------------------------------

def include_object(
    object,
    name,
    type_,
    reflected,
    compare_to,
):
    """
    Prevent Alembic from generating DROP operations
    for existing database objects that are not loaded
    into the current SQLAlchemy metadata.
    """

    if reflected and compare_to is None:
        return False

    return True


# --------------------------------------------------
# OFFLINE MIGRATIONS
# --------------------------------------------------

def run_migrations_offline():

    url = config.get_main_option(
        "sqlalchemy.url"
    )

    context.configure(
        url=url,
        target_metadata=target_metadata,
        include_object=include_object,
        literal_binds=True,
        dialect_opts={
            "paramstyle": "named"
        },
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# --------------------------------------------------
# ONLINE MIGRATIONS
# --------------------------------------------------

def run_migrations_online():

    connectable = engine_from_config(
        config.get_section(
            config.config_ini_section
        ),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


# --------------------------------------------------
# RUN MIGRATIONS
# --------------------------------------------------

if context.is_offline_mode():

    run_migrations_offline()

else:

    run_migrations_online()
