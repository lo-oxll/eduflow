"""تشغيل EduFlow + حضور البطاقات في تطبيق واحد على ويندوز (waitress).

    python serve.py            # نافذة ظاهرة
    pythonw serve.py           # بلا نافذة (تستخدمه مهمة بدء التشغيل)
"""
import logging
import logging.handlers
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)  # مهمة مجدول المهام تبدأ من system32؛ نثبّت مجلد المشروع

for _name in ("nfc.env", ".env"):
    _env = os.path.join(BASE, _name)
    if not os.path.exists(_env):
        continue
    with open(_env, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

_handler = logging.handlers.RotatingFileHandler(
    os.path.join(BASE, "server.log"), maxBytes=2_000_000, backupCount=3, encoding="utf-8")
logging.basicConfig(level=logging.INFO, handlers=[_handler],
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")

from waitress import serve  # noqa: E402

from server import app  # noqa: E402

if __name__ == "__main__":
    host = os.getenv("NFC_HOST", "0.0.0.0")
    port = int(os.getenv("NFC_PORT") or os.getenv("PORT", "8000"))
    threads = int(os.getenv("NFC_THREADS", "8"))
    logging.getLogger("nfc").info("starting merged server on %s:%s threads=%s", host, port, threads)
    try:
        serve(app, host=host, port=port, threads=threads)
    except Exception:
        logging.getLogger("nfc").exception("server stopped")
        sys.exit(1)
