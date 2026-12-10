"""Personnes intéressées (formulaire du site) : enregistrement, protections, messages WhatsApp (Liluvine SIMULÉ), administration et export CSV."""
import csv
import io
import itertools
import json

import httpx
import pytest

import liluvine_wa
from config import get_settings
from routes import interesses

_n = itertools.count(1)


@pytest.fixture(autouse=True)
def limite_vide(client):
    """La limite par heure du formulaire est partagée par toute la série de tests : on la vide avant chaque test."""
    interesses.limiteur_formulaire.vider()
    yield
    client.cookies.clear()


@pytest.fixture
def liluvine(monkeypatch):
    """Liluvine simulé : garde les messages « envoyés » (numéro + texte), aucun appel réseau."""
    envoyes = []

    def repondre(requete: httpx.Request) -> httpx.Response:
        envoyes.append(json.loads(requete.content.decode()))
        return httpx.Response(200, json={"ok": True, "message_id": "wamid.test"})
    s = get_settings()
    monkeypatch.setattr(s, "liluvine_wa_url", "https://sawali.exemple/api/webhook/liluvine-send")
    monkeypatch.setattr(s, "liluvine_wa_hmac", "cle-de-test")
    monkeypatch.setattr(s, "interesses_alerte_whatsapp", "+22625658165")
    monkeypatch.setattr(liluvine_wa, "_transport", httpx.MockTransport(repondre))
    return envoyes


def fiche(**plus):
    """Formulaire valide, avec un numéro neuf à chaque appel (exemple : BADINI Awa)."""
    base = {"prenom": "Awa", "whatsapp": f"+226 70 {next(_n):02d} 34 56", "pays": "Burkina Faso", "ville": "Ouagadougou",
            "interet": "installer", "langue": "fr", "consentement": True, "source": "facebook"}
    base.update(plus)
    return base


