"""Non-régression du DAST : en-têtes de sécurité exigés par zap-rules.tsv (règles 10021, 10038)."""

import pytest

EN_TETES_ATTENDUS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'",
    "Cache-Control": "no-store",
}


@pytest.fixture
def tache(client):
    return client.post("/tasks", json={"title": "Tâche pour les en-têtes"}).get_json()


@pytest.mark.parametrize(
    "methode, url, attendu",
    [
        ("get", "/health", 200),
        ("get", "/tasks", 200),
        ("get", "/tasks/{id}", 200),
        ("get", "/tasks/search?q=x", 200),
        ("post", "/tasks/{id}/done", 200),
        ("get", "/tasks/999999", 404),
        ("get", "/route-inconnue", 404),
    ],
)
def test_en_tetes_de_securite(client, tache, methode, url, attendu):
    reponse = getattr(client, methode)(url.format(id=tache["id"]))
    assert reponse.status_code == attendu
    for nom, valeur in EN_TETES_ATTENDUS.items():
        assert reponse.headers.get(nom) == valeur, f"{nom} absent ou incorrect sur {url}"


def test_en_tetes_sur_une_erreur_de_validation(client):
    reponse = client.post("/tasks", json={})
    assert reponse.status_code == 400
    for nom, valeur in EN_TETES_ATTENDUS.items():
        assert reponse.headers.get(nom) == valeur
