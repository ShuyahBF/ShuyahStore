"""Partage de ShuyahStore par WhatsApp : points des développeurs, installations parrainées uniques, classement administrateur. Aucun accès réseau."""
import asyncio

import pytest

from db import db

PAQUET = "com.shuyah.store"


def lancer(coro):
    return asyncio.get_event_loop().run_until_complete(coro) if False else asyncio.run(coro)


def test_connexion_obligatoire(client):
    assert client.get("/api/dev/partage").status_code == 401
    assert client.post("/api/dev/partage").status_code == 401


def test_code_stable_et_lien_vers_la_boutique(client, compte):
    _, h = compte()
    a = client.get("/api/dev/partage", headers=h).json()
    b = client.get("/api/dev/partage", headers=h).json()
    assert a["code"] == b["code"] and len(a["code"]) == 8
    assert a["lien"].endswith(f"/app/{PAQUET}?p={a['code']}") and a["lien"] in a["texte"]
    assert a["points"] == 0 and a["installations"] == 0


def test_chaque_partage_ajoute_un_point(client, compte):
    _, h = compte()
    r1 = client.post("/api/dev/partage", headers=h).json()
    r2 = client.post("/api/dev/partage", headers=h).json()
    assert r1["compte"] and r2["points"] == 2
    assert client.get("/api/dev/partage", headers=h).json()["points"] == 2


def test_plafond_de_partages_comptes_par_jour(client, compte, monkeypatch):
    from config import get_settings
    monkeypatch.setattr(get_settings(), "partages_par_jour", 2)
    _, h = compte()
    suite = [client.post("/api/dev/partage", headers=h).json() for _ in range(4)]
    assert [x["compte"] for x in suite] == [True, True, False, False] and suite[-1]["points"] == 2


def test_points_separes_entre_comptes(client, compte):
    _, h1 = compte(); _, h2 = compte()
    client.post("/api/dev/partage", headers=h1)
    assert client.get("/api/dev/partage", headers=h2).json()["points"] == 0


def _boutique(dev_id):
    asyncio.run(db.applications.update_one({"paquet": PAQUET}, {"$setOnInsert": {"id": "app-boutique", "paquet": PAQUET, "nom": "ShuyahStore", "statut": "publiee", "developpeur_id": dev_id}}, upsert=True))
    return asyncio.run(db.applications.find_one({"paquet": PAQUET}, {"_id": 0}))


def test_installation_parrainee_unique_par_origine(client, compte):
    from routes.partage import attribuer_installation
    fiche, h = compte()
    code = client.get("/api/dev/partage", headers=h).json()["code"]
    appli = _boutique(fiche["id"])
    assert asyncio.run(attribuer_installation(code, appli, "origine-1", None)) is True
    assert asyncio.run(attribuer_installation(code, appli, "origine-1", None)) is False        # même origine : comptée une seule fois
    assert asyncio.run(attribuer_installation(code, appli, "origine-2", None)) is True
    assert asyncio.run(attribuer_installation(code, appli, "origine-3", fiche["id"])) is False  # le développeur ne se compte pas lui-même
    assert asyncio.run(attribuer_installation("zzzzzzzz", appli, "origine-9", None)) is False   # code inconnu
    assert client.get("/api/dev/partage", headers=h).json()["installations"] == 2


def test_seule_la_boutique_est_concernee(client, compte):
    from routes.partage import attribuer_installation
    fiche, h = compte()
    code = client.get("/api/dev/partage", headers=h).json()["code"]
    assert asyncio.run(attribuer_installation(code, {"id": "x", "paquet": "autre.application"}, "o-1", None)) is False


def test_la_premiere_personne_qui_a_partage_garde_l_installation(client, compte):
    from routes.partage import attribuer_installation
    f1, h1 = compte(); f2, h2 = compte()
    c1 = client.get("/api/dev/partage", headers=h1).json()["code"]
    c2 = client.get("/api/dev/partage", headers=h2).json()["code"]
    appli = _boutique(f1["id"])
    assert asyncio.run(attribuer_installation(c1, appli, "meme-origine", None)) is True
    assert asyncio.run(attribuer_installation(c2, appli, "meme-origine", None)) is False
    assert client.get("/api/dev/partage", headers=h2).json()["installations"] == 0


def test_telechargement_complet_avec_lien_attribue_l_installation(client, compte):
    """Le chemin complet : le code passe dans l'adresse du téléchargement, la ligne le garde, l'installation est attribuée à la fin."""
    from routes import catalogue
    fiche, h = compte()
    code = client.get("/api/dev/partage", headers=h).json()["code"]
    appli = _boutique(fiche["id"])
    asyncio.run(db.telechargements.insert_one({"id": "t1", "version_id": "v1", "app_id": appli["id"], "origine": "o-test", "adresse": "a1", "user_id": None, "ref": code,
                                               "octets": 0, "compte": False, "jour": "2026-12-09", "agent_robot": False}))
    asyncio.run(db.versions.insert_one({"id": "v1", "app_id": appli["id"], "version_code": 1}))
    asyncio.run(catalogue._clore_telechargement("v1", appli["id"], "o-test", "2026-12-09", 1000, 1000))
    assert client.get("/api/dev/partage", headers=h).json()["installations"] == 1


def test_classement_reserve_a_l_administrateur(client, compte):
    _, h = compte()
    assert client.get("/api/admin/developpeurs-actifs", headers=h).status_code == 403


def test_classement_des_developpeurs_actifs(client, compte):
    f1, h1 = compte(); f2, h2 = compte()
    asyncio.run(db.applications.insert_many([
        {"id": "ac-1", "paquet": "a.un", "nom": "Un", "statut": "publiee", "developpeur_id": f1["id"], "telechargements": 10, "installations": 8},
        {"id": "ac-2", "paquet": "a.deux", "nom": "Deux", "statut": "publiee", "developpeur_id": f2["id"], "telechargements": 3, "installations": 1}]))
    asyncio.run(db.versions.insert_many([{"id": "av-1", "app_id": "ac-1", "version_code": 1, "statut": "publiee"}, {"id": "av-2", "app_id": "ac-1", "version_code": 2, "statut": "archivee"},
                                         {"id": "av-3", "app_id": "ac-2", "version_code": 1, "statut": "publiee"}, {"id": "av-4", "app_id": "ac-2", "version_code": 2, "statut": "refusee"}]))
    client.post("/api/dev/partage", headers=h2); client.post("/api/dev/partage", headers=h2)
    r = client.post("/api/auth/connexion", json={"email": "admin@test.bf", "mot_de_passe": "admin-motdepasse"})
    client.cookies.clear()
    admin = {"Authorization": f"Bearer {r.json()['access_token']}"}
    d = client.get("/api/admin/developpeurs-actifs", headers=admin).json()["developpeurs"]
    un = next(x for x in d if x["id"] == f1["id"]); deux = next(x for x in d if x["id"] == f2["id"])
    assert (un["publications"], un["installations"], un["applications"]) == (2, 8, 1)
    assert (deux["publications"], deux["installations"], deux["partages"]) == (1, 1, 2)       # la version refusée n'est pas une publication
    assert d.index(un) < d.index(deux)                                                         # plus actif en premier
