"""Assistant de la Page Facebook : signature du webhook, lecture des événements, modes arrêt / brouillon / auto, spam, besoin d'un humain,
administration. Meta et l'IA sont SIMULÉS (httpx.MockTransport) : aucun appel réseau réel."""
import hashlib
import hmac
import itertools
import json

import httpx
import pytest

import messenger
from config import get_settings

SECRET = "secret-application-de-test"
PAGE = "1583559888164092"
_n = itertools.count(1)


@pytest.fixture
def meta(monkeypatch, client, admin):
    """Meta + IA simulés. `reponses_ia` : file de réponses JSON que « l'IA » rendra ; `appels` : requêtes envoyées à Meta."""
    etat = {"appels": [], "reponses_ia": [], "statut_meta": 200}

    def repondre(req: httpx.Request) -> httpx.Response:
        if req.url.host == "api.anthropic.com":
            texte = etat["reponses_ia"].pop(0) if etat["reponses_ia"] else '{"langue":"fr","categorie":"question","besoin_humain":false,"reponse":"Bonjour !"}'
            return httpx.Response(200, json={"content": [{"type": "text", "text": texte}]})
        etat["appels"].append({"url": str(req.url), "corps": req.content.decode()})
        if req.method == "GET":                                           # jeton de la Page déduit du jeton système
            return httpx.Response(200, json={"access_token": "jeton-page-test", "id": PAGE})
        if etat["statut_meta"] != 200:
            return httpx.Response(etat["statut_meta"], json={"error": {"message": "(#10) Hors de la fenêtre de 24 h", "code": 10}})
        return httpx.Response(200, json={"message_id": "m_ok", "id": "c_ok", "success": True})
    s = get_settings()
    for cle, valeur in {"meta_app_secret": SECRET, "meta_verify_token": "verif-test", "meta_system_token": "jeton-systeme-test",
                        "meta_page_id": PAGE, "anthropic_api_key": "cle-ia-test"}.items():
        monkeypatch.setattr(s, cle, valeur)
    monkeypatch.setattr(messenger, "_transport", httpx.MockTransport(repondre))
    messenger._cache_jeton_page.clear()
    yield etat
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "brouillon"})   # mode remis par défaut pour les autres tests


