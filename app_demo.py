# تشغيل مستقل للاختبار:  python app_demo.py   ثم افتح http://localhost:5000/nfc/
from flask import Flask, redirect
from nfc_attendance import register_nfc

app = Flask(__name__)
register_nfc(app)  # NFC_SIMULATE=1 لتفعيل مربع المحاكاة بدون قارئ


@app.route("/")
def home():
    return redirect("/nfc/")


if __name__ == "__main__":
    # عملية واحدة فقط (القارئ يعمل في thread واحد) — لا تستخدم عدة workers
    import os
    app.run(os.getenv("NFC_HOST", "0.0.0.0"), 5000, threaded=True)
