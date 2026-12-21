"""نقل الطلاب وسجلاتهم بين المدارس، وملف إنجاز الطالب، والحذف بعد سنة."""
import datetime
import itertools

import pytest

from .conftest import auth_header, make_token

_n = itertools.count(1)


def _school(db, name, level, gender="بنين"):
    return db["execute"](
        "INSERT INTO schools (name, code, study_type, level, gender_type, is_suspended) VALUES (%s,%s,%s,%s,%s,0)",
        (name, f"TRF{next(_n):04d}", "صباحي", level, gender))


def _student(db, school, name, grade, room="أ"):
    return db["execute"](
        "INSERT INTO students (school_id, full_name, student_code, grade, room, detailed_scores, daily_attendance) "
        "VALUES (%s,%s,%s,%s,%s,'{}','{}')", (school, name, f"TRFS{next(_n):05d}", grade, room))


def _grades(db, student, year, subject, **periods):
    vals = {k: 0 for k in ("month1", "month2", "midterm", "month3", "month4", "final")}
    vals.update(periods)
    db["execute"](
        "INSERT INTO student_grades (student_id, academic_year_id, subject_name, month1, month2, midterm, month3, month4, final) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (student, year, subject, vals["month1"], vals["month2"], vals["midterm"], vals["month3"], vals["month4"], vals["final"]))


def _hdr(role, sid, **extra):
    return auth_header(make_token({"id": sid, "role": role, "name": "x", **extra}))


@pytest.fixture
def world(db, seed):
    primary_a = _school(db, "ابتدائية نقل أ", "ابتدائي")
    primary_b = _school(db, "ابتدائية نقل ب", "ابتدائي")
    inter = _school(db, "متوسطة نقل", "متوسطة")
    prep = _school(db, "إعدادية نقل", "إعدادية")
    girls_inter = _school(db, "متوسطة بنات", "متوسطة", "بنات")
    return {"pa": primary_a, "pb": primary_b, "inter": inter, "prep": prep, "girls": girls_inter, "year": seed["year_id"]}


class TestPromotionKeepsRecord:
    def test_grades_stay_and_placement_is_recorded(self, client, db, world):
        s = _student(db, world["pa"], "طالب ترقية", "ابتدائي - الثاني الابتدائي")
        _grades(db, s, world["year"], "الرياضيات", month1=8, final=9)
        r = client.post(f"/api/student/{s}/promote", json={"new_grade": "ابتدائي - الثالث الابتدائي"},
                        headers=_hdr("school", world["pa"]))
        assert r.status_code == 200
        assert db["query"]("SELECT * FROM student_grades WHERE student_id=%s", (s,))
        p = db["query_one"]("SELECT * FROM student_placements WHERE student_id=%s", (s,))
        assert p["grade"] == "ابتدائي - الثاني الابتدائي" and p["result"] == "promoted"
        rec = client.get(f"/api/student/{s}/record", headers=_hdr("school", world["pa"])).get_json()["record"]
        assert rec["years"][0]["grade"] == "ابتدائي - الثاني الابتدائي"

    def test_final_grade_cannot_be_promoted_inside_the_school(self, client, db, world):
        s = _student(db, world["pa"], "سادس", "ابتدائي - السادس الابتدائي")
        r = client.post(f"/api/student/{s}/promote", json={"new_grade": "x"}, headers=_hdr("school", world["pa"]))
        assert r.status_code == 409
        bulk = client.post("/api/students/promote-many", json={"student_ids": [s], "new_grade": "x"},
                           headers=_hdr("school", world["pa"])).get_json()
        assert bulk["promoted_count"] == 0 and bulk["failed_count"] == 1


class TestSameYearTransfer:
    def test_full_move_with_receiver_choosing_class(self, client, db, world):
        s = _student(db, world["pa"], "طالب منقول", "ابتدائي - الخامس الابتدائي")
        _grades(db, s, world["year"], "العلوم", month1=70, final=80)
        db["execute"]("INSERT INTO student_attendance (student_id, academic_year_id, attendance_date, status) VALUES (%s,%s,%s,'present')",
                      (s, world["year"], "2025-10-01"))
        send = _hdr("school", world["pa"])
        recv = _hdr("school", world["pb"])
        r = client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": world["pb"], "note": "انتقال سكن"}, headers=send)
        assert r.status_code == 201
        tid = r.get_json()["id"]
        # لا يزال في المدرسة المرسِلة حتى القبول
        assert db["query_one"]("SELECT school_id FROM students WHERE id=%s", (s,))["school_id"] == world["pa"]
        incoming = client.get("/api/transfers?box=incoming", headers=recv).get_json()["transfers"]
        assert any(t["id"] == tid for t in incoming)
        detail = client.get(f"/api/transfers/{tid}", headers=recv).get_json()["transfer"]
        assert detail["snapshot"]["student"]["full_name"] == "طالب منقول"
        # المرسِلة لا تقبل بدل المستقبِلة
        assert client.post(f"/api/transfers/{tid}/accept", json={"grade_name": "الخامس الابتدائي", "room": "ب"}, headers=send).status_code == 404
        ok = client.post(f"/api/transfers/{tid}/accept", json={"grade_name": "الخامس الابتدائي", "room": "ب"}, headers=recv)
        assert ok.status_code == 200
        row = db["query_one"]("SELECT school_id, grade, room, status FROM students WHERE id=%s", (s,))
        assert (row["school_id"], row["grade"], row["room"]) == (world["pb"], "ابتدائي - الخامس الابتدائي", "ب")
        # كل شيء انتقل معه
        assert db["query"]("SELECT 1 FROM student_grades WHERE student_id=%s", (s,))
        assert db["query"]("SELECT 1 FROM student_attendance WHERE student_id=%s", (s,))
        place = db["query_one"]("SELECT school_id, result FROM student_placements WHERE student_id=%s", (s,))
        assert place["school_id"] == world["pa"] and place["result"] == "transferred"
        # وللمرسِلة نسخة مرجعية
        kept = client.get(f"/api/transfers/{tid}", headers=send).get_json()["transfer"]
        assert kept["status"] == "accepted" and kept["snapshot"]["years"]
        # والمدرسة القديمة لم تعد ترى الطالب
        listed = client.get(f"/api/school/{world['pa']}/students", headers=send).get_json()
        assert all(x["id"] != s for x in (listed if isinstance(listed, list) else listed.get("students", [])))

    def test_rules_stage_gender_and_visibility(self, client, db, world):
        s = _student(db, world["pa"], "قاعدة", "ابتدائي - الرابع الابتدائي")
        send = _hdr("school", world["pa"])
        # المرحلة نفسها فقط
        assert client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": world["inter"]}, headers=send).status_code == 400
        # بنين ← بنات مرفوض
        girls_primary = _school(db, "ابتدائية بنات", "ابتدائي", "بنات")
        assert client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": girls_primary}, headers=send).status_code == 400
        # مدرسة أخرى لا ترى/تنفذ على طالب ليس لها
        assert client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": world["pb"]},
                           headers=_hdr("school", world["pb"])).status_code == 404
        # طلب واحد معلّق للطالب
        assert client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": world["pb"]}, headers=send).status_code == 201
        assert client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": world["pb"]}, headers=send).status_code == 409

    def test_reject_and_cancel_leave_student_in_place(self, client, db, world):
        s = _student(db, world["pa"], "رفض", "ابتدائي - الرابع الابتدائي")
        send, recv = _hdr("school", world["pa"]), _hdr("school", world["pb"])
        t1 = client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": world["pb"]}, headers=send).get_json()["id"]
        assert client.post(f"/api/transfers/{t1}/reject", json={"reason": "لا مقاعد"}, headers=recv).status_code == 200
        t2 = client.post("/api/transfers", json={"kind": "transfer", "student_id": s, "to_school_id": world["pb"]}, headers=send).get_json()["id"]
        assert client.post(f"/api/transfers/{t2}/cancel", headers=send).status_code == 200
        assert db["query_one"]("SELECT school_id FROM students WHERE id=%s", (s,))["school_id"] == world["pa"]


