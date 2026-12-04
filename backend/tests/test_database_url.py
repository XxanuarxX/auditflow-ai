from app.core.database import ASYNC_DRIVER, normalize_database_url

NEON_HOST = "ep-cool-name-123456.us-east-2.aws.neon.tech"


def test_converts_plain_postgresql_scheme_to_asyncpg() -> None:
    url, connect_args = normalize_database_url("postgresql://u:p@localhost:5432/app")

    assert url.drivername == ASYNC_DRIVER
    assert url.host == "localhost"
    assert connect_args == {}


def test_converts_legacy_postgres_scheme() -> None:
    url, _ = normalize_database_url("postgres://u:p@localhost/app")

    assert url.drivername == ASYNC_DRIVER


def test_keeps_asyncpg_scheme_untouched() -> None:
    url, _ = normalize_database_url("postgresql+asyncpg://u:p@db:5432/app")

    assert url.drivername == ASYNC_DRIVER
    assert url.database == "app"


def test_neon_url_strips_incompatible_params_and_requires_ssl() -> None:
    url, connect_args = normalize_database_url(
        f"postgresql://u:p@{NEON_HOST}/neondb?sslmode=require&channel_binding=require"
    )

    assert url.drivername == ASYNC_DRIVER
    assert "sslmode" not in url.query
    assert "channel_binding" not in url.query
    assert connect_args == {"ssl": "require"}


def test_neon_pooler_disables_prepared_statement_cache() -> None:
    pooled_host = NEON_HOST.replace("123456", "123456-pooler")

    _, connect_args = normalize_database_url(f"postgresql://u:p@{pooled_host}/neondb")

    assert connect_args["ssl"] == "require"
    assert connect_args["statement_cache_size"] == 0
    first = connect_args["prepared_statement_name_func"]()
    second = connect_args["prepared_statement_name_func"]()
    assert first != second


def test_non_neon_host_honours_strict_sslmode() -> None:
    url, connect_args = normalize_database_url(
        "postgresql://u:p@db.example.supabase.co:5432/postgres?sslmode=require"
    )

    assert "sslmode" not in url.query
    assert connect_args == {"ssl": "require"}


def test_password_with_special_characters_survives() -> None:
    url, _ = normalize_database_url("postgresql://user:p%40ss%2Fword@localhost/app")

    assert url.password == "p@ss/word"