def fiches_admin(client, admin, **params):
    r = client.get("/api/admin/interesses", headers=admin, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_inscription_enregistree_et_messages_envoyes(client, admin, liluvine):
    donnees = fiche()
    r = client.post("/api/interesses", json=donnees)
    assert r.status_code == 201, r.text
    assert r.json()["lien"].endswith("/app/com.shuyah.store")
    numero = liluvine_wa.normaliser_numero(donnees["whatsapp"])
    ligne = next(f for f in fiches_admin(client, admin)["interesses"] if f["whatsapp"] == numero)
    assert ligne["prenom"] == "Awa" and ligne["etat"] == "nouveau" and ligne["source"] == "facebook"
    assert "ip" not in ligne                                   # l'empreinte d'adresse n'est jamais montrée
    # Bienvenue à la personne (en français, avec le lien) + alerte à l'équipe
    destinataires = [m["to"] for m in liluvine]
    assert numero in destinataires and "+22625658165" in destinataires
    bienvenue = next(m for m in liluvine if m["to"] == numero)
    assert "Bonjour Awa" in bienvenue["message"] and "/app/com.shuyah.store" in bienvenue["message"] and "STOP" in bienvenue["message"]
    alerte = next(m for m in liluvine if m["to"] == "+22625658165")
    assert numero in alerte["message"] and "Installer ShuyahStore" in alerte["message"]


def test_message_de_bienvenue_en_anglais(client, liluvine):
    donnees = fiche(langue="en", prenom="John", interet="publier")
    assert client.post("/api/interesses", json=donnees).status_code == 201
    numero = liluvine_wa.normaliser_numero(donnees["whatsapp"])
    texte = next(m for m in liluvine if m["to"] == numero)["message"]
    assert texte.startswith("Hello John") and "developer account" in texte


def test_meme_numero_une_seule_fiche_et_un_seul_message(client, admin, liluvine):
    donnees = fiche()
    assert client.post("/api/interesses", json=donnees).status_code == 201
    deuxieme = client.post("/api/interesses", json={**donnees, "interet": "partenaire"})
    assert deuxieme.status_code == 201                         # même réponse : on ne révèle pas que le numéro est connu
    numero = liluvine_wa.normaliser_numero(donnees["whatsapp"])
    lignes = [f for f in fiches_admin(client, admin)["interesses"] if f["whatsapp"] == numero]
    assert len(lignes) == 1 and lignes[0]["interet"] == "partenaire"
    assert sum(1 for m in liluvine if m["to"] == numero) == 1  # pas de 2e message de bienvenue


def test_robot_champ_piege_rien_enregistre(client, admin, liluvine):
    donnees = fiche(site_web="http://spam.exemple")
    r = client.post("/api/interesses", json=donnees)
    assert r.status_code == 201                                # le robot croit avoir réussi
    numero = liluvine_wa.normaliser_numero(donnees["whatsapp"])
    assert not [f for f in fiches_admin(client, admin)["interesses"] if f["whatsapp"] == numero]
    assert not liluvine


@pytest.mark.parametrize("plus, attendu", [({"consentement": False}, "Cochez la case"), ({"whatsapp": "12"}, None), ({"whatsapp": "abc-def-ghi"}, "Numéro WhatsApp invalide"),
                                           ({"prenom": "   "}, "Prénom et pays"), ({"interet": "autre"}, None)])
def test_saisies_refusees(client, plus, attendu):
    r = client.post("/api/interesses", json=fiche(**plus))
    assert r.status_code == 422
    if attendu:
        assert attendu in r.json()["detail"]


def test_limite_par_heure_et_par_adresse(client):
    for _ in range(interesses.ENVOIS_PAR_HEURE):
        assert client.post("/api/interesses", json=fiche()).status_code == 201
    r = client.post("/api/interesses", json=fiche())
    assert r.status_code == 429 and "une heure" in r.json()["detail"]


def test_source_nettoyee_et_textes_sans_controle(client, admin):
    donnees = fiche(source="<script>Facebook Ads!</script>", prenom="Awa\n\tBADINI")
    assert client.post("/api/interesses", json=donnees).status_code == 201
    numero = liluvine_wa.normaliser_numero(donnees["whatsapp"])
    ligne = next(f for f in fiches_admin(client, admin)["interesses"] if f["whatsapp"] == numero)
    assert ligne["source"] == "scriptfacebookadsscript" and ligne["prenom"] == "Awa BADINI"


def test_sans_liluvine_l_inscription_marche_quand_meme(client, admin):
    # Liluvine non configuré (cas des tests par défaut) : rien n'est bloqué
    assert client.post("/api/interesses", json=fiche()).status_code == 201


def test_administration_etat_compteur_suppression(client, admin, compte):
    donnees = fiche()
    client.post("/api/interesses", json=donnees)
    numero = liluvine_wa.normaliser_numero(donnees["whatsapp"])
    ligne = next(f for f in fiches_admin(client, admin)["interesses"] if f["whatsapp"] == numero)
    avant = client.get("/api/admin/interesses/compteur", headers=admin).json()["nouveaux"]
    assert avant >= 1
    assert client.post(f"/api/admin/interesses/{ligne['id']}/etat", headers=admin, json={"etat": "contacte"}).status_code == 200
    assert client.get("/api/admin/interesses/compteur", headers=admin).json()["nouveaux"] == avant - 1
    assert any(f["id"] == ligne["id"] for f in fiches_admin(client, admin, etat="contacte")["interesses"])
    assert client.post(f"/api/admin/interesses/{ligne['id']}/etat", headers=admin, json={"etat": "n_importe"}).status_code == 422
    assert client.delete(f"/api/admin/interesses/{ligne['id']}", headers=admin).status_code == 200
    assert client.delete(f"/api/admin/interesses/{ligne['id']}", headers=admin).status_code == 404
    # Un simple compte (non administrateur) ne voit rien
    _, entetes = compte()
    assert client.get("/api/admin/interesses", headers=entetes).status_code == 403


def test_export_csv_lisible_et_sans_injection_de_formule(client, admin):
    donnees = fiche(prenom="=1+1", ville="@SOMME")
    client.post("/api/interesses", json=donnees)
    r = client.get("/api/admin/interesses/export.csv", headers=admin)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    texte = r.content.decode("utf-8")
    assert texte.startswith("﻿")
    lignes = list(csv.reader(io.StringIO(texte.lstrip("﻿")), delimiter=";"))   # relu avec un vrai lecteur CSV
    assert lignes[0][:3] == ["Inscrit le", "Prénom", "WhatsApp"]
    ligne = next(l for l in lignes[1:] if l[2] == liluvine_wa.normaliser_numero(donnees["whatsapp"]))
    assert ligne[1] == "'=1+1" and ligne[4] == "'@SOMME"