class TestStagePromotionBetweenSchools:
    def test_primary_to_intermediate_only_for_sixth_grade(self, client, db, world):
        four = _student(db, world["pa"], "رابع", "ابتدائي - الرابع الابتدائي")
        six = _student(db, world["pa"], "سادس مرسل", "ابتدائي - السادس الابتدائي")
        send = _hdr("school", world["pa"])
        assert client.post("/api/transfers", json={"kind": "promotion", "student_id": four, "to_school_id": world["inter"]}, headers=send).status_code == 400
        # لا ينتقل لمدرسة من المرحلة نفسها ولا لإعدادية مباشرة
        assert client.post("/api/transfers", json={"kind": "promotion", "student_id": six, "to_school_id": world["pb"]}, headers=send).status_code == 400
        assert client.post("/api/transfers", json={"kind": "promotion", "student_id": six, "to_school_id": world["prep"]}, headers=send).status_code == 400
        targets = client.get(f"/api/transfers/targets?kind=promotion&student_id={six}", headers=send).get_json()["schools"]
        assert world["inter"] in {t["id"] for t in targets}
        assert {t["level"] for t in targets} == {"متوسطة"}   # المرحلة التالية فقط

        _grades(db, six, world["year"], "العلوم", month1=85, final=90)
        tid = client.post("/api/transfers", json={"kind": "promotion", "student_id": six, "to_school_id": world["inter"]}, headers=send).get_json()["id"]
        ok = client.post(f"/api/transfers/{tid}/accept", json={"grade_name": "الأول المتوسط", "room": "أ"}, headers=_hdr("school", world["inter"]))
        assert ok.status_code == 200
        row = db["query_one"]("SELECT school_id, grade FROM students WHERE id=%s", (six,))
        assert row["school_id"] == world["inter"] and row["grade"] == "متوسطة - الأول المتوسط"
        # المدرسة الجديدة ترى سجله الأكاديمي القديم للمراجعة
        rec = client.get(f"/api/student/{six}/record", headers=_hdr("school", world["inter"])).get_json()["record"]
        assert rec["years"][0]["subjects"][0]["name"] == "العلوم"
        assert rec["placements"][0]["school_name"] == "ابتدائية نقل أ"

    def test_intermediate_third_grade_goes_to_prep_and_prep_final_has_no_next(self, client, db, world):
        third = _student(db, world["inter"], "ثالث", "متوسطة - الثالث المتوسط")
        r = client.post("/api/transfers", json={"kind": "promotion", "student_id": third, "to_school_id": world["prep"]}, headers=_hdr("school", world["inter"]))
        assert r.status_code == 201
        sixth_prep = _student(db, world["prep"], "سادس علمي", "إعدادية - السادس العلمي")
        assert client.post("/api/transfers", json={"kind": "promotion", "student_id": sixth_prep, "to_school_id": world["inter"]},
                           headers=_hdr("school", world["prep"])).status_code == 400


