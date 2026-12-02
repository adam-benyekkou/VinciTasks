import yaml
from flask import Blueprint, current_app, jsonify, request

from app.db import get_db

bp = Blueprint("api", __name__)

PRIORITIES = ("basse", "normale", "haute")


def _parse_titles(document):
    """Retourne les titres d'une liste YAML, ou lève une exception si le document est refusé."""
    # Contrôle au fil de la lecture : les alias (croissance exponentielle) et l'imbrication
    # (temps de lecture quadratique) sont refusés avant de lire la suite du document.
    depth = 0
    for event in yaml.parse(document, Loader=yaml.SafeLoader):
        depth += isinstance(event, yaml.CollectionStartEvent)
        depth -= isinstance(event, yaml.CollectionEndEvent)
        if depth > 1 or isinstance(event, yaml.AliasEvent):
            raise ValueError("alias ou imbrication interdits")
    # safe_load : aucun objet Python ne peut être instancié depuis la requête.
    data = yaml.safe_load(document)
    if data is None:
        return []
    if not isinstance(data, list) or not all(isinstance(i, (str, int, float)) for i in data):
        raise ValueError("liste de titres attendue")
    titles = [str(i) for i in data]
    for title in titles:
        title.encode("utf-8")
    return titles


def _to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
        "priority": row["priority"],
    }


@bp.get("/health")
def health():
    return jsonify(status="ok", version=current_app.config["APP_VERSION"])


@bp.get("/tasks")
def list_tasks():
    rows = get_db().execute("SELECT * FROM tasks ORDER BY id").fetchall()
    return jsonify([_to_dict(r) for r in rows])


@bp.post("/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title:
        return jsonify(error="Le champ 'title' est obligatoire"), 400
    priority = str(data.get("priority", "normale")).strip().lower() or "normale"
    if priority not in PRIORITIES:
        return (
            jsonify(
                error="Le champ 'priority' doit valoir : " + ", ".join(PRIORITIES)
            ),
            400,
        )
    db = get_db()
    cur = db.execute(
        "INSERT INTO tasks (title, priority) VALUES (?, ?)", (title, priority)
    )
    db.commit()
    row = db.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(_to_dict(row)), 201


@bp.get("/tasks/<int:task_id>")
def get_task(task_id):
    row = get_db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        return jsonify(error="Tâche introuvable"), 404
    return jsonify(_to_dict(row))


@bp.post("/tasks/<int:task_id>/done")
def complete_task(task_id):
    db = get_db()
    cur = db.execute("UPDATE tasks SET done = 1 WHERE id = ?", (task_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify(error="Tâche introuvable"), 404
    return get_task(task_id)


@bp.get("/tasks/search")
def search_tasks():
    q = request.args.get("q", "")
    # Requête paramétrée : la saisie reste une donnée, jamais du SQL.
    rows = get_db().execute("SELECT * FROM tasks WHERE title LIKE ?", (f"%{q}%",)).fetchall()
    return jsonify([_to_dict(r) for r in rows])


@bp.post("/tasks/import")
def import_tasks():
    """Importe une liste de tâches au format YAML."""
    document = request.get_data(as_text=True)
    try:
        titles = _parse_titles(document)
    except Exception:
        # PyYAML lève aussi KeyError, AttributeError ou RecursionError sur une entrée malformée.
        return jsonify(error="Le document doit être une liste YAML de titres"), 400
    db = get_db()
    for title in titles:
        db.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
    db.commit()
    return jsonify(imported=len(titles)), 201
