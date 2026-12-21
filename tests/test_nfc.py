import os
import re
import sys
import threading

import pytest
from flask import Flask

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import nfc_attendance as nfc  # noqa: E402
from nfc_attendance import reader  # noqa: E402

PW = "StrongPass123"


def make_app(tmp_path, monkeypatch, env_pw=PW):
    monkeypatch.setenv("NFC_SIMULATE", "1")
    monkeypatch.setenv("NFC_DEBOUNCE_SECONDS", "10")
    if env_pw:
        monkeypatch.setenv("NFC_ADMIN_PASSWORD", env_pw)
    else:
        monkeypatch.delenv("NFC_ADMIN_PASSWORD", raising=False)
    monkeypatch.setattr(nfc, "_backup_started", True)
    nfc._fail.clear()
    nfc._last_seen.clear()
    nfc._enroll_until = 0.0
    app = Flask("t")
    app.config.update(TESTING=True)
    nfc.register_nfc(app, database_url="sqlite:///" + str(tmp_path / "t.db"),
                     start_reader=False, start_dispatcher=False)
    return app


@pytest.fixture
def app(tmp_path, monkeypatch):
    return make_app(tmp_path, monkeypatch)


def login(c, user="admin", pw=PW, follow=False):
    c.get("/nfc/login")
    with c.session_transaction() as s:
        tok = s["nfc_csrf"]
    return c.post("/nfc/login", data={"username": user, "password": pw, "csrf": tok}, follow_redirects=follow)


def jpost(c, url, body=None, method="post", **kw):
    return getattr(c, method)(url, json=body or {}, **kw)


@pytest.fixture
def world(app):
    """صف أ: معلم + مادة + قارئ + طالبان (أحدهما بطاقة)، وطالب من صف ب."""
    with app.app_context():
        sub = nfc.q("INSERT INTO nfc_subjects (name,class_name) VALUES ('رياضيات','أ') RETURNING id")[0]["id"]
        t = nfc.q("INSERT INTO nfc_teachers (name,created_at) VALUES ('معلم','x') RETURNING id")[0]["id"]
        nfc.q("INSERT INTO nfc_teacher_subjects VALUES (:t,:s)", t=t, s=sub)
        nfc._link_teacher(t, "T1")
        ids = {}
        for n, cls, uid in (("سعد", "أ", "S1"), ("علي", "أ", "S2"), ("عمر", "ب", "S3")):
            sid = nfc.q("INSERT INTO nfc_students (name,class_name,created_at) VALUES (:n,:c,'x') RETURNING id",
                        n=n, c=cls)[0]["id"]
            nfc._link(sid, uid)
            ids[uid] = sid
        nfc.q("INSERT INTO nfc_readers (reader_key,class_name,label) VALUES ('R1','أ','قاعة 1')")
        nfc.q("INSERT INTO nfc_readers (reader_key,class_name,label) VALUES ('R2','ب','قاعة 2')")
    return {"sub": sub, "t": t, "ids": ids}


def scan(app, uid, rk="R1"):
    with app.app_context(), nfc._scan_lock:
        return nfc._process_scan(uid, rk)


# ---------------------------------------------------------------- الصلاحيات
def test_api_requires_login(app):
    assert app.test_client().get("/nfc/api/students").status_code == 401


def test_operator_cannot_reach_admin_api(app):
    c = app.test_client()
    login(c)
    assert jpost(c, "/nfc/api/users", {"username": "op", "password": "operator123", "role": "operator"}).status_code == 200
    op = app.test_client()
    assert login(op, "op", "operator123").status_code == 302
    for url in ("/nfc/api/users", "/nfc/api/students", "/nfc/api/alerts", "/nfc/api/report/sessions"):
        assert op.get(url).status_code == 403
    assert jpost(op, "/nfc/api/simulate", {"uid": "X"}).status_code == 403
    assert jpost(op, "/nfc/api/enroll/hold").status_code == 403
    assert op.get("/nfc/api/session/current").status_code == 200


