"""خيط قراءة بطاقات NFC عبر PC/SC (pyscard) + ناقل أحداث بسيط.

يدعم عدة قرّاء في الوقت نفسه؛ كل حدث يحمل اسم القارئ الذي مُسحت عنده البطاقة
ليتم ربطه بقاعة/صف محدد في قاعدة البيانات.
"""
import os
import threading
import time

_lock = threading.Lock()
_events, _seq, _started = [], 0, False
_readers = []
STATUS = {"state": "init", "msg": "جارٍ البدء"}


def push(uid, reader_key="", kind="scan", **extra):
    """kind="scan": مسحة خام من القارئ؛ kind="result": نتيجة معالجتها في الخادم."""
    global _seq
    with _lock:
        _seq += 1
        _events.append({"seq": _seq, "kind": kind, "uid": uid, "reader": reader_key,
                        "ts": time.time(), **extra})
        del _events[:-200]


def publish(uid, reader_key, result, held=False, school_id=None):
    push(uid, reader_key, kind="result", result=result, held=held, school_id=school_id)


def seq():
    with _lock:
        return _seq


def after(n, kind=None):
    with _lock:
        return [e for e in _events if e["seq"] > n and (kind is None or e["kind"] == kind)]


def available():
    with _lock:
        return list(_readers)


def _read_uid(r):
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


def _loop():
    try:
        from smartcard.System import readers
    except ImportError:
        STATUS.update(state="no_pyscard", msg="pyscard غير مثبت")
        return
    want = os.getenv("NFC_READER", "").lower()
    last, errs = {}, {}
    while True:
        try:
            rs = [r for r in readers() if want in str(r).lower()]
            with _lock:
                _readers[:] = [str(r) for r in rs]
            names = {str(r) for r in rs}
            for k in [k for k in last if k not in names]:
                last.pop(k, None)
                errs.pop(k, None)
            if not rs:
                STATUS.update(state="no_reader", msg="لا يوجد قارئ")
                time.sleep(1)
                continue
            STATUS.update(state="ready", msg="")
        except Exception as e:
            STATUS.update(state="error", msg=str(e)[:60])
            time.sleep(1)
            continue
        for r in rs:
            name = str(r)
            try:
                uid = _read_uid(r)
                errs[name] = 0
                if uid != last.get(name):
                    last[name] = uid
                    push(uid, name)
            except Exception as e:
                n = type(e).__name__
                if "NoCard" in n or "CardConnection" in n:
                    last[name] = None
                elif "no service" in str(e).lower():
                    pass
                else:
                    # بعد 3 أخطاء متتالية نصفّر آخر UID كي لا تُتجاهل بطاقة أُعيدت بعد العطل
                    errs[name] = errs.get(name, 0) + 1
                    if errs[name] >= 3:
                        last[name] = None
                    STATUS.update(state="error", msg=("%s: %s" % (name, e))[:60])
        time.sleep(0.3)


def start():
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_loop, daemon=True).start()
