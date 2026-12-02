"""Tests de non-régression de sécurité (TP 3C).

Chaque test reproduit une faille détectée par Bandit et Semgrep au TP 3B :
il échoue sur l'ancien code et passe sur le code corrigé.
"""

import ast
from pathlib import Path

WSGI = Path(__file__).resolve().parent.parent / "wsgi.py"


def _creer(client, titre):
    resp = client.post("/tasks", json={"title": titre})
    assert resp.status_code == 201


# --- Injection SQL dans la recherche (Bandit B608, Semgrep tainted-sql-string) ---


def test_recherche_injection_sql_ne_renvoie_aucune_tache(client):
    _creer(client, "Tâche confidentielle")
    resp = client.get("/tasks/search", query_string={"q": "' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_recherche_normale_fonctionne_toujours(client):
    _creer(client, "Écrire le pipeline")
    _creer(client, "Préparer la recette")
    resp = client.get("/tasks/search", query_string={"q": "pipeline"})
    assert [t["title"] for t in resp.get_json()] == ["Écrire le pipeline"]


# --- Désérialisation YAML dangereuse (Bandit B506, Semgrep avoid-pyyaml-load) ---


def test_import_yaml_objet_python_refuse(client):
    charge = '!!python/object/apply:os.system ["echo vincitasks"]'
    resp = client.post("/tasks/import", data=charge, content_type="application/x-yaml")
    assert resp.status_code == 400
    assert client.get("/tasks").get_json() == []


def test_import_yaml_liste_valide_fonctionne_toujours(client):
    resp = client.post(
        "/tasks/import",
        data="- Tâche A\n- Tâche B\n",
        content_type="application/x-yaml",
    )
    assert resp.status_code == 201
    assert resp.get_json() == {"imported": 2}


# --- Serveur de développement (Bandit B104, Semgrep avoid_app_run_with_bad_host) ---


def _appels_app_run():
    arbre = ast.parse(WSGI.read_text(encoding="utf-8"))
    return [
        noeud
        for noeud in ast.walk(arbre)
        if isinstance(noeud, ast.Call)
        and isinstance(noeud.func, ast.Attribute)
        and noeud.func.attr == "run"
    ]


def _parametre(appel, nom):
    for kw in appel.keywords:
        if kw.arg == nom and isinstance(kw.value, ast.Constant):
            return kw.value.value
    return None


def test_serveur_dev_sans_debug():
    for appel in _appels_app_run():
        assert _parametre(appel, "debug") is not True


def test_serveur_dev_pas_d_ecoute_sur_toutes_les_interfaces():
    for appel in _appels_app_run():
        assert _parametre(appel, "host") not in ("0.0.0.0", "::")