def test_deleted_user_loses_access_immediately(app):
    admin, op = app.test_client(), app.test_client()
    login(admin)
    jpost(admin, "/nfc/api/users", {"username": "op", "password": "operator123", "role": "operator"})
    login(op, "op", "operator123")
    assert op.get("/nfc/api/session/current").status_code == 200
    uid = [u for u in admin.get("/nfc/api/users").get_json() if u["username"] == "op"][0]["id"]
    assert admin.delete("/nfc/api/users/%d" % uid, json={}).status_code == 200
    assert op.get("/nfc/api/session/current").status_code == 401


def test_password_min_length(app):
    c = app.test_client()
    login(c)
    assert jpost(c, "/nfc/api/users", {"username": "x", "password": "1234567", "role": "operator"}).status_code == 400
    assert jpost(c, "/nfc/api/account/password", {"old": PW, "new": "short"}).status_code == 400


# --------------------------------------------------------------------- CSRF
def test_csrf_rules(app):
    c = app.test_client()
    login(c)
    assert c.post("/nfc/api/students", data={"name": "x"}).status_code == 415
    assert c.post("/nfc/api/students", json={"name": "x"}, headers={"Origin": "http://evil.example"}).status_code == 403
    assert c.post("/nfc/api/students", json={"name": "x"}).status_code == 200


def test_login_needs_csrf_token(app):
    c = app.test_client()
    c.get("/nfc/login")
    r = c.post("/nfc/login", data={"username": "admin", "password": PW})
    assert r.status_code == 200 and "انتهت صلاحية" in r.get_data(as_text=True)


def test_login_rate_limit(app, monkeypatch):
    monkeypatch.setenv("NFC_LOGIN_MAX", "3")
    c = app.test_client()
    for _ in range(3):
        assert "غير صحيحة" in login(c, pw="bad").get_data(as_text=True)
    r = login(c)  # كلمة صحيحة لكنها محجوبة
    assert r.status_code == 200 and "محاولات كثيرة" in r.get_data(as_text=True)


def test_security_headers_and_nonce(app):
    r = app.test_client().get("/nfc/login")
    csp = r.headers["Content-Security-Policy"]
    assert "nonce-" in csp and "frame-ancestors 'none'" in csp
    assert r.headers["X-Frame-Options"] == "DENY"


def test_pages_use_nonce(app):
    c = app.test_client()
    login(c)
    r = c.get("/nfc/attendance")
    html = r.get_data(as_text=True)
    nonce = re.search(r"nonce-([\w-]+)", r.headers["Content-Security-Policy"]).group(1)
    assert html.count('nonce="%s"' % nonce) >= 2
    assert not re.search(r"<[a-z]+[^>]*\son\w+=", html)  # لا معالجات أحداث مضمّنة


# ------------------------------------------------------- كلمة المرور المؤقتة
def test_generated_admin_password_forces_change(tmp_path, monkeypatch, capsys):
    app = make_app(tmp_path, monkeypatch, env_pw=None)
    pw = re.search(r"كلمة المرور المؤقتة: (\S+)", capsys.readouterr().out).group(1)
    c = app.test_client()
    r = login(c, pw=pw)
    assert r.status_code == 302 and r.headers["Location"].endswith("/nfc/account")
    assert c.get("/nfc/api/students").status_code == 403
    assert jpost(c, "/nfc/api/account/password", {"old": pw, "new": "NewStrong123"}).status_code == 200
    assert c.get("/nfc/api/students").status_code == 200


def test_legacy_default_password_forces_change(tmp_path, monkeypatch):
    app = make_app(tmp_path, monkeypatch, env_pw="admin123")
    c = app.test_client()
    assert login(c, pw="admin123").headers["Location"].endswith("/nfc/account")
    assert c.get("/nfc/api/students").status_code == 403


# ------------------------------------------------------------- منطق الحضور
def test_session_flow(app, world):
    assert scan(app, "S1")[0]["status"] == "no_session"
    d, _ = scan(app, "T1")
    assert d["status"] == "teacher_in"
    assert scan(app, "T1")[0]["status"] == "too_early"
    assert scan(app, "S3")[0]["status"] == "wrong_class"
    assert scan(app, "S1")[0]["status"] == "ok"
    assert scan(app, "S1")[0]["status"] == "dup"  # مسح فوري ليس خروجاً
    assert scan(app, "NOPE")[0]["status"] == "unknown"


