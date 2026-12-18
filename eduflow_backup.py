"""Scheduled backups for the EduFlow SQLite database (school.db)."""
import datetime
import logging
import os
import shutil
import sqlite3
import threading
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
log = logging.getLogger("eduflow.backup")

_lock = threading.Lock()
_started = False
_last = {"at": None, "file": None, "dir": None, "mirrors": [], "verify": None, "error": None}
_COUNTS = ("schools", "students", "teachers", "subjects", "users")


def _db_path():
    path = os.getenv("SQLITE_PATH") or "school.db"
    return path if os.path.isabs(path) else os.path.join(BASE_DIR, path)


def _is_sqlite():
    url = (os.getenv("DATABASE_URL") or "").strip().lower()
    return not url.startswith(("postgres", "mysql"))


def _backup_dir():
    folder = os.getenv("EDUFLOW_BACKUP_DIR") or os.path.join(BASE_DIR, "eduflow_backups")
    os.makedirs(folder, exist_ok=True)
    return folder


def _mirror_dirs():
    raw = os.getenv("EDUFLOW_BACKUP_MIRROR_DIRS")
    if raw is None:
        raw = os.getenv("NFC_BACKUP_MIRROR_DIRS") or os.getenv("NFC_BACKUP_MIRROR_DIR") or ""
    return [part.strip() for part in raw.split(os.pathsep) if part.strip()]


def _prune(folder):
    try:
        keep = max(1, int(os.getenv("EDUFLOW_BACKUP_KEEP", "14") or 14))
    except ValueError:
        keep = 14
    try:
        names = sorted(n for n in os.listdir(folder) if n.startswith("school_") and n.endswith(".db"))
    except OSError:
        return
    for name in names[:-keep]:
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass


def verify(path):
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            counts = {}
            for table in _COUNTS:
                try:
                    counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                except sqlite3.Error:
                    counts[table] = None
        finally:
            conn.close()
        return {"ok": integrity == "ok", "integrity": integrity, "counts": counts}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def backup_once():
    global _last
    if not _is_sqlite():
        _last = {"at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "file": None,
                 "dir": None, "mirrors": [], "verify": None,
                 "error": "النسخ المدمج يدعم SQLite فقط؛ استخدم أداة PostgreSQL"}
        return dict(_last)

    src = _db_path()
    if not os.path.exists(src):
        _last = {"at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "file": None,
                 "dir": None, "mirrors": [], "verify": None, "error": f"قاعدة البيانات غير موجودة: {src}"}
        return dict(_last)

    with _lock:
        folder = _backup_dir()
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"school_{stamp}.db"
        dest = os.path.join(folder, name)
        src_conn = sqlite3.connect(src)
        dst_conn = sqlite3.connect(dest)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()
        try:
            os.chmod(dest, 0o600)
        except OSError:
            pass
        result = verify(dest)
        _prune(folder)

        mirrors = []
        for mirror_dir in _mirror_dirs():
            entry = {"dir": mirror_dir, "file": None, "error": None}
            try:
                os.makedirs(mirror_dir, exist_ok=True)
                shutil.copy2(dest, os.path.join(mirror_dir, name))
                _prune(mirror_dir)
                entry["file"] = name
            except OSError as exc:
                entry["error"] = str(exc)
            mirrors.append(entry)

        _last = {
            "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "file": name,
            "dir": folder,
            "mirrors": mirrors,
            "verify": result,
            "error": None if result.get("ok") else "فشل فحص النسخة",
        }
        log.info("eduflow backup %s -> %s mirrors=%s ok=%s", name, folder,
                 [m["dir"] for m in mirrors], result.get("ok"))
        return dict(_last)


def last_backup():
    return dict(_last)


def start_backup_thread():
    global _started
    if _started:
        return
    _started = True
    try:
        hours = float(os.getenv("EDUFLOW_BACKUP_HOURS", "24") or 24)
    except ValueError:
        hours = 24.0
    interval = max(3600.0, hours * 3600.0)

    def loop():
        time.sleep(90)
        while True:
            try:
                backup_once()
            except Exception:
                log.exception("eduflow backup failed")
            time.sleep(interval)

    threading.Thread(target=loop, name="eduflow-backup", daemon=True).start()