class TestExternalTransferAndPurge:
    def test_leaves_lists_blocks_login_and_is_deleted_a_year_after_export(self, client, db, world):
        s = _student(db, world["pa"], "خارجي", "ابتدائي - الخامس الابتدائي")
        code = db["query_one"]("SELECT student_code FROM students WHERE id=%s", (s,))["student_code"]
        _grades(db, s, world["year"], "العلوم", month1=60, final=75)
        send = _hdr("school", world["pa"])
        r = client.post("/api/transfers", json={"kind": "external", "student_id": s, "external_school_name": "مدرسة الأمل الأهلية"}, headers=send)
        assert r.status_code == 201
        tid = r.get_json()["id"]
        assert db["query_one"]("SELECT status FROM students WHERE id=%s", (s,))["status"] == "transferred_out"
        listed = client.get(f"/api/school/{world['pa']}/students", headers=send).get_json()
        assert all(x["id"] != s for x in (listed if isinstance(listed, list) else listed.get("students", [])))
        assert client.post("/api/student/login", json={"code": code}).status_code == 403

        # لم يُنزَّل السجل بعد: لا حذف مهما مرّ من وقت
        from core.routes.transfers import purge_expired_transfers
        far = datetime.datetime.utcnow() + datetime.timedelta(days=900)
        assert purge_expired_transfers(far) == 0
        assert db["query"]("SELECT 1 FROM students WHERE id=%s", (s,))

        rec = client.get(f"/api/transfers/{tid}/record", headers=send).get_json()
        assert rec["record"]["student"]["full_name"] == "خارجي" and rec["transfer"]["purge_after"]
        # قبل مرور السنة لا حذف
        assert purge_expired_transfers(datetime.datetime.utcnow() + datetime.timedelta(days=300)) == 0
        assert db["query"]("SELECT 1 FROM students WHERE id=%s", (s,))
        # بعد سنة ويوم: تُحذف كل بياناته ولا يبقى إلا أثر بلا بيانات
        assert purge_expired_transfers(datetime.datetime.utcnow() + datetime.timedelta(days=366)) == 1
        assert not db["query"]("SELECT 1 FROM students WHERE id=%s", (s,))
        assert not db["query"]("SELECT 1 FROM student_grades WHERE student_id=%s", (s,))
        assert not db["query"]("SELECT 1 FROM student_placements WHERE student_id=%s", (s,))
        t = db["query_one"]("SELECT status, snapshot, student_name FROM student_transfers WHERE id=%s", (tid,))
        assert t["status"] == "purged" and t["snapshot"] is None and t["student_name"] == "(محذوف)"

    def test_restore_before_purge(self, client, db, world):
        s = _student(db, world["pa"], "عائد", "ابتدائي - الرابع الابتدائي")
        send = _hdr("school", world["pa"])
        tid = client.post("/api/transfers", json={"kind": "external", "student_id": s, "external_school_name": "x"}, headers=send).get_json()["id"]
        assert client.post(f"/api/transfers/{tid}/restore", headers=send).status_code == 200
        assert db["query_one"]("SELECT status FROM students WHERE id=%s", (s,))["status"] == "active"


