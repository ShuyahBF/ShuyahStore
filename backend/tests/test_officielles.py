"""Lot 84 — applications officielles et verdict : logique pure + route publique (téléchargement simulé) + gestion par l'administrateur."""
import pytest

import analyse_externe as ae
import officielles as of
from tests.fabrique_apk import fabriquer

P = "android.permission."
EMP_A, EMP_B = "a" * 64, "b" * 64
REF = {"nom": "Orange Max it", "editeur": "Orange", "certificats_sha256": [EMP_A]}


def test_paquet_du_play_store():
    assert of.paquet_play_store("https://play.google.com/store/apps/details?id=com.orange.myorange.ocm&pcampaignid=web_share") == "com.orange.myorange.ocm"
    assert of.paquet_play_store("https://exemple.org/a.apk") is None
    assert of.paquet_play_store("https://play.google.com/store/apps/details?id=pas un paquet") is None


def test_empreintes_normalisees_et_refusees():
    assert of.empreintes_valides(["AA:" * 31 + "AA", "a" * 64]) == ["a" * 64]
    for faux in ([], ["xyz"], ["a" * 63]):
        with pytest.raises(ValueError):
            of.empreintes_valides(faux)


def test_verdicts():
    vol = [P + "READ_SMS", P + "BIND_ACCESSIBILITY_SERVICE", P + "INTERNET"]
    assert of.verdict("com.x", [EMP_A], vol, REF)["verdict"] == "authentique"                  # signée par l'éditeur : authentique même avec ses droits
    f = of.verdict("com.x", [EMP_B], vol, REF)
    assert f["verdict"] == "fausse_copie" and "NE L'INSTALLEZ PAS" in f["conseil"]
    assert of.verdict("com.x", [EMP_B], vol, None)["verdict"] == "dangereuse"                  # inconnue + 2 droits de vol
    assert of.verdict("com.x", [EMP_B], [P + "READ_SMS"], None)["verdict"] == "inconnue"       # un seul droit : seulement inconnue
    assert of.verdict("com.x", [EMP_B], [P + "INTERNET"], None)["verdict"] == "inconnue"


def _simuler(monkeypatch, octets):
    monkeypatch.setattr(ae, "telecharger", lambda url, dest, taille_max, *a, **k: dest.write(octets) or len(octets))