def signer(corps: bytes, secret: str = SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()


def envoyer_webhook(client, charge: dict, secret: str = SECRET):
    corps = json.dumps(charge).encode()
    return client.post("/api/meta/webhook", content=corps, headers={"Content-Type": "application/json", "X-Hub-Signature-256": signer(corps, secret)})


def message(texte="Bonjour, comment installer ShuyahStore ?", auteur=None, mid=None):
    return {"object": "page", "entry": [{"id": PAGE, "messaging": [
        {"sender": {"id": auteur or f"psid{next(_n)}"}, "recipient": {"id": PAGE}, "timestamp": 1, "message": {"mid": mid or f"mid.{next(_n)}", "text": texte}}]}]}


def commentaire(texte="C'est gratuit ?", cid=None):
    return {"object": "page", "entry": [{"id": PAGE, "changes": [{"field": "feed", "value": {
        "item": "comment", "verb": "add", "comment_id": cid or f"post_{next(_n)}", "post_id": "post_1", "message": texte,
        "from": {"id": f"u{next(_n)}", "name": "Awa BADINI"}, "created_time": 1}}]}]}


def echanges(client, admin):
    r = client.get("/api/admin/messenger", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def le(client, admin, id_):
    return next(e for e in echanges(client, admin)["echanges"] if e["id"] == id_)


# ------------------------------------------------------------------ logique pure

def test_extraction_ignore_echo_page_et_suppressions():
    charge = {"object": "page", "entry": [{"messaging": [
        {"sender": {"id": "p1"}, "message": {"mid": "m1", "text": "Salut"}},
        {"sender": {"id": PAGE}, "message": {"mid": "m2", "text": "écho", "is_echo": True}},
        {"sender": {"id": "p1"}, "read": {"watermark": 1}}],
        "changes": [{"field": "feed", "value": {"item": "comment", "verb": "add", "comment_id": "c1", "message": "Top", "from": {"id": "u1"}}},
                    {"field": "feed", "value": {"item": "comment", "verb": "remove", "comment_id": "c2", "from": {"id": "u1"}}},
                    {"field": "feed", "value": {"item": "comment", "verb": "add", "comment_id": "c3", "message": "Merci", "from": {"id": PAGE}}}]}]}
    ev = messenger.extraire_evenements(charge, PAGE)
    assert [(e["type"], e["id"]) for e in ev] == [("message", "m1"), ("commentaire", "c1")]
    assert messenger.extraire_evenements({"object": "instagram"}, PAGE) == []


def test_evenements_d_une_autre_page_ignores():
    """Lot 74 : l'application Meta peut servir plusieurs Pages (SAWALI, clients) ; seule la Page ShuyahStore est traitée."""
    message = lambda mid: {"sender": {"id": "p9"}, "message": {"mid": mid, "text": "Bonjour"}}
    charge = {"object": "page", "entry": [
        {"id": "AUTRE_PAGE_SAWALI", "messaging": [message("m_autre")],
         "changes": [{"field": "feed", "value": {"item": "comment", "verb": "add", "comment_id": "c_autre", "message": "Prix ?", "from": {"id": "u9"}}}]},
        {"id": PAGE, "messaging": [message("m_nous")]}]}
    ev = messenger.extraire_evenements(charge, PAGE)
    assert [e["id"] for e in ev] == ["m_nous"]


def test_lecture_de_l_ia_controlee():
    assert messenger.lire_json_ia('Voici : {"langue":"en","categorie":"prospect","besoin_humain":false,"reponse":"Hi"} fin')["categorie"] == "prospect"
    spam = messenger.lire_json_ia('{"categorie":"spam","reponse":"clique ici"}')
    assert spam["reponse"] == "" and spam["langue"] == "fr"
    assert messenger.lire_json_ia('{"categorie":"inventée","reponse":"x"}')["categorie"] == "autre"
    assert messenger.lire_json_ia('{"categorie":"humain","reponse":"x"}')["besoin_humain"] is True
    assert messenger.lire_json_ia("pas de JSON") is None
    assert len(messenger.lire_json_ia('{"reponse":"' + "a" * 5000 + '"}')["reponse"]) == messenger.LONGUEUR_REPONSE_MAX


def test_repli_sans_ia_oriente_vers_liluvine():
    r = messenger.reponse_de_repli("Hello, how can I download the app please", "message")
    assert r["langue"] == "en" and "wa.me/22625658165" in r["reponse"] and r["besoin_humain"] is True
    c = messenger.reponse_de_repli("C'est gratuit ?", "commentaire")
    assert c["langue"] == "fr" and "interesse" in c["reponse"]


# ------------------------------------------------------------------ webhook

def test_verification_de_l_abonnement(client, meta):
    ok = client.get("/api/meta/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "verif-test", "hub.challenge": "12345"})
    assert ok.status_code == 200 and ok.text == "12345"
    assert client.get("/api/meta/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "faux", "hub.challenge": "1"}).status_code == 403


def test_signature_obligatoire(client, meta):
    assert envoyer_webhook(client, message(), secret="mauvais-secret").status_code == 401
    corps = json.dumps(message()).encode()
    assert client.post("/api/meta/webhook", content=corps, headers={"Content-Type": "application/json"}).status_code == 401


def test_sans_secret_le_webhook_est_ferme(client):
    assert client.post("/api/meta/webhook", json=message()).status_code == 503


def test_mode_brouillon_attend_la_validation(client, admin, meta):
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "brouillon"})
    meta["reponses_ia"].append('{"langue":"fr","categorie":"prospect","besoin_humain":false,"reponse":"Téléchargez ShuyahStore ici : https://shuyahstore.store/app/com.shuyah.store"}')
    charge = message()
    mid = charge["entry"][0]["messaging"][0]["message"]["mid"]
    assert envoyer_webhook(client, charge).json()["recus"] == 1
    e = le(client, admin, mid)
    assert e["etat"] == "a_traiter" and e["categorie"] == "prospect" and "shuyahstore.store/app" in e["reponse"]
    assert not [a for a in meta["appels"] if "me/messages" in a["url"]]          # rien n'est parti
    # L'administrateur corrige et envoie
    r = client.post(f"/api/admin/messenger/{mid}/envoyer", headers=admin, json={"texte": "Bonjour ! Voici le lien : https://shuyahstore.store/app/com.shuyah.store"})
    assert r.status_code == 200, r.text
    envoi = next(a for a in meta["appels"] if "me/messages" in a["url"])
    assert "access_token=jeton-page-test" in envoi["url"] and json.loads(envoi["corps"])["messaging_type"] == "RESPONSE"
    assert le(client, admin, mid)["etat"] == "envoye"


def test_mode_auto_repond_tout_de_suite_et_une_seule_fois(client, admin, meta):
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "auto"})
    charge = message("Est-ce que ça marche sur iPhone ?")
    mid = charge["entry"][0]["messaging"][0]["message"]["mid"]
    meta["reponses_ia"].append('{"langue":"fr","categorie":"question","besoin_humain":false,"reponse":"ShuyahStore fonctionne seulement sur Android."}')
    envoyer_webhook(client, charge)
    envoyer_webhook(client, charge)                                              # Meta renvoie le même événement
    envois = [a for a in meta["appels"] if "me/messages" in a["url"]]
    assert len(envois) == 1 and "Android" in json.loads(envois[0]["corps"])["message"]["text"]
    assert le(client, admin, mid)["etat"] == "envoye"


