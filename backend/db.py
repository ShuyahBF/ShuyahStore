"""Connexion MongoDB (Motor) avec préfixage automatique des collections : `db.users` → collection `ss_users`."""
from __future__ import annotations

from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorDatabase

from config import get_settings

SANS_ID = {"_id": 0}                              # le champ interne "_id" de MongoDB n'est jamais renvoyé


class PrefixedDatabase:
    """Accès aux collections avec le préfixe du projet."""

    def __init__(self, database: AsyncIOMotorDatabase, prefix: str):
        self._database = database
        self._prefix = prefix

    def __getattr__(self, name: str) -> AsyncIOMotorCollection:
        return self._database[f"{self._prefix}{name}"]


def _make_client(mongo_url: str):
    # MONGO_URL=mongomock:// → base EN MÉMOIRE (tests). Jamais en production : rien n'est conservé à l'arrêt.
    if mongo_url.startswith("mongomock://"):
        from mongomock_motor import AsyncMongoMockClient

        return AsyncMongoMockClient()
    from motor.motor_asyncio import AsyncIOMotorClient

    return AsyncIOMotorClient(mongo_url)


_settings = get_settings()
_client = _make_client(_settings.mongo_url)
db = PrefixedDatabase(_client[_settings.mongo_db_name], _settings.mongo_collection_prefix)


async def ensure_indexes() -> None:
    """Index uniques et index de recherche (idempotent : relancé à chaque démarrage). Règle 7 : un index sur chaque filtre fréquent."""
    await db.users.create_index("id", unique=True)
    await db.users.create_index("email", unique=True)
    # Connexion par Google : une identité Google ne peut être liée qu'à UN compte
    await db.users.create_index("google.sub", unique=True, partialFilterExpression={"google.sub": {"$type": "string"}})
    await db.officielles.create_index("paquet", unique=True)                # lot 84 : applications officielles (empreintes authentiques)
    await db.cnib.create_index("user_id", unique=True)                       # CNIB (lot 24) : une fiche par compte
    await db.cnib.create_index("empreinte_numero")                          # unicité d'une CNIB entre comptes
    await db.cnib_essais.create_index("ip")
    await db.cnib_acces.create_index("le")                                  # journal des accès aux CNIB
    # Applications : un nom de paquet = une seule fiche ; listes par statut, par développeur, par catégorie
    await db.sauvegardes.create_index("id", unique=True)                    # sauvegardes en ligne chiffrées (lot 9)
    await db.applications.create_index("id", unique=True)
    await db.applications.create_index("paquet", unique=True)
    await db.applications.create_index([("statut", 1), ("recommandee", -1), ("maj_le", -1)])
    await db.applications.create_index([("statut", 1), ("categorie", 1)])
    await db.applications.create_index("developpeur_id")
    # Versions : une version par application et par numéro ; file d'attente de validation ; recherche par empreinte du fichier
    await db.versions.create_index("id", unique=True)
    await db.versions.create_index([("app_id", 1), ("version_code", -1)], unique=True)
    await db.versions.create_index([("statut", 1), ("cree_le", 1)])
    await db.versions.create_index("sha256")
    # Fichiers stockés en base, découpés en morceaux
    await db.fichiers.create_index("id", unique=True)
    await db.morceaux.create_index([("fichier_id", 1), ("n", 1)], unique=True)
    # Avis : un seul par utilisateur et par application
    await db.avis.create_index([("app_id", 1), ("user_id", 1)], unique=True)
    await db.avis.create_index([("app_id", 1), ("cree_le", -1)])
    # Téléchargements : un seul compté par version, par origine et par jour (compteur honnête) ; effacés après 400 jours
    await db.telechargements.create_index([("version_id", 1), ("origine", 1), ("jour", 1)], unique=True)
    await db.telechargements.create_index([("app_id", 1), ("user_id", 1)])
    await db.telechargements.create_index("date", expireAfterSeconds=400 * 24 * 3600)
    # Installations signalées par l'application Android : un appareil compte une seule fois par application
    await db.installations.create_index([("appareil_id", 1), ("app_id", 1)], unique=True)
    await db.telechargements.create_index([("version_id", 1), ("appareil_id", 1)])
    await db.envois_stats.create_index("cle", unique=True)                                        # un rapport hebdomadaire par développeur et par semaine
    await db.telechargements.create_index([("adresse", 1), ("jour", 1), ("compte", 1)])            # plafonds par adresse (protection contre le gonflage)
    # Clés d'accès (WebAuthn) : une clé = un identifiant unique ; défis à usage unique, effacés après 10 minutes
    # Partage de ShuyahStore par WhatsApp : points des développeurs et installations parrainées (une seule par origine et par application)
    await db.users.create_index("code_partage", unique=True, partialFilterExpression={"code_partage": {"$type": "string"}})
    await db.partages.create_index([("user_id", 1), ("jour", 1)])
    await db.parrainages.create_index([("app_id", 1), ("origine", 1)], unique=True)
    await db.parrainages.create_index("dev_id")
    # Personnes intéressées (formulaire du site) : une fiche par numéro WhatsApp, effacée automatiquement à la date « expire » (2 ans)
    await db.interesses.create_index("whatsapp", unique=True)
    await db.interesses.create_index([("etat", 1), ("cree_le", -1)])
    await db.interesses.create_index("expire", expireAfterSeconds=0)
    # Assistant de la Page Facebook : un document par message / commentaire reçu (Meta peut renvoyer le même), effacé après 1 an
    await db.messenger.create_index("id", unique=True)
    await db.messenger.create_index([("etat", 1), ("recu_le", -1)])
    await db.messenger.create_index([("auteur", 1), ("recu_le", -1)])
    await db.messenger.create_index("expire", expireAfterSeconds=0)
    await db.passkeys.create_index("credential_id", unique=True)
    await db.passkeys.create_index("user_id")
    await db.defis.create_index("id", unique=True)
    await db.defis.create_index("cree_le", expireAfterSeconds=600)
    # Jetons de dépôt (publication automatique) : l'empreinte du jeton est unique ; liste par utilisateur
    await db.jetons_depot.create_index("empreinte", unique=True)
    await db.jetons_depot.create_index("user_id")
    # Signalements et échecs de connexion
    await db.signalements.create_index([("statut", 1), ("cree_le", -1)])
    await db.echecs_connexion.create_index([("cle", 1), ("date", 1)])
    await db.echecs_connexion.create_index("date", expireAfterSeconds=24 * 3600)


async def remplir_dates_publication() -> int:
    """Applications publiées avant l'ajout de `version_courante.publie_le` : la date est reprise de la fiche de leur version (idempotent). Rend le nombre d'applications corrigées."""
    corrigees = 0
    async for a in db.applications.find({"version_courante": {"$exists": True, "$ne": None}, "version_courante.publie_le": {"$exists": False}}, {"_id": 0, "id": 1, "version_courante": 1}):
        v = await db.versions.find_one({"id": a["version_courante"].get("id")}, {"_id": 0, "publie_le": 1, "cree_le": 1})
        quand = (v or {}).get("publie_le") or (v or {}).get("cree_le")
        if quand:
            await db.applications.update_one({"id": a["id"]}, {"$set": {"version_courante.publie_le": quand}})
            corrigees += 1
    return corrigees