def test_route_publique_et_liste_officielle(client, compte, admin, monkeypatch):
    octets = fabriquer("bf.officiel.test", 3, "3.0", autorisations=(P + "INTERNET", P + "READ_SMS"))
    _simuler(monkeypatch, octets)
    # aucun compte requis ; application inconnue
    r = client.post("/api/controler-lien", json={"url": "https://exemple.org/a.apk"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["verdict"] == "inconnue" and d["paquet"] == "bf.officiel.test" and d["certificats_sha256"]
    empreinte = d["certificats_sha256"][0]
    # un simple compte ne peut pas gérer la liste officielle ; l'administrateur oui
    _, entetes = compte()
    fiche = {"paquet": "bf.officiel.test", "nom": "Appli Test", "editeur": "Éditeur", "certificats_sha256": [empreinte]}
    assert client.post("/api/admin/officielles", headers=entetes, json=fiche).status_code == 403
    assert client.post("/api/admin/officielles", headers=admin, json=fiche).status_code == 201
    assert client.post("/api/controler-lien", json={"url": "https://exemple.org/a.apk"}).json()["verdict"] == "authentique"
    # même paquet, autre signature = FAUSSE COPIE
    fausse = fabriquer("bf.officiel.test", 4, "4.0", signataire="pirate", autorisations=(P + "INTERNET",))
    _simuler(monkeypatch, fausse)
    assert client.post("/api/controler-lien", json={"url": "https://exemple.org/b.apk"}).json()["verdict"] == "fausse_copie"
    assert client.post("/api/admin/officielles", headers=admin, json={**fiche, "certificats_sha256": ["zz"]}).status_code == 422
    assert client.delete("/api/admin/officielles/bf.officiel.test", headers=admin).status_code == 200


def test_play_store_et_erreurs(client, monkeypatch):
    r = client.post("/api/controler-lien", json={"url": "https://play.google.com/store/apps/details?id=com.orange.myorange.ocm"})
    assert r.status_code == 200 and r.json()["verdict"] == "play_store"
    monkeypatch.setattr(ae, "telecharger", lambda *a, **k: (_ for _ in ()).throw(ae.AdresseRefusee("Adresse refusée")))
    assert client.post("/api/controler-lien", json={"url": "https://exemple.org/c.apk"}).status_code == 422


def test_limite_par_adresse(client, monkeypatch):
    from routes import verification
    verification.limiteur_controle.vider()
    _simuler(monkeypatch, fabriquer("bf.limite.test", 1, "1.0"))
    codes = [client.post("/api/controler-lien", json={"url": "https://exemple.org/l.apk"}).status_code for _ in range(verification.CONTROLES_PAR_HEURE + 1)]
    assert codes[:-1] == [200] * verification.CONTROLES_PAR_HEURE and codes[-1] == 429
    verification.limiteur_controle.vider()



# ---- lot 85 : contrôle sans fichier (empreintes lues par le téléphone) + liste publique
def test_controle_par_empreintes_et_liste_publique(client, admin):
    r = client.post("/api/admin/officielles", json={"paquet": "com.orange.myorange.ocm", "nom": "Orange Max it", "editeur": "Orange", "certificats_sha256": [EMP_A]}, headers=admin)
    assert r.status_code == 201
    # liste publique : sans compte, paquet + nom + signatures (jamais d'autre champ interne)
    pub = client.get("/api/officielles").json()["officielles"]
    assert pub and set(pub[0]) == {"paquet", "nom", "editeur", "certificats_sha256"}
    corps = {"paquet": "com.orange.myorange.ocm", "certificats_sha256": [EMP_A], "autorisations": [P + "INTERNET"]}
    assert client.post("/api/controler-empreintes", json=corps).json()["verdict"] == "authentique"
    faux = client.post("/api/controler-empreintes", json={**corps, "certificats_sha256": [EMP_B]}).json()
    assert faux["verdict"] == "fausse_copie"
    # entrées refusées
    assert client.post("/api/controler-empreintes", json={**corps, "certificats_sha256": ["zz"]}).status_code == 422
    assert client.post("/api/controler-empreintes", json={**corps, "paquet": "pas un paquet"}).status_code == 422


# ---- lot 86 : import depuis le site de l'éditeur (assetlinks.json)
def test_domaine_et_lecture_assetlinks():
    assert of.domaine_valide("https://Orange.BF/chemin") == "orange.bf"
    for faux in ("", "localhost", "192.168.1.1", "pas un domaine", "a.b"):
        with pytest.raises(ValueError):
            of.domaine_valide(faux)
    contenu = [
        {"relation": ["delegate_permission/common.handle_all_urls"], "target": {"namespace": "android_app", "package_name": "com.orange.myorange.ocm",
         "sha256_cert_fingerprints": [":".join(["AA"] * 32), "zz", ":".join(["AA"] * 32)]}},
        {"target": {"namespace": "web", "site": "https://x.bf"}},                       # pas une application Android : ignorée
        {"target": {"namespace": "android_app", "package_name": "pas un paquet", "sha256_cert_fingerprints": [EMP_A]}},  # paquet invalide : ignoré
        {"target": {"namespace": "android_app", "package_name": "com.vide", "sha256_cert_fingerprints": []}},            # aucune empreinte : ignoré
    ]
    assert of.lire_assetlinks(contenu) == [{"paquet": "com.orange.myorange.ocm", "certificats_sha256": ["aa" * 32]}]
    assert of.lire_assetlinks({"pas": "une liste"}) == [] and of.lire_assetlinks(None) == []


def test_route_chercher_assetlinks(client, admin, monkeypatch):
    import json as _json
    corps = _json.dumps([{"target": {"namespace": "android_app", "package_name": "com.exemple.app", "sha256_cert_fingerprints": [EMP_A]}}]).encode()
    vu = {}
    def faux(url, dest, taille_max, *a, **k):
        vu["url"], vu["zip"] = url, k.get("attendu_zip", True)
        dest.write(corps); return len(corps)
    monkeypatch.setattr(ae, "telecharger", faux)
    r = client.post("/api/admin/officielles/chercher-assetlinks", json={"site": "https://editeur.bf/x"}, headers=admin)
    assert r.status_code == 200 and r.json()["applications"][0]["paquet"] == "com.exemple.app" and r.json()["applications"][0]["deja_enregistree"] is False
    assert vu["url"] == "https://editeur.bf/.well-known/assetlinks.json" and vu["zip"] is False   # le fichier n'est pas un ZIP
    assert client.post("/api/admin/officielles/chercher-assetlinks", json={"site": "localhost"}, headers=admin).status_code == 422
    assert client.post("/api/admin/officielles/chercher-assetlinks", json={"site": "editeur.bf"}).status_code in (401, 403)
