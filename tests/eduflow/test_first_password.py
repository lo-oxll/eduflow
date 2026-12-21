"""أول رمز سري يصبح رمز الحساب، ومؤشر Postgres لا ينهار بعد UPDATE."""
from database import _PgCursor


class _NoRows:
    description = None

    def fetchone(self):
        raise RuntimeError("no results to fetch")

    fetchall = fetchone


def test_pg_cursor_fetch_after_update_is_empty():
    cursor = _PgCursor(_NoRows())
    assert cursor.fetchone() is None
    assert cursor.fetchall() == []


def test_first_password_becomes_account_password(client, db):
    import server
    with server.app.test_request_context(json={"password": "abc123"}):
        pool = server.get_mysql_pool()
        conn = pool.get_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO schools (name, code, study_type, level, gender_type) VALUES ('t','FP-SCH','a','b','c')")
        school_id = cur.lastrowid
        cur.execute("INSERT INTO teachers (school_id, full_name, teacher_code, grade_level) VALUES (%s,'t','FP-TCH','x')", (school_id,))
        conn.commit()
        conn.close()
    first = client.post("/api/teacher/login", json={"teacher_code": "FP-TCH", "password": "abc123"})
    assert first.status_code == 200
    assert client.post("/api/teacher/login", json={"teacher_code": "FP-TCH", "password": "other99"}).status_code == 401
    mine = client.get("/api/portal/my-password", headers={"Authorization": "Bearer " + first.get_json()["token"]})
    assert mine.get_json()["password"] == "abc123"
