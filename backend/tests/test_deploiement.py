"""Le serveur (rootDir backend) ne se redéploie que si un fichier de son dossier change : deploiement.txt suit la version du site."""
from pathlib import Path

import version_plateforme


def test_deploiement_suit_la_version():
    texte = (Path(__file__).resolve().parent.parent / "deploiement.txt").read_text()
    assert texte.strip() == f"VERSION={version_plateforme.lire_version_lot()[0]}"
