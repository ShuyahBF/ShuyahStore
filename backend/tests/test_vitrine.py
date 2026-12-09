"""Vitrine de l'accueil : nouveautés, populaires, recommandées (développeurs à nombreux points). Aucun accès réseau."""
import asyncio

import pytest

from db import db
from routes import catalogue


@pytest.fixture(autouse=True)
def vider_cache():
    """Cache de la vitrine vidé, et applications / partages de test effacés avant ET après chaque test."""
    def nettoyer():
        catalogue._VITRINE.update(t=0.0, d=None)
        asyncio.run(db.applications.delete_many({"id": {"$regex": "^v-"}}))
        asyncio.run(db.partages.delete_many({"user_id": {"$in": ["d1", "d2", "d3"]}}))
        asyncio.run(db.parrainages.delete_many({"dev_id": {"$in": ["d1", "d2", "d3"]}}))
    nettoyer(); yield; nettoyer()


def _app(i, dev, **plus):
    return {"id": f"v-{i}", "paquet": f"v.app{i}", "nom": f"App{i}", "statut": "publiee", "developpeur_id": dev, "telechargements": 0, "maj_le": f"2026-12-0{i}T00:00:00", "recherche": f"app{i}", **plus}


def test_nouveautes_et_populaires(client):
    asyncio.run(db.applications.insert_many([_app(1, "d1", telechargements=50), _app(2, "d1", telechargements=5), _app(3, "d2", telechargements=500)]))
    d = client.get("/api/apps/vitrine").json()
    assert [a["id"] for a in d["nouveautes"]][:3] == ["v-3", "v-2", "v-1"]          # la plus récente d'abord
    assert [a["id"] for a in d["populaires"]][:3] == ["v-3", "v-1", "v-2"]          # la plus téléchargée d'abord


def test_recommandees_selon_les_points_du_developpeur(client, monkeypatch):
    from config import get_settings
    monkeypatch.setattr(get_settings(), "points_recommandation", 3)
    asyncio.run(db.applications.insert_many([_app(1, "d1"), _app(2, "d2"), _app(3, "d3", recommandee=True)]))
    asyncio.run(db.partages.insert_many([{"user_id": "d1", "compte": True} for _ in range(2)] + [{"user_id": "d1", "compte": False}]))
    asyncio.run(db.parrainages.insert_many([{"dev_id": "d1", "app_id": "a", "origine": "o1"}, {"dev_id": "d2", "app_id": "a", "origine": "o2"}]))
    d = client.get("/api/apps/vitrine").json()
    ids = [a["id"] for a in d["recommandees"]]
    assert ids == ["v-1", "v-3"]                       # d1 = 3 points (2 partages comptés + 1 installation) ; d2 = 1 point : écarté ; v-3 recommandée à la main
    assert d["recommandees"][0]["points_developpeur"] == 3


def test_vitrine_vide_et_non_publiees_exclues(client):
    asyncio.run(db.applications.insert_one(_app(1, "d1", statut="en_attente")))
    d = client.get("/api/apps/vitrine").json()
    assert d["nouveautes"] == [] and d["populaires"] == [] and d["recommandees"] == []
