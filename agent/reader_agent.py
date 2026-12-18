#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""برنامج جهاز القارئ — EduFlow.

يعمل على الحاسوب الموصول به قارئ البطاقات، ويرسل كل مسحة إلى خادم EduFlow عبر الإنترنت.
- يحفظ المسحات في قاعدة محلية (agent_queue.db) فلا تضيع عند انقطاع الإنترنت أو انطفاء الخادم.
- كل مسحة لها معرّف فريد، فإعادة الإرسال لا تسجّل الحضور مرتين.
- الإعدادات في agent.env (انسخه من agent.env.example).
"""
import json
import logging
import os
import socket
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from logging.handlers import RotatingFileHandler

HERE = os.path.dirname(os.path.abspath(__file__))
log = logging.getLogger("agent")


# ------------------------------------------------------------------ الإعدادات
def load_config():
    cfg = {"SERVER_URL": "", "DEVICE_KEY": "", "READER_KEY": "", "READER_FILTER": "",
           "MAX_AGE_MIN": "30", "KEEPALIVE_MIN": "0", "BEEP": "1"}
    path = os.path.join(HERE, "agent.env")
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in cfg:                      # متغيرات البيئة لها الأولوية
        if os.getenv(k):
            cfg[k] = os.getenv(k)
    return cfg


def check_config(cfg):
    errs = []
    if not cfg["SERVER_URL"].startswith(("https://", "http://")):
        errs.append("SERVER_URL مطلوب ويبدأ بـ https://")
    if len(cfg["DEVICE_KEY"]) < 16:
        errs.append("DEVICE_KEY مطلوب (16 حرفاً فأكثر) وهو نفسه NFC_DEVICE_KEY في Render")
    key = cfg["READER_KEY"]
    if not key or not all(c.isalnum() or c in "-_" for c in key):
        errs.append("READER_KEY مطلوب: حروف إنجليزية وأرقام و - _ فقط (مثل GATE-1)")
    return errs


# ------------------------------------------------------------- طابور المسحات
class Queue:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.lock = threading.Lock()
        self.db.execute("CREATE TABLE IF NOT EXISTS q (id TEXT PRIMARY KEY, uid TEXT, "
                        "reader_key TEXT, ts REAL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS dead (id TEXT, uid TEXT, reader_key TEXT, "
                        "ts REAL, reason TEXT, at REAL)")

    def put(self, sid, uid, key, ts):
        with self.lock:
            self.db.execute("INSERT OR IGNORE INTO q VALUES (?,?,?,?)", (sid, uid, key, ts))

    def head(self):
        with self.lock:
            return self.db.execute("SELECT id,uid,reader_key,ts FROM q ORDER BY ts, rowid LIMIT 1").fetchone()

    def done(self, sid):
        with self.lock:
            self.db.execute("DELETE FROM q WHERE id=?", (sid,))

    def dead(self, row, reason):
        with self.lock:
            self.db.execute("INSERT INTO dead VALUES (?,?,?,?,?,?)", (*row, str(reason)[:200], time.time()))
            self.db.execute("DELETE FROM q WHERE id=?", (row[0],))

    def size(self):
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM q").fetchone()[0]


# --------------------------------------------------------------------- الشبكة
def http(cfg, method, path, payload=None, timeout=90):
    """يعيد (رمز الحالة, dict). يرفع OSError عند انقطاع الاتصال.
    المهلة 90 ثانية لأن الخطة المجانية في Render تحتاج نحو دقيقة للاستيقاظ."""
    url = cfg["SERVER_URL"].rstrip("/") + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", "X-Device-Key": cfg["DEVICE_KEY"],
        "User-Agent": "EduFlowReaderAgent/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    try:
        return code, json.loads(raw.decode("utf-8") or "{}")
    except ValueError:
        return code, {}


def beep(cfg, ok):
    if cfg.get("BEEP") != "1":
        return
    try:
        import winsound
        if ok:
            winsound.Beep(1200, 120)
        else:
            winsound.Beep(500, 250)
            winsound.Beep(500, 250)
    except Exception:
        pass


def sender(cfg, q, stop):
    backoff = 2
    max_age = float(cfg["MAX_AGE_MIN"] or 0) * 60
    while not stop.is_set():
        row = q.head()
        if not row:
            stop.wait(0.2)
            continue
        sid, uid, rk, ts = row
        if max_age and time.time() - ts > max_age:
            q.dead(row, "قديمة: تأخر إرسالها أكثر من %s دقيقة" % cfg["MAX_AGE_MIN"])
            log.warning("مسحة %s أقدم من %s دقيقة — حُفظت في جدول dead دون تسجيل", uid, cfg["MAX_AGE_MIN"])
            continue
        try:
            code, body = http(cfg, "POST", "/nfc/api/device/scan",
                              {"uid": uid, "reader_key": rk, "scan_id": sid})
        except (OSError, ValueError) as e:      # لا اتصال/مهلة: نحتفظ بالمسحة ونعيد المحاولة
            log.warning("لا اتصال بالخادم (%s) — في الانتظار: %d", type(e).__name__, q.size())
            stop.wait(backoff)
            backoff = min(backoff * 2, 30)
            continue
        if code == 200:
            backoff = 2
            result = body.get("result") or {}
            if body.get("duplicate"):
                q.done(sid)
            elif result.get("error"):
                q.dead(row, result["error"])
                log.error("رُفضت المسحة %s: %s", uid, result["error"])
                beep(cfg, False)
            else:
                q.done(sid)
                who = (result.get("student") or result.get("teacher") or {}).get("name") or ""
                st = result.get("status") or ""
                log.info("تم: %s %s %s", who or uid, st, "(بطاقة غير معروفة)" if st == "unknown" else "")
                beep(cfg, st != "unknown")
        elif code in (401, 503):
            log.error("الخادم رفض الجهاز (%s): %s — تحقّق من DEVICE_KEY. المسحات محفوظة وستُرسل لاحقاً",
                      code, body.get("error", ""))
            stop.wait(30)
        elif code == 429 or code >= 500:
            stop.wait(10 if code == 429 else backoff)
            backoff = min(backoff * 2, 30)
        else:                                   # 400/415...: طلب مرفوض نهائياً
            q.dead(row, "HTTP %s %s" % (code, body.get("error", "")))
            log.error("طلب مرفوض (%s): %s", code, body.get("error", ""))


def keepalive(cfg, stop):
    minutes = float(cfg["KEEPALIVE_MIN"] or 0)
    if minutes <= 0:
        return
    while not stop.wait(minutes * 60):
        try:
            http(cfg, "GET", "/health", timeout=60)
        except Exception:
            pass


HEARTBEAT_SEC = 30


def heartbeat(cfg, stop):
    """نبض دوري: يجعل شاشة الحضور تعرض «القارئ جاهز» ما دام هذا البرنامج يعمل (حتى بلا مسحات)."""
    while not stop.wait(HEARTBEAT_SEC):
        try:
            http(cfg, "GET", "/nfc/api/device/ping?reader_key=" +
                 urllib.parse.quote(cfg["READER_KEY"]), timeout=30)
        except Exception:
            pass


def self_test(cfg):
    try:
        code, body = http(cfg, "GET", "/nfc/api/device/ping?reader_key=" +
                          urllib.parse.quote(cfg["READER_KEY"]), timeout=90)
    except Exception as e:
        log.warning("تعذّر الاتصال بالخادم الآن (%s) — سيعمل البرنامج وتُحفظ المسحات", type(e).__name__)
        return
    if code == 200 and body.get("linked"):
        log.info("الخادم جاهز. القارئ %s مربوط بالصف: %s", cfg["READER_KEY"], body.get("class_name"))
    elif code == 200:
        log.warning("القارئ %s غير مربوط بقاعة — اربطه من صفحة «القاعات والقرّاء» وإلا رُفضت مسحاته",
                    cfg["READER_KEY"])
    else:
        log.error("فحص الخادم فشل (%s): %s", code, body.get("error", ""))


# ---------------------------------------------------------------------- القارئ
def read_uid(r):
    conn = None
    try:
        conn = r.createConnection()
        conn.connect()
        data, sw1, sw2 = conn.transmit([0xFF, 0xCA, 0x00, 0x00, 0x00])
        if (sw1, sw2) != (0x90, 0x00):
            raise IOError("APDU %02X%02X" % (sw1, sw2))
        return "".join("%02X" % b for b in data)
    finally:
        if conn is not None:
            try:
                conn.disconnect()
            except Exception:
                pass


def read_loop(cfg, q, stop):
    try:
        from smartcard.System import readers
    except ImportError:
        log.error("المكتبة pyscard غير مثبتة: نفّذ  pip install pyscard")
        return
    want = cfg["READER_FILTER"].lower()
    base = cfg["READER_KEY"]
    last, errs, warned = {}, {}, 0.0
    while not stop.is_set():
        try:
            rs = [r for r in readers() if want in str(r).lower()]
        except Exception as e:
            log.warning("خطأ في خدمة البطاقات: %s", e)
            stop.wait(2)
            continue
        if not rs:
            if time.time() - warned > 60:
                log.warning("لا يوجد قارئ موصول")
                warned = time.time()
            stop.wait(1)
            continue
        for i, r in enumerate(rs):
            name = str(r)
            key = base if len(rs) == 1 else "%s-%d" % (base, i + 1)
            try:
                uid = read_uid(r)
                errs[name] = 0
                if uid != last.get(name):          # نفس البطاقة الموضوعة على القارئ لا تُرسل مرتين
                    last[name] = uid
                    q.put(uuid.uuid4().hex, uid, key, time.time())
                    log.info("مسحة %s على %s", uid, key)
            except Exception as e:
                n = type(e).__name__
                if "NoCard" in n or "CardConnection" in n:
                    last[name] = None
                elif "no service" in str(e).lower():
                    pass
                else:
                    errs[name] = errs.get(name, 0) + 1
                    if errs[name] >= 3:
                        last[name] = None
        stop.wait(0.3)


def single_instance():
    """منع تشغيل نسختين (تكرار الإرسال يعكس دخول/خروج الطالب)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 47653))
    except OSError:
        return None
    return s


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=[
        logging.StreamHandler(),
        RotatingFileHandler(os.path.join(HERE, "agent.log"), maxBytes=1_000_000, backupCount=3,
                            encoding="utf-8")])
    cfg = load_config()
    errs = check_config(cfg)
    if errs:
        for e in errs:
            log.error(e)
        log.error("عدّل الملف agent.env ثم أعد التشغيل")
        sys.exit(1)
    lock = single_instance()
    if lock is None:
        log.error("البرنامج يعمل بالفعل على هذا الجهاز")
        sys.exit(1)
    q = Queue(os.path.join(HERE, "agent_queue.db"))
    stop = threading.Event()
    log.info("بدء البرنامج — القارئ: %s — الخادم: %s — في الانتظار: %d",
             cfg["READER_KEY"], cfg["SERVER_URL"], q.size())
    threading.Thread(target=sender, args=(cfg, q, stop), daemon=True).start()
    threading.Thread(target=keepalive, args=(cfg, stop), daemon=True).start()
    threading.Thread(target=self_test, args=(cfg,), daemon=True).start()
    threading.Thread(target=heartbeat, args=(cfg, stop), daemon=True).start()
    try:
        read_loop(cfg, q, stop)
        while not stop.wait(1):          # إن فشل تحميل pyscard يبقى البرنامج يرسل ما في الطابور
            pass
    except KeyboardInterrupt:
        stop.set()


if __name__ == "__main__":
    main()
