from contextlib import closing

from app.db import connect, init_db


def table_names(db_file):
    with closing(connect(db_file)) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        return [row["name"] for row in rows]


def test_init_db_creates_profile_table(tmp_path):
    db_file = tmp_path / "test.db"
    init_db(db_file)
    assert "profile" in table_names(db_file)


def test_init_db_creates_jobs_table(tmp_path):
    db_file = tmp_path / "test.db"
    init_db(db_file)
    assert "jobs" in table_names(db_file)


def test_init_db_is_safe_to_run_twice(tmp_path):
    db_file = tmp_path / "test.db"
    init_db(db_file)
    init_db(db_file)
    assert "profile" in table_names(db_file)


def test_connect_creates_missing_folder(tmp_path):
    db_file = tmp_path / "nested" / "test.db"
    init_db(db_file)
    assert db_file.exists()