def test_auto_commentaire_reponse_publique_et_spam_masque(client, admin, meta):
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "auto"})
    meta["reponses_ia"].append('{"langue":"fr","categorie":"question","besoin_humain":false,"reponse":"Oui, c\'est gratuit et sans compte !"}')
    c1 = commentaire("C'est gratuit ?")
    envoyer_webhook(client, c1)
    cid = c1["entry"][0]["changes"][0]["value"]["comment_id"]
    assert any(a["url"].split("?")[0].endswith(f"/{cid}/comments") for a in meta["appels"])
    meta["reponses_ia"].append('{"langue":"fr","categorie":"spam","besoin_humain":false,"reponse":"x"}')
    c2 = commentaire("Gagnez 1 000 000 F ici http://arnaque.example")
    envoyer_webhook(client, c2)
    sid = c2["entry"][0]["changes"][0]["value"]["comment_id"]
    masquage = [a for a in meta["appels"] if a["url"].split("?")[0].endswith(f"/{sid}")]
    assert masquage and "is_hidden=true" in masquage[0]["corps"]
    assert le(client, admin, sid)["etat"] == "masque"


def test_besoin_humain_reste_a_traiter(client, admin, meta):
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "auto"})
    meta["reponses_ia"].append('{"langue":"fr","categorie":"humain","besoin_humain":true,"reponse":"Un membre de l\'équipe va vous répondre. Liluvine : https://wa.me/22625658165"}')
    charge = message("J'ai payé et je n'ai rien reçu, c'est une arnaque ?")
    mid = charge["entry"][0]["messaging"][0]["message"]["mid"]
    envoyer_webhook(client, charge)
    e = le(client, admin, mid)
    assert e["etat"] == "a_traiter" and e["besoin_humain"] is True                 # réponse d'attente envoyée, mais l'humain doit suivre
    assert client.get("/api/admin/messenger/compteur", headers=admin).json()["a_traiter"] >= 1


def test_mode_arret_ne_repond_pas(client, admin, meta):
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "arret"})
    charge = message()
    mid = charge["entry"][0]["messaging"][0]["message"]["mid"]
    envoyer_webhook(client, charge)
    assert le(client, admin, mid)["etat"] == "ignore" and not meta["appels"]


def test_echec_meta_signale(client, admin, meta):
    charge = message()
    mid = charge["entry"][0]["messaging"][0]["message"]["mid"]
    envoyer_webhook(client, charge)
    meta["statut_meta"] = 400
    r = client.post(f"/api/admin/messenger/{mid}/envoyer", headers=admin, json={"texte": "Bonjour"})
    assert r.status_code == 502 and "24 h" in r.json()["detail"]
    assert le(client, admin, mid)["etat"] == "echec"


def test_administration_reservee_et_configuration_sans_secret(client, admin, meta, compte):
    d = echanges(client, admin)
    assert d["configuration"]["secret_application"] is True and d["configuration"]["page_id"] == PAGE
    assert SECRET not in json.dumps(d) and "jeton-systeme-test" not in json.dumps(d)
    assert d["adresse_webhook"].endswith("/api/meta/webhook")
    _, entetes = compte()
    assert client.get("/api/admin/messenger", headers=entetes).status_code == 403
    assert client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "n_importe"}).status_code == 422


# ------------------------------------------------------------------ diagnostic et abonnement (lot 66)

@pytest.fixture
def meta_diag(monkeypatch):
    """Meta simulé pour le diagnostic : `abonne` dit si la Page est déjà abonnée aux deux champs."""
    etat = {"abonne": False, "valide": True, "expire": 0, "appels": []}

    def repondre(req: httpx.Request) -> httpx.Response:
        etat["appels"].append(str(req.url))
        chemin = req.url.path
        if chemin.endswith("/debug_token"):
            return httpx.Response(200, json={"data": {"is_valid": etat["valide"], "expires_at": etat["expire"],
                                                       "scopes": list(messenger.PERMISSIONS_UTILES)}})
        if chemin.endswith("/subscribed_apps") and req.method == "GET":
            champs = ["messages", "feed"] if etat["abonne"] else []
            return httpx.Response(200, json={"data": [{"id": "app", "subscribed_fields": champs}] if champs else []})
        if chemin.endswith("/subscribed_apps") and req.method == "POST":
            etat["abonne"] = True
            return httpx.Response(200, json={"success": True})
        return httpx.Response(200, json={"id": PAGE, "name": "ShuyahStore", "access_token": "jeton-page-test"})
    s = get_settings()
    monkeypatch.setattr(s, "meta_system_token", "jeton-systeme-test")
    monkeypatch.setattr(s, "meta_page_id", PAGE)
    monkeypatch.setattr(s, "meta_page_token", "")
    monkeypatch.setattr(messenger, "_transport", httpx.MockTransport(repondre))
    messenger._cache_jeton_page.clear()
    return etat


