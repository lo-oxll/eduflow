"""Regression tests for bugs found during the full-system review."""


class TestTeachersWithAssignments:
    def test_listing_works_on_the_active_database(self, client, auth, seed):
        # Used to 500 on SQLite: "DISTINCT aggregates must have exactly one argument"
        response = client.get(
            f"/api/school/{seed['school_a']}/teachers-with-assignments", headers=auth("school_a")
        )
        assert response.status_code == 200
        teachers = response.get_json()["teachers"]
        assert any(t["id"] == seed["teacher_a"] for t in teachers)
        mine = next(t for t in teachers if t["id"] == seed["teacher_a"])
        assert "الرياضيات" in mine["subject_names"]
        assert mine["assignment_count"] >= 1

    def test_year_filter_works(self, client, auth, seed):
        response = client.get(
            f"/api/school/{seed['school_a']}/teachers-with-assignments"
            f"?academic_year_id={seed['year_id']}",
            headers=auth("school_a"),
        )
        assert response.status_code == 200

    def test_other_school_is_denied(self, client, auth, seed):
        assert client.get(
            f"/api/school/{seed['school_b']}/teachers-with-assignments", headers=auth("school_a")
        ).status_code == 403


class TestPerformanceEndpoints:
    def test_anonymous_and_non_admin_are_rejected(self, client, auth):
        for path in ("/api/performance/stats", "/api/performance/system",
                     "/api/performance/endpoint/x"):
            assert client.get(path).status_code == 401
            assert client.get(path, headers=auth("school_a")).status_code == 403

    def test_unknown_endpoint_does_not_crash(self, client, auth):
        response = client.get("/api/performance/endpoint/never-called", headers=auth("admin"))
        assert response.status_code == 200
        assert "error" in response.get_json()

    def test_known_endpoint_details(self, client, auth):
        client.get("/health")
        response = client.get("/api/performance/endpoint/health_check", headers=auth("admin"))
        assert response.status_code == 200
        body = response.get_json()
        assert body["total_requests"] >= 1
        assert 0 <= body["success_rate"] <= 1


class TestStudentPortalAccess:
    def test_student_can_read_academic_years_of_own_school(self, client, auth, seed):
        response = client.get(
            f"/api/school/{seed['school_a']}/academic-years", headers=auth("student_a")
        )
        assert response.status_code == 200
        assert response.get_json()["academic_years"]

    def test_student_cannot_read_other_school(self, client, auth, seed):
        assert client.get(
            f"/api/school/{seed['school_b']}/academic-years", headers=auth("student_a")
        ).status_code == 403
        assert client.get(
            f"/api/school/{seed['school_b']}/class-averages?grade=x", headers=auth("student_a")
        ).status_code == 403

    def test_student_can_read_class_averages_of_own_school(self, client, auth, seed):
        assert client.get(
            f"/api/school/{seed['school_a']}/class-averages?grade=x", headers=auth("student_a")
        ).status_code == 200

    def test_student_still_cannot_use_school_management_routes(self, client, auth, seed):
        assert client.get(
            f"/api/school/{seed['school_a']}/students", headers=auth("student_a")
        ).status_code == 403

    def test_student_login_sets_session_cookie(self, client, seed):
        response = client.post("/api/student/login",
                               json={"code": "STUA001", "password": seed["passwords"]["student_a"]})
        assert response.status_code == 200
        assert response.get_json()["token"]
        assert "eduflow_token" in response.headers.get("Set-Cookie", "")


class TestGradesPayloadValidation:
    def test_malformed_payloads_are_rejected_not_500(self, client, auth, seed):
        url = f"/api/student/{seed['student_a']}/grades/{seed['year_id']}"
        for body in ({"grades": []}, {"grades": {"math": "x"}}, {"grades": {"math": {"month1": "abc"}}}):
            assert client.put(url, headers=auth("school_a"), json=body).status_code == 400

    def test_out_of_range_scores_are_rejected(self, client, auth, seed):
        url = f"/api/student/{seed['student_a']}/grades/{seed['year_id']}"
        assert client.put(url, headers=auth("school_a"),
                          json={"grades": {"الرياضيات": {"month1": 150}}}).status_code == 400
        assert client.put(url, headers=auth("school_a"),
                          json={"grades": {"الرياضيات": {"month1": -1}}}).status_code == 400

    def test_valid_scores_are_saved(self, client, auth, seed):
        url = f"/api/student/{seed['student_a']}/grades/{seed['year_id']}"
        assert client.put(url, headers=auth("school_a"),
                          json={"grades": {"الرياضيات": {"month1": 80, "final": 90}}}).status_code == 200


class TestContentSecurityPolicy:
    def test_dashboards_load_chartjs_and_xlsx_from_same_origin(self, client):
        # CSP لا يسمح بنصوص CDN، لذا تُحمَّل Chart.js وSheetJS من assets/vendor (وإلا تتعطل الرسوم والتصدير)
        csp = client.get("/health").headers["Content-Security-Policy"]
        script_src = next(p for p in csp.split(";") if p.strip().startswith("script-src"))
        assert "cdn.jsdelivr.net" not in script_src and "cdn.sheetjs.com" not in script_src
        for page, libs in (("school-dashboard.html", ("chart.umd.js", "xlsx.full.min.js")),
                           ("teacher-portal.html", ("chart.umd.js",)),
                           ("admin-dashboard.html", ("xlsx.full.min.js",))):
            html = client.get("/" + page).get_data(as_text=True)
            assert "https://cdn.jsdelivr.net" not in html and "https://cdn.sheetjs.com" not in html
            for lib in libs:
                assert "assets/vendor/" + lib in html
                assert client.get("/assets/vendor/" + lib).status_code == 200


class TestStoredXssDefence:
    PAYLOAD = '<img src=x onerror=alert(1)>"\'\\'

    def test_markup_in_input_is_neutralised_before_storage(self, client, auth, seed, db):
        response = client.post(
            f"/api/school/{seed['school_a']}/student", headers=auth("school_a"),
            json={"full_name": self.PAYLOAD, "grade": "ابتدائي - الخامس الابتدائي", "room": "1"},
        )
        assert response.status_code == 201
        sid = response.get_json()["student"]["id"]
        stored = db["query_one"]("SELECT full_name FROM students WHERE id = %s", (sid,))["full_name"]
        for ch in '<>"\'\\':
            assert ch not in stored
        db["execute"]("DELETE FROM students WHERE id = %s", (sid,))

    def test_markup_already_in_database_is_neutralised_on_output(self, client, auth, seed, db):
        sid = db["execute"](
            "INSERT INTO students (school_id, full_name, student_code, grade, room) VALUES (%s,%s,%s,%s,%s)",
            (seed["school_a"], self.PAYLOAD, "XSS-LEGACY-1", "ابتدائي - الخامس الابتدائي", "1"),
        )
        body = client.get(f"/api/school/{seed['school_a']}/students", headers=auth("school_a")).get_data(as_text=True)
        assert "<img" not in body and "onerror=alert(1)>" not in body
        db["execute"]("DELETE FROM students WHERE id = %s", (sid,))

    def test_json_columns_keep_working(self, client, auth, seed):
        response = client.get(f"/api/school/{seed['school_a']}/students", headers=auth("school_a"))
        for student in response.get_json()["students"]:
            import json
            json.loads(student.get("detailed_scores") or "{}")
            json.loads(student.get("daily_attendance") or "{}")
