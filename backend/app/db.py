import os
import ssl
from functools import lru_cache

from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session


@lru_cache
def get_engine():
    # pg8000 is pure Python. It takes TLS as an argument, not as the
    # sslmode/channel_binding options in Neon's URL, so those are removed.
    url = make_url(os.environ["DATABASE_URL"]).set(drivername="postgresql+pg8000", query={})
    return create_engine(
        url,
        # pre_ping replaces connections dropped while Neon was scaled to zero.
        pool_pre_ping=True,
        # The default context verifies the server's certificate.
        connect_args={"ssl_context": ssl.create_default_context(), "timeout": 15},
    )


def check_database() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def get_session():
    with Session(get_engine()) as session:
        yield session
