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
