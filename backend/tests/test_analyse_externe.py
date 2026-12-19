"""Lot 82 — analyse d'un APK externe : adresses refusées (interne, http, Play Store), redirections revérifiées, taille plafonnée, fichier non APK refusé."""
import io

import httpx
import pytest

import analyse_externe as ae

PUBLIC = lambda h: ["93.184.216.34"]


def test_adresses_internes_refusees():
    for ip in ("127.0.0.1", "10.0.0.5", "192.168.1.9", "169.254.169.254", "::1", "0.0.0.0"):
        assert ae.adresse_interdite(ip)
    assert not ae.adresse_interdite("93.184.216.34")
    with pytest.raises(ae.AdresseRefusee):
        ae.verifier_adresse("https://interne.exemple/app.apk", lambda h: ["10.1.2.3"])
    with pytest.raises(ae.AdresseRefusee):
        ae.verifier_adresse("http://exemple.org/app.apk", PUBLIC)
    with pytest.raises(ae.AdresseRefusee) as e:
        ae.verifier_adresse("https://play.google.com/store/apps/details?id=a.b", PUBLIC)
    assert "Play Store" in str(e.value)
    assert ae.verifier_adresse("https://exemple.org/app.apk", PUBLIC) == "https://exemple.org/app.apk"


def _client(gestionnaire):
    return httpx.Client(transport=httpx.MockTransport(gestionnaire), follow_redirects=False)


def test_telechargement_et_redirection_revérifiee():
    def g(req):
        if req.url.path == "/a":
            return httpx.Response(302, headers={"location": "https://autre.exemple/b.apk"})
        return httpx.Response(200, content=b"PK" + b"x" * 100)
    sortie = io.BytesIO()
    assert ae.telecharger("https://exemple.org/a", sortie, 1000, PUBLIC, _client(g)) == 102
    # une redirection vers une adresse interne est refusée
    def interne(req):
        return httpx.Response(302, headers={"location": "https://interne.exemple/x"})
    with pytest.raises(ae.AdresseRefusee):
        ae.telecharger("https://exemple.org/a", io.BytesIO(), 1000, lambda h: ["10.0.0.1"] if "interne" in h else ["93.184.216.34"], _client(interne))


def test_taille_et_contenu_controles():
    with pytest.raises(ae.AdresseRefusee):
        ae.telecharger("https://exemple.org/a", io.BytesIO(), 50, PUBLIC, _client(lambda r: httpx.Response(200, content=b"PK" + b"x" * 500)))
    with pytest.raises(ae.AdresseRefusee) as e:
        ae.telecharger("https://exemple.org/a", io.BytesIO(), 5000, PUBLIC, _client(lambda r: httpx.Response(200, content=b"<html>page</html>")))
    assert "page web" in str(e.value)
    with pytest.raises(ae.AdresseRefusee):
        ae.telecharger("https://exemple.org/a", io.BytesIO(), 5000, PUBLIC, _client(lambda r: httpx.Response(404)))


def test_route_analyse_reservee_a_l_administrateur_et_sans_enregistrement(client, compte, admin, monkeypatch):
    """La route analyse un APK téléchargé (simulé), rend le rapport et n'enregistre rien ; un simple compte est refusé."""
    from tests.fabrique_apk import fabriquer
    octets = fabriquer("bf.externe.test", 7, "7.0", autorisations=("android.permission.INTERNET", "android.permission.READ_CONTACTS"))
    monkeypatch.setattr(ae, "telecharger", lambda url, dest, taille_max, *a, **k: dest.write(octets) or len(octets))
    _, entetes = compte()
    assert client.post("/api/admin/analyser-apk-externe", headers=entetes, json={"url": "https://exemple.org/a.apk"}).status_code == 403
    r = client.post("/api/admin/analyser-apk-externe", headers=admin, json={"url": "https://exemple.org/a.apk"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["paquet"] == "bf.externe.test" and d["version_code"] == 7 and "android.permission.READ_CONTACTS" in d["sensibles"]
    assert d["deja_dans_shuyahstore"] is False and len(d["sha256"]) == 64
    monkeypatch.setattr(ae, "telecharger", lambda *a, **k: (_ for _ in ()).throw(ae.AdresseRefusee("Adresse refusée")))
    assert client.post("/api/admin/analyser-apk-externe", headers=admin, json={"url": "https://play.google.com/x"}).status_code == 422
