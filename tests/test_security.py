"""Tests de non-régression des failles corrigées au TP 3C."""


def test_search_rejects_sql_injection(client):
    client.post("/tasks", json={"title": "Configurer la CI"})
    resp = client.get("/tasks/search", query_string={"q": "' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_search_accepts_a_quote(client):
    client.post("/tasks", json={"title": "Relire l'audit"})
    resp = client.get("/tasks/search", query_string={"q": "l'audit"})
    assert resp.status_code == 200
    assert [t["title"] for t in resp.get_json()] == ["Relire l'audit"]


def test_yaml_import_refuses_python_objects(client, tmp_path):
    marker = tmp_path / "execute"
    payload = f'!!python/object/apply:os.system ["touch {marker.as_posix()}"]'
    resp = client.post("/tasks/import", data=payload)
    assert not marker.exists()
    assert resp.status_code == 400
    assert client.get("/tasks").get_json() == []


def test_yaml_import_refuses_non_list(client):
    assert client.post("/tasks/import", data="42").status_code == 400
    assert client.post("/tasks/import", data="[").status_code == 400


def test_yaml_import_still_accepts_a_list(client):
    resp = client.post("/tasks/import", data="- un\n- deux\n")
    assert resp.status_code == 201
    assert resp.get_json() == {"imported": 2}
