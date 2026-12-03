"""Limite de dépôts par jour : 20 pour tout développeur, 50 pour le seul compte administrateur."""
from config import Settings
from routes.developpeur import limite_depots


def test_limite_plus_large_pour_l_administrateur_seulement():
    s = Settings()
    assert limite_depots({"role": "utilisateur"}, s) == s.depots_par_jour == 20
    assert limite_depots({"role": "admin"}, s) == s.depots_par_jour_admin == 50
    assert limite_depots({}, s) == 20                      # compte sans rôle : limite ordinaire
