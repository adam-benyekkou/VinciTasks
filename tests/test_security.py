"""Tests de non-régression des failles corrigées au TP 3C."""
import runpy
from datetime import date, timedelta
from pathlib import Path

import yaml
from flask import Flask

ROOT = Path(__file__).resolve().parent.parent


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


def test_dev_server_is_local_and_without_debug(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(Flask, "run", lambda self, *args, **kwargs: calls.append(kwargs))
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(ROOT / "wsgi.py"), run_name="__main__")
    assert len(calls) == 1
    assert not calls[0].get("debug", False)
    assert calls[0].get("host", "127.0.0.1") == "127.0.0.1"


def test_dependabot_waits_before_proposing_new_releases():
    config = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    for update in config["updates"]:
        assert update.get("cooldown", {}).get("default-days", 0) >= 7, update["package-ecosystem"]


def test_trivy_exceptions_expire_within_30_days():
    lines = (ROOT / ".trivyignore").read_text(encoding="utf-8").splitlines()
    entries = [line.split() for line in lines if line.strip() and not line.startswith("#")]
    for entry in entries:
        expiry = [part.removeprefix("exp:") for part in entry if part.startswith("exp:")]
        assert expiry, f"exception sans date d'expiration : {entry[0]}"
        assert date.fromisoformat(expiry[0]) <= date.today() + timedelta(days=30), entry[0]