class TestAchievementFile:
    def _sixth(self, db, world, name="ناجح"):
        school = world["prep"]
        for subj in ("الرياضيات", "الفيزياء"):
            if not db["query"]("SELECT 1 FROM subjects WHERE school_id=%s AND name=%s AND grade_level=%s", (school, subj, "السادس العلمي")):
                db["execute"]("INSERT INTO subjects (school_id, name, grade_level) VALUES (%s,%s,%s)", (school, subj, "السادس العلمي"))
        return _student(db, school, name, "إعدادية - السادس العلمي")

    def test_eligible_after_passing_every_school_subject(self, client, db, world):
        s = self._sixth(db, world)
        _grades(db, s, world["year"], "الرياضيات", month1=88, midterm=90, final=95)
        _grades(db, s, world["year"], "الفيزياء", month1=70, final=82)
        r = client.get(f"/api/student/{s}/achievement", headers=_hdr("student", s)).get_json()
        assert r["eligible"] and r["terminal_kind"] == "school_end" and not r["partial"]
        assert r["stats"]["overall_percent"] > 80 and r["badges"]
        assert "الجامعة" in r["message"]

    def test_not_eligible_when_a_subject_missing_or_failed(self, client, db, world):
        s = self._sixth(db, world, "راسب")
        _grades(db, s, world["year"], "الرياضيات", month1=90, final=95)
        r = client.get(f"/api/student/{s}/achievement", headers=_hdr("student", s)).get_json()
        assert not r["eligible"] and r["unmet"][0]["subject"] == "الفيزياء"
        _grades(db, s, world["year"], "الفيزياء", month1=20, final=30)
        r = client.get(f"/api/student/{s}/achievement", headers=_hdr("student", s)).get_json()
        assert not r["eligible"] and "النجاح" in r["unmet"][0]["reason"]

    def test_partial_for_ministerial_grades_and_not_for_other_grades(self, client, db, world):
        six = _student(db, world["pa"], "سادس ابتدائي", "ابتدائي - السادس الابتدائي")
        db["execute"]("INSERT INTO subjects (school_id, name, grade_level) VALUES (%s,%s,%s)", (world["pa"], "العربي", "السادس الابتدائي"))
        _grades(db, six, world["year"], "العربي", month1=80, final=85)
        r = client.get(f"/api/student/{six}/achievement", headers=_hdr("student", six)).get_json()
        assert r["eligible"] and r["partial"] and "وزاري" in r["note"]
        four = _student(db, world["pa"], "رابع", "ابتدائي - الرابع الابتدائي")
        _grades(db, four, world["year"], "العربي", month1=9, final=9)
        assert not client.get(f"/api/student/{four}/achievement", headers=_hdr("student", four)).get_json()["eligible"]

    def test_access_is_limited_to_self_and_own_school(self, client, db, world):
        s = self._sixth(db, world, "خصوصية")
        other = _student(db, world["prep"], "آخر", "إعدادية - السادس الأدبي")
        assert client.get(f"/api/student/{s}/achievement", headers=_hdr("student", other)).status_code == 404
        assert client.get(f"/api/student/{s}/achievement", headers=_hdr("school", world["pa"])).status_code == 404
        assert client.get(f"/api/student/{s}/achievement", headers=_hdr("school", world["prep"])).status_code == 200

    def test_complete_stage_hands_off_the_student(self, client, db, world):
        s = self._sixth(db, world, "إنهاء")
        h = _hdr("school", world["prep"])
        assert client.post(f"/api/student/{s}/complete-stage", json={"result": "passed"}, headers=h).status_code == 200
        assert db["query_one"]("SELECT status FROM students WHERE id=%s", (s,))["status"] == "completed"
        four = _student(db, world["pa"], "ليس نهائياً", "ابتدائي - الرابع الابتدائي")
        assert client.post(f"/api/student/{four}/complete-stage", json={"result": "passed"}, headers=_hdr("school", world["pa"])).status_code == 400
