
import pytest
from pathlib import Path

import storage


@pytest.fixture
def temp_database(tmp_path, monkeypatch):
    test_db = tmp_path / "test_crypto_anomaly.db"

    monkeypatch.setattr(storage, "DATABASE_PATH", test_db)
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)

    return test_db


def test_initialize_database_can_run_multiple_times(temp_database):
    storage.initialize_database()
    storage.initialize_database()

    assert temp_database.exists()


def test_initialize_database_creates_tables(temp_database):
    storage.initialize_database()

    import sqlite3

    with sqlite3.connect(temp_database) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

    assert "price_observations" in tables
    assert "anomalies" in tables


def test_initialize_database_migrates_price_observations(temp_database):
    import sqlite3

    # Simulate an older database without the source column.
    with sqlite3.connect(temp_database) as connection:
        connection.execute("""
            CREATE TABLE price_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp_utc TEXT NOT NULL,
                coin TEXT NOT NULL,
                price_usd REAL NOT NULL,
                change_percent REAL
            )
        """)

        # Insert an existing record.
        connection.execute("""
            INSERT INTO price_observations (
                timestamp_utc, coin, price_usd, change_percent
            )
            VALUES (?, ?, ?, ?)
        """, ("2026-11-20T10:00:00+00:00", "bitcoin", 90000, 1.5))

    # Run the actual migration logic.
    storage.initialize_database()

    # Check the updated schema and existing record.
    with sqlite3.connect(temp_database) as connection:
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(price_observations)"
            ).fetchall()
        }

        record = connection.execute(
            "SELECT coin, price_usd, source FROM price_observations"
        ).fetchone()

    assert "source" in columns
    assert record == ("bitcoin", 90000, "unknown")


