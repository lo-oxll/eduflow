"""ترحيل بيانات SQLite (school.db و nfc_attendance.db) إلى PostgreSQL / Supabase.

    python scripts/migrate_to_postgresql.py --dry-run     # تجربة بلا حفظ
    python scripts/migrate_to_postgresql.py               # ترحيل EduFlow
    python scripts/migrate_to_postgresql.py --nfc         # + بيانات حضور البطاقات

المتطلبات:
  * DATABASE_URL في .env (رابط Supabase pooler).
  * أوقف الخادم المحلي قبل الترحيل حتى لا تتغير الملفات أثناء القراءة.

الخصائص:
  * يحافظ على قيم id كما هي (لا تنكسر العلاقات بين الجداول).
  * يرتّب الجداول تلقائياً حسب المفاتيح الأجنبية.
  * آمن للتكرار: الصفوف الموجودة مسبقاً تُتخطى (ON CONFLICT DO NOTHING).
  * فشل صف واحد لا يُلغي بقية الجدول، ويُطبع سببه.
  * يعيد ضبط عدّادات id بعد النسخ.
  * إنشاء الجداول (المخطط) يُحفظ دائماً حتى مع --dry-run؛ البيانات فقط تُلغى.
"""
import argparse
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.append(str(ROOT / "core"))  # append: core/email.py must not shadow the stdlib "email"

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
load_dotenv(ROOT / "nfc.env")

SKIP_TABLES = {"sqlite_sequence", "alembic_version"}
_EMPTY_IS_NULL = {"date", "timestamp without time zone", "timestamp with time zone",
                  "time without time zone", "integer", "bigint", "smallint", "numeric",
                  "double precision", "real", "json", "jsonb"}


def convert_value(value, pg_type):
    """تحويل قيمة SQLite إلى ما يقبله عمود PostgreSQL."""
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    if pg_type == "boolean":
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "t", "yes")
        return bool(value)
    if isinstance(value, str) and value.strip() == "" and pg_type in _EMPTY_IS_NULL:
        return None
    if pg_type in ("integer", "bigint", "smallint") and isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def topo_order(tables, edges):
    """edges: (child, parent). يرجع الجداول بحيث يأتي الأب قبل الابن."""
    tables = sorted(tables)
    parents = {t: set() for t in tables}
    for child, parent in edges:
        if child in parents and parent in parents and child != parent:
            parents[child].add(parent)
    ordered, done = [], set()
    while len(ordered) < len(tables):
        ready = [t for t in tables if t not in done and parents[t] <= done]
        if not ready:  # دورة مراجع: أضف الباقي كما هو
            ready = [t for t in tables if t not in done]
        for t in ready:
            ordered.append(t)
            done.add(t)
    return ordered


def _q(name):
    return '"' + name.replace('"', '""') + '"'