def test_diagnostic_puis_abonnement_sans_jamais_rendre_de_jeton(client, admin, meta_diag):
    d = client.get("/api/admin/messenger/diagnostic", headers=admin).json()
    noms = {e["nom"]: e for e in d["etapes"]}
    assert noms["Jeton système"]["ok"] and "sans expiration" in noms["Jeton système"]["detail"]
    assert noms["Page"]["ok"] and "ShuyahStore" in noms["Page"]["detail"]
    assert not noms["Abonnement de la Page"]["ok"] and d["ok"] is False
    assert "jeton-page-test" not in json.dumps(d) and "jeton-systeme-test" not in json.dumps(d)
    assert client.post("/api/admin/messenger/abonner", headers=admin).status_code == 200
    assert client.get("/api/admin/messenger/diagnostic", headers=admin).json()["ok"] is True


def test_diagnostic_jeton_invalide(client, admin, meta_diag):
    meta_diag["valide"] = False
    d = client.get("/api/admin/messenger/diagnostic", headers=admin).json()
    assert d["ok"] is False and d["etapes"][0]["detail"] == "Jeton invalide ou expiré"


def test_effacer_les_donnees_d_une_personne(client, admin, meta):
    """Demande de suppression des données (lot 69) : tous les échanges de la personne disparaissent ; réservé à l'administrateur."""
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "brouillon"})
    charge = message()
    mid = charge["entry"][0]["messaging"][0]["message"]["mid"]
    auteur = charge["entry"][0]["messaging"][0]["sender"]["id"]
    assert envoyer_webhook(client, charge).json()["recus"] == 1
    assert client.delete(f"/api/admin/messenger/auteur/{auteur}").status_code == 401        # sans session : refusé
    r = client.delete(f"/api/admin/messenger/auteur/{auteur}", headers=admin)
    assert r.status_code == 200 and r.json()["effaces"] >= 1
    assert not [e for e in client.get("/api/admin/messenger", headers=admin).json()["echanges"] if e["id"] == mid]
    assert client.delete(f"/api/admin/messenger/auteur/{auteur}", headers=admin).status_code == 404   # plus rien à effacer


# ------------------------------------------------------------------ lot 81 : réponse de secours expliquée, proposition refaite

def test_lot81_json_avec_retour_a_la_ligne_accepte():
    """Avant le lot 81, un retour à la ligne écrit tel quel dans la réponse de l'IA rendait le JSON illisible : réponse de secours."""
    d = messenger.lire_json_ia('{"langue":"fr","categorie":"question","besoin_humain":false,"reponse":"Bonjour !\nAucun compte n\'est nécessaire."}')
    assert d and d["source"] == "ia" and "Aucun compte" in d["reponse"]


def test_lot81_raison_du_secours():
    assert messenger.reponse_de_repli("Bonjour", "message", "clé d'IA absente")["raison"] == "clé d'IA absente"
    assert messenger.reponse_de_repli("Bonjour", "message")["raison"] == ""


def test_lot81_secours_explique_puis_proposition_refaite(client, admin, meta):
    client.put("/api/admin/messenger/mode", headers=admin, json={"mode": "brouillon"})
    meta["reponses_ia"].append("Désolé, je ne sais pas répondre en JSON.")            # 1re réponse de l'IA : illisible
    charge = message("Peux t'on savoir comment s'inscrire sur ShuyahStore?")
    mid = charge["entry"][0]["messaging"][0]["message"]["mid"]
    envoyer_webhook(client, charge)
    e = le(client, admin, mid)
    assert e["source"] == "repli" and "illisible" in e["raison_repli"]
    # « Refaire la proposition » : la 2e réponse de l'IA est lisible et remplace la réponse de secours (rien n'est envoyé)
    meta["reponses_ia"].append('{"langue":"fr","categorie":"question","besoin_humain":false,"reponse":"Pas besoin de compte pour télécharger !"}')
    r = client.post(f"/api/admin/messenger/{mid}/rediger", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["source"] == "ia"
    e = le(client, admin, mid)
    assert e["source"] == "ia" and e["raison_repli"] is None and "Pas besoin de compte" in e["reponse"]
    assert not [a for a in meta["appels"] if "me/messages" in a["url"]]
