def test_visitors_counted_once_per_browser(client, sign_token):
    for vid in ("visitor0001", "visitor0001", "visitor0002"):
        assert client.post("/api/public/visit", json={"id": vid}).status_code == 200
    assert client.post("/api/public/visit", json={"id": "<x>"}).status_code == 400
    assert client.get("/api/admin/visitors").status_code == 401
    admin = {"Authorization": "Bearer " + sign_token({"id": 1, "role": "admin"})}
    body = client.get("/api/admin/visitors", headers=admin).get_json()
    assert (body["total"], body["online"]) == (2, 2)