def test_exit_after_debounce(app, world, monkeypatch):
    scan(app, "T1")
    scan(app, "S1")
    monkeypatch.setenv("NFC_DEBOUNCE_SECONDS", "0")
    assert scan(app, "S1")[0]["status"] == "exit_ok"
    assert scan(app, "S1")[0]["status"] == "done"


def test_reader_must_be_registered(app, world):
    d, code = scan(app, "T1", rk="GHOST")
    assert code == 400 and "غير مربوط" in d["error"]


def test_teacher_closes_session_and_auto_exits(app, world, monkeypatch):
    monkeypatch.setenv("NFC_SESSION_MINUTES", "0")
    scan(app, "T1")
    scan(app, "S1")
    d, _ = scan(app, "T1")
    assert d["status"] == "teacher_out" and d["auto_exited"] == 1


def test_stale_midnight_session_is_closed(app, world):
    with app.app_context():
        nfc.q("INSERT INTO nfc_sessions (teacher_id,subject_id,class_name,att_date,checkin_time,ends_at) "
              "VALUES (:t,:s,'أ','2000-01-01','2000-01-01 23:50:00','2000-01-02 00:35:00')",
              t=world["t"], s=world["sub"])
        nfc.q("INSERT INTO nfc_attendance (student_id,subject_id,att_date,att_time,session_id) "
              "VALUES (:i,:s,'2000-01-01','2000-01-01 23:55:00',1)", i=world["ids"]["S1"], s=world["sub"])
    assert scan(app, "T1")[0]["status"] == "teacher_in"  # لا class_busy بسبب حصة الأمس
    with app.app_context():
        s = nfc.q("SELECT * FROM nfc_sessions WHERE id=1")[0]
        a = nfc.q("SELECT * FROM nfc_attendance WHERE session_id=1")[0]
    assert s["checkout_time"] == "2000-01-02 00:35:00" and a["exit_time"] == "2000-01-02 00:35:00"


