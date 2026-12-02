import database_logger


def test_OA_3_T_1_init_db_creates_both_tables(tmp_path):
    db_path = tmp_path / "test.db"

    conn = database_logger.init_db(db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"obstacle_logs", "yolo_logs"} <= tables
    finally:
        conn.close()


def test_OA_3_T_1_log_obstacle_event_rounds_and_inserts(tmp_path, monkeypatch):
    conn = database_logger.init_db(tmp_path / "test.db")
    monkeypatch.setattr(database_logger.time, "time", lambda: 1234.56789)

    try:
        database_logger.log_obstacle_event(conn, "Left", 1.23456)

        row = conn.execute(
            "SELECT timestamp, zone, nearest_distance_m FROM obstacle_logs"
        ).fetchone()
        assert row == (1234.56789, "Left", 1.235)
    finally:
        conn.close()


def test_OA_3_T_1_log_yolo_event_rounds_optional_distance(tmp_path, monkeypatch):
    conn = database_logger.init_db(tmp_path / "test.db")
    monkeypatch.setattr(database_logger.time, "time", lambda: 42.0)

    try:
        database_logger.log_yolo_event(
            conn, "person", 0.87654, "Center", 1.23456
        )
        database_logger.log_yolo_event(
            conn, "chair", 0.5, "Right", None
        )

        rows = conn.execute(
            "SELECT timestamp, label, confidence, zone, distance_m "
            "FROM yolo_logs ORDER BY id"
        ).fetchall()
        assert rows == [
            (42.0, "person", 0.8765, "Center", 1.235),
            (42.0, "chair", 0.5, "Right", None),
        ]
    finally:
        conn.close()