def test_initialize_database_migrates_anomalies(temp_database):
    import sqlite3

    # Simulate an older anomalies table without the source column.
    with sqlite3.connect(temp_database) as connection:
        connection.execute("""
            CREATE TABLE anomalies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp_utc TEXT NOT NULL,
                coin TEXT NOT NULL,
                previous_price_usd REAL NOT NULL,
                new_price_usd REAL NOT NULL,
                change_percent REAL NOT NULL,
                threshold_percent REAL NOT NULL
            )
        """)

        # Insert an existing anomaly.
        connection.execute("""
            INSERT INTO anomalies (
                timestamp_utc,
                coin,
                previous_price_usd,
                new_price_usd,
                change_percent,
                threshold_percent
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "2026-11-20T10:00:00+00:00",
            "bitcoin",
            90000,
            92700,
            3.0,
            2.0,
        ))

    # Run the actual migration logic.
    storage.initialize_database()

    # Verify the updated schema and existing record.
    with sqlite3.connect(temp_database) as connection:
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(anomalies)"
            ).fetchall()
        }

        record = connection.execute(
            "SELECT coin, change_percent, source FROM anomalies"
        ).fetchone()

    assert "source" in columns
    assert record == ("bitcoin", 3.0, "unknown")


def test_save_price_observation_stores_correct_values(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_price_observation(
        "bitcoin",
        90000,
        1.5,
        "coingecko",
    )

    with sqlite3.connect(temp_database) as connection:
        record = connection.execute("""
            SELECT coin, price_usd, change_percent, source
            FROM price_observations
        """).fetchone()

    assert record == ("bitcoin", 90000, 1.5, "coingecko")


def test_save_price_observation_uses_default_values(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_price_observation("ethereum", 3000)

    with sqlite3.connect(temp_database) as connection:
        record = connection.execute("""
            SELECT coin, price_usd, change_percent, source
            FROM price_observations
        """).fetchone()

    assert record == ("ethereum", 3000, None, "unknown")


def test_save_anomaly_stores_correct_values(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_anomaly(
        "bitcoin",
        90000,
        92700,
        3.0,
        2.0,
        "coingecko",
    )

    with sqlite3.connect(temp_database) as connection:
        record = connection.execute("""
            SELECT
                coin,
                previous_price_usd,
                new_price_usd,
                change_percent,
                threshold_percent,
                source
            FROM anomalies
        """).fetchone()

    assert record == (
        "bitcoin",
        90000,
        92700,
        3.0,
        2.0,
        "coingecko",
    )


def test_save_anomaly_uses_default_source(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_anomaly(
        "ethereum",
        3000,
        3100,
        3.33,
        2.0,
    )

    with sqlite3.connect(temp_database) as connection:
        record = connection.execute("""
            SELECT coin, change_percent, threshold_percent, source
            FROM anomalies
        """).fetchone()

    assert record == ("ethereum", 3.33, 2.0, "unknown")


def test_price_observation_persists_after_reconnecting(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_price_observation(
        "bitcoin",
        90000,
        1.5,
        "coingecko",
    )

    # Open a new connection and retrieve the saved record.
    with sqlite3.connect(temp_database) as connection:
        record = connection.execute("""
            SELECT coin, price_usd, change_percent, source
            FROM price_observations
        """).fetchone()

    assert record == ("bitcoin", 90000, 1.5, "coingecko")


def test_reinitializing_database_preserves_existing_records(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_price_observation(
        "bitcoin",
        90000,
        1.5,
        "coingecko",
    )

    # Initialise the database again.
    storage.initialize_database()

    with sqlite3.connect(temp_database) as connection:
        record = connection.execute("""
            SELECT coin, price_usd, source
            FROM price_observations
        """).fetchone()

    assert record == ("bitcoin", 90000, "coingecko")


def test_anomaly_is_visible_from_new_connection(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_anomaly(
        "bitcoin",
        90000,
        92700,
        3.0,
        2.0,
        "coingecko",
    )

    with sqlite3.connect(temp_database) as connection:
        record = connection.execute("""
            SELECT coin, previous_price_usd, new_price_usd,
                   change_percent, threshold_percent, source
            FROM anomalies
        """).fetchone()

    assert record == ("bitcoin", 90000, 92700, 3.0, 2.0, "coingecko")

def test_save_anomaly_with_observation_saves_both_records(temp_database):
    import sqlite3

    storage.initialize_database()

    storage.save_anomaly_with_observation(
        "bitcoin",
        100,
        105,
        5.0,
        2.0,
        "coingecko",
    )

    with sqlite3.connect(temp_database) as connection:
        anomaly = connection.execute("""
            SELECT coin, previous_price_usd, new_price_usd,
                   change_percent, threshold_percent, source
            FROM anomalies
        """).fetchone()

        observation = connection.execute("""
            SELECT coin, price_usd, change_percent, source
            FROM price_observations
        """).fetchone()

    assert anomaly == ("bitcoin", 100, 105, 5.0, 2.0, "coingecko")
    assert observation == ("bitcoin", 105, 5.0, "coingecko")

def test_save_anomaly_with_observation_rolls_back_both_on_failure(temp_database):
    import sqlite3

    storage.initialize_database()

    # Force the price observation insert to fail.
    with sqlite3.connect(temp_database) as connection:
        connection.execute("""
            CREATE TRIGGER fail_price_observation
            BEFORE INSERT ON price_observations
            BEGIN
                SELECT RAISE(ABORT, 'Forced insert failure');
            END;
        """)

    with pytest.raises(sqlite3.IntegrityError):
        storage.save_anomaly_with_observation(
            "bitcoin",
            100,
            105,
            5.0,
            2.0,
            "coingecko",
        )

    with sqlite3.connect(temp_database) as connection:
        anomaly_count = connection.execute(
            "SELECT COUNT(*) FROM anomalies"
        ).fetchone()[0]

        observation_count = connection.execute(
            "SELECT COUNT(*) FROM price_observations"
        ).fetchone()[0]

    assert anomaly_count == 0
    assert observation_count == 0