class Migrator:
    def __init__(self, sqlite_path, dry_run=False):
        self.sqlite_path = sqlite_path
        self.dry_run = dry_run
        self.src = None
        self.pg = None

    def connect(self):
        if not os.path.exists(self.sqlite_path):
            raise FileNotFoundError(f"ملف SQLite غير موجود: {self.sqlite_path}")
        self.src = sqlite3.connect(self.sqlite_path)
        self.src.row_factory = sqlite3.Row
        import psycopg2
        from database import get_sqlalchemy_url
        url = get_sqlalchemy_url()
        if not url:
            raise RuntimeError("DATABASE_URL غير مضبوط في .env")
        self.pg = psycopg2.connect(url, connect_timeout=30)
        print(f"[OK] المصدر: {self.sqlite_path}")

    def close(self):
        for c in (self.src, self.pg):
            try:
                c.close()
            except Exception:
                pass

    def _fetch(self, sql, params=None):
        cur = self.pg.cursor()
        cur.execute(sql, params)
        return cur.fetchall()

    def sqlite_tables(self):
        rows = self.src.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
        return [r[0] for r in rows if r[0] not in SKIP_TABLES]

    def pg_columns(self, table):
        rows = self._fetch("SELECT column_name, data_type FROM information_schema.columns "
                           "WHERE table_schema='public' AND table_name=%s", (table,))
        return dict(rows)

    def fk_edges(self):
        rows = self._fetch("""SELECT cl.relname, pcl.relname
                              FROM pg_constraint c
                              JOIN pg_class cl ON cl.oid = c.conrelid
                              JOIN pg_class pcl ON pcl.oid = c.confrelid
                              JOIN pg_namespace n ON n.oid = cl.relnamespace
                              WHERE c.contype='f' AND n.nspname='public'""")
        return [(a, b) for a, b in rows]

    def migrate_table(self, table, pgcols):
        src_cols = [r[1] for r in self.src.execute(f"PRAGMA table_info({_q(table)})").fetchall()]
        cols = [c for c in src_cols if c in pgcols]
        dropped = [c for c in src_cols if c not in pgcols]
        if dropped:
            print(f"  [تنبيه] أعمدة غير موجودة في PostgreSQL وتم تجاهلها: {dropped}")
        rows = self.src.execute(f"SELECT {', '.join(_q(c) for c in cols)} FROM {_q(table)}").fetchall()
        if not rows:
            print(f"  {table}: فارغ")
            return 0, 0
        sql = (f"INSERT INTO public.{_q(table)} ({', '.join(_q(c) for c in cols)}) "
               f"VALUES ({', '.join(['%s'] * len(cols))}) ON CONFLICT DO NOTHING")
        cur = self.pg.cursor()
        inserted = failed = 0
        for row in rows:
            values = [convert_value(row[c], pgcols[c]) for c in cols]
            cur.execute("SAVEPOINT mig_row")
            try:
                cur.execute(sql, values)
                inserted += max(cur.rowcount, 0)
                cur.execute("RELEASE SAVEPOINT mig_row")
            except Exception as exc:
                cur.execute("ROLLBACK TO SAVEPOINT mig_row")
                failed += 1
                if failed <= 3:
                    print(f"  [فشل صف] {table}: {str(exc).splitlines()[0]}")
        skipped = len(rows) - inserted - failed
        print(f"  {table}: {inserted} جديد، {skipped} موجود مسبقاً، {failed} فشل (من {len(rows)})")
        return inserted, failed

    def reset_sequences(self, tables):
        cur = self.pg.cursor()
        for table in tables:
            cur.execute("SELECT pg_get_serial_sequence(%s, 'id')", (f"public.{_q(table)}",))
            seq = cur.fetchone()
            if not seq or not seq[0]:
                continue
            cur.execute(f"SELECT COALESCE(MAX(id), 0) + 1 FROM public.{_q(table)}")
            cur.execute("SELECT setval(%s, %s, false)", (seq[0], cur.fetchone()[0]))

    def run(self):
        self.connect()
        try:
            pg_tables = {t for (t,) in self._fetch("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
            src_tables = self.sqlite_tables()
            wanted = [t for t in src_tables if t in pg_tables]
            missing = [t for t in src_tables if t not in pg_tables]
            if missing:
                print(f"[تنبيه] جداول غير موجودة في Supabase وسيتم تخطيها: {missing}")
            order = topo_order(wanted, self.fk_edges())
            total_failed = 0
            for table in order:
                print(f"[جدول] {table}")
                _, failed = self.migrate_table(table, self.pg_columns(table))
                total_failed += failed
            self.reset_sequences(order)
            counts = {t: self._fetch(f"SELECT COUNT(*) FROM public.{_q(t)}")[0][0] for t in order}
            if self.dry_run:
                self.pg.rollback()
                print("\n[تجربة] لم تُحفظ البيانات (--dry-run).")
            else:
                self.pg.commit()
                print("\n[OK] تم الحفظ.")
            print("\nالتحقق من الأعداد (SQLite → Supabase بعد النسخ):")
            for table in order:
                src_n = self.src.execute(f"SELECT COUNT(*) FROM {_q(table)}").fetchone()[0]
                flag = "" if counts[table] >= src_n else "   <-- ناقص"
                print(f"  {table}: {src_n} → {counts[table]}{flag}")
            if total_failed:
                print(f"\n[تحذير] {total_failed} صف لم يُنقل. راجع رسائل الفشل أعلاه قبل الاعتماد على Supabase.")
            return total_failed == 0
        except Exception:
            self.pg.rollback()
            raise
        finally:
            self.close()


def ensure_schema(include_nfc):
    """ينشئ الجداول في Supabase قبل النسخ (EduFlow، وحضور البطاقات عند الطلب)."""
    # وضع production يمنع إنشاء مدير تجريبي يتعارض مع مديرك الحقيقي المنقول.
    os.environ["NODE_ENV"] = "production"
    os.environ.pop("ALLOW_BOOTSTRAP_ADMIN", None)
    import database
    database.init_db()
    if include_nfc:
        from nfc_attendance import init_db as nfc_init
        nfc_init(database.get_sqlalchemy_url())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="نفّذ كل شيء ثم تراجع عن البيانات بلا حفظ")
    ap.add_argument("--nfc", action="store_true", help="انقل أيضاً بيانات حضور البطاقات")
    ap.add_argument("--school-db", default=os.getenv("SQLITE_PATH") or str(ROOT / "school.db"))
    ap.add_argument("--nfc-db", default=os.getenv("NFC_SQLITE_PATH") or str(ROOT / "nfc_attendance.db"))
    args = ap.parse_args()

    ensure_schema(args.nfc)
    ok = Migrator(args.school_db, args.dry_run).run()
    if args.nfc:
        print("\n" + "=" * 60 + "\nحضور البطاقات\n" + "=" * 60)
        ok = Migrator(args.nfc_db, args.dry_run).run() and ok
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