def test_concurrent_double_scan_is_not_exit(app, world):
    scan(app, "T1")
    ev = {"uid": "S1", "reader": "R1", "seq": 1}
    ts = [threading.Thread(target=nfc._handle_scan, args=(app, ev)) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    st = sorted(e["result"]["status"] for e in reader.after(0, "result") if e["uid"] == "S1")[-2:]
    assert st == ["dup", "ok"]


def test_server_side_dispatch_processes_once(app, world):
    scan(app, "T1")
    n = reader.seq()
    reader.push("S2", "R1")
    n2 = nfc._dispatch_once(app, n)
    assert n2 > n
    res = [e for e in reader.after(n, "result") if e["uid"] == "S2"]
    assert len(res) == 1 and res[0]["result"]["status"] == "ok"
    with app.app_context():
        assert nfc.q("SELECT COUNT(*) AS n FROM nfc_attendance")[0]["n"] == 1
    assert nfc._dispatch_once(app, n2) == n2  # لا إعادة معالجة


def test_enroll_hold_suspends_attendance(app, world):
    scan(app, "T1")
    c = app.test_client()
    login(c)
    assert jpost(c, "/nfc/api/enroll/hold").status_code == 200
    n = reader.seq()
    reader.push("S1", "R1")
    nfc._dispatch_once(app, n)
    r = [e for e in reader.after(n, "result")][-1]
    assert r["held"] is True and r["result"] is None
    with app.app_context():
        assert nfc.q("SELECT COUNT(*) AS n FROM nfc_attendance")[0]["n"] == 0


def test_clone_alert(app, world):
    scan(app, "T1")
    scan(app, "S1", "R1")
    d, _ = scan(app, "S1", "R2")
    with app.app_context():
        rows = nfc.q("SELECT * FROM nfc_alerts")
    assert (d.get("alert") or {}).get("type") == "clone" and len(rows) == 1


def test_remaining_is_server_side(app, world):
    scan(app, "T1")
    c = app.test_client()
    login(c)
    s = c.get("/nfc/api/session/current?reader_key=R1").get_json()[0]
    assert isinstance(s["remaining"], int) and s["remaining"] > 2000


# ------------------------------------------- الأرشفة والحضور اليدوي والتقارير
def test_archive_keeps_attendance(app, world):
    scan(app, "T1")
    scan(app, "S1")
    c = app.test_client()
    login(c)
    assert c.delete("/nfc/api/students/%d" % world["ids"]["S1"], json={}).status_code == 200
    names = [s["name"] for s in c.get("/nfc/api/students").get_json()]
    assert "سعد" not in names
    assert scan(app, "S1")[0]["status"] == "unknown"  # بطاقته فُكّت
    with app.app_context():
        assert nfc.q("SELECT COUNT(*) AS n FROM nfc_attendance")[0]["n"] == 1
    rep = c.get("/nfc/api/report?subject_id=%d&from=2000-01-01&to=2999-01-01" % world["sub"]).get_json()
    assert any(r["name"] == "سعد" and r["present"] == 1 for r in rep)


def test_manual_attendance_audited(app, world):
    scan(app, "T1")
    c = app.test_client()
    login(c)
    sess = c.get("/nfc/api/session/current").get_json()[0]
    r = jpost(c, "/nfc/api/attend", {"student_id": world["ids"]["S2"], "session_id": sess["id"], "note": "نسي البطاقة"})
    assert r.get_json()["status"] == "ok"
    with app.app_context():
        a = nfc.q("SELECT * FROM nfc_attendance")[0]
    assert (a["manual"], a["manual_by"], a["manual_note"]) == (1, "admin", "نسي البطاقة")
    rep = c.get("/nfc/api/report/sessions?from=2000-01-01&to=2999-01-01").get_json()
    assert rep[0]["manual"] == 1


def test_bad_ints_return_400_not_500(app, world):
    c = app.test_client()
    login(c)
    assert jpost(c, "/nfc/api/cards/link", {"uid": "ZZ"}).status_code == 400
    assert jpost(c, "/nfc/api/attend", {"student_id": "abc"}).status_code == 400


def test_backup_integrity_and_mirror(app, tmp_path, monkeypatch):
    monkeypatch.setenv("NFC_BACKUP_DIR", str(tmp_path / "b"))
    monkeypatch.setenv("NFC_BACKUP_MIRROR_DIR", str(tmp_path / "m"))
    c = app.test_client()
    login(c)
    assert jpost(c, "/nfc/api/backup").status_code == 200
    assert len(os.listdir(tmp_path / "b")) == 1 and len(os.listdir(tmp_path / "m")) == 1


def test_secret_key_env(tmp_path, monkeypatch):
    monkeypatch.setenv("NFC_SECRET_KEY", "k" * 32)
    app = make_app(tmp_path, monkeypatch)
    assert app.secret_key == "k" * 32


# --------------------------------------------------------- سجل خاص بكل قارئ
def test_per_reader_log(app, world):
    scan(app, "T1", "R1")
    scan(app, "S1", "R1")
    scan(app, "S3", "R2")      # طالب صف ب في قارئ صفه: لا حصة
    scan(app, "S2", "R2")      # طالب صف أ في قارئ صف ب: مرفوض
    c = app.test_client()
    login(c)
    r1 = c.get("/nfc/api/report/reader?reader_key=R1&from=2000-01-01&to=2999-01-01").get_json()
    r2 = c.get("/nfc/api/report/reader?reader_key=R2&from=2000-01-01&to=2999-01-01").get_json()
    assert sorted(x["status"] for x in r1) == ["ok", "teacher_in"] and {x["class_name"] for x in r1} == {"أ"}
    assert sorted(x["status"] for x in r2) == ["no_session", "wrong_class"] and {x["class_name"] for x in r2} == {"ب"}
    assert len(c.get("/nfc/api/report/reader?from=2000-01-01&to=2999-01-01").get_json()) == 4
    assert c.get("/nfc/api/report/reader.csv?reader_key=R1&from=2000-01-01&to=2999-01-01").status_code == 200


def test_held_scan_is_logged(app, world):
    c = app.test_client()
    login(c)
    jpost(c, "/nfc/api/enroll/hold")
    n = reader.seq()
    reader.push("S1", "R1")
    nfc._dispatch_once(app, n)
    rows = c.get("/nfc/api/report/reader?reader_key=R1&from=2000-01-01&to=2999-01-01").get_json()
    assert [x["status"] for x in rows] == ["held"]


# ------------------------------------------------- جلسة الإدارة والمستخدمون
def test_admin_idle_timeout(app, monkeypatch):
    monkeypatch.setenv("NFC_ADMIN_IDLE_MINUTES", "15")
    c = app.test_client()
    login(c)
    with c.session_transaction() as s:
        s["nfc_last"] = 1.0
    assert c.get("/nfc/api/students").status_code == 401
    login(c)  # دخول جديد يصفّر المهلة
    assert c.get("/nfc/api/students").status_code == 200


def test_users_list_hides_hashes_and_flags_default(app):
    c = app.test_client()
    login(c)
    rows = c.get("/nfc/api/users").get_json()
    assert all("pw_hash" not in u and isinstance(u["weak"], bool) for u in rows)
    assert any(u["username"] == "admin" for u in rows)


def test_user_page_and_delete_rules(app):
    c = app.test_client()
    login(c)
    assert c.get("/nfc/users").status_code == 200
    rows = c.get("/nfc/api/users").get_json()
    me = [u for u in rows if u["username"] == "admin"][0]
    assert c.delete("/nfc/api/users/%d" % me["id"], json={}).status_code == 400  # حسابي
    jpost(c, "/nfc/api/users", {"username": "op2", "password": "operator123", "role": "admin"})
    uid = [u for u in c.get("/nfc/api/users").get_json() if u["username"] == "op2"][0]["id"]
    jpost(c, "/nfc/api/users", {"username": "op3", "password": "operator123", "role": "operator"})
    assert c.delete("/nfc/api/users/%d" % uid, json={}).status_code == 200


# --------------------------------------------------------- النسخ والتدقيق
def test_multi_mirror_and_verify(app, tmp_path, monkeypatch):
    monkeypatch.setenv("NFC_BACKUP_DIR", str(tmp_path / "b"))
    monkeypatch.setenv("NFC_BACKUP_MIRROR_DIRS",
                       str(tmp_path / "m1") + os.pathsep + str(tmp_path / "m2"))
    c = app.test_client()
    login(c)
    r = jpost(c, "/nfc/api/backup").get_json()
    assert len(r["mirrors"]) == 2 and all(m["size_ok"] for m in r["mirrors"])
    assert r["verify"]["ok"] is True
    assert len(os.listdir(tmp_path / "m1")) == 1 and len(os.listdir(tmp_path / "m2")) == 1
    v = jpost(c, "/nfc/api/backup/verify", {"file": r["file"]}).get_json()
    assert v["ok"] is True and v["counts"]["nfc_users"] >= 1
    assert jpost(c, "/nfc/api/backup/verify", {"file": "../evil.db"}).status_code == 400


def test_scan_retention_prunes_only_old(app, monkeypatch):
    monkeypatch.setenv("NFC_SCAN_KEEP_DAYS", "30")
    with app.app_context():
        nfc.q("INSERT INTO nfc_scans (ts,uid,reader_key,class_name,status) "
              "VALUES ('2000-01-01 00:00:00','OLD','R1','أ','ok')")
        nfc.q("INSERT INTO nfc_scans (ts,uid,reader_key,class_name,status) "
              "VALUES (:t,'NEW','R1','أ','ok')", t=nfc._now())
        nfc._maintenance()
        assert [r["uid"] for r in nfc.q("SELECT uid FROM nfc_scans")] == ["NEW"]


# ------------------------------------------------------- قصر شاشة المسح
def test_kiosk_ips_restrict_scan_stream(app, monkeypatch):
    monkeypatch.setenv("NFC_KIOSK_IPS", "192.168.1.50")
    c = app.test_client()
    assert c.get("/nfc/api/status",
                 environ_overrides={"REMOTE_ADDR": "192.168.1.50"}).status_code == 200
    assert c.get("/nfc/api/status",
                 environ_overrides={"REMOTE_ADDR": "192.168.1.77"}).status_code == 403
    assert c.get("/nfc/api/events",
                 environ_overrides={"REMOTE_ADDR": "192.168.1.77"}).status_code == 403
    assert c.get("/nfc/api/status").status_code == 200  # الوصول المحلي يبقى متاحاً

