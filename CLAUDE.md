# ShuyahStore — règles du dépôt (propriétaire ShuyahBF)

Les règles permanentes du propriétaire (voir le CLAUDE.md de `ShuyahBF/Emergent`) s'appliquent ici : commits au nom de
`ShuyahBF <jfrancois.ouoba@gmail.com>` en français sans mention d'IA, commentaires clairs sur chaque bloc, aucun secret dans le dépôt,
version et lot mis à jour à chaque déploiement, compte rendu par e-mail HTML après chaque livraison, pictogramme + légende sur toute action,
toasts « … en cours » puis résultat, tableaux triables (survol bleu clair, sélection orange à police bleu nuit, nombres à droite),
listes finies en listes déroulantes, détails en fenêtre modale (28 / 36 rem, 85 % de hauteur), œil sur toute saisie secrète,
exemples « BADINI Awa » / « awa.badini@gmail.com », menus avec une majuscule à chaque mot, présence déclarée à SAWALI.

## Plateforme
- ShuyahStore = magasin d'applications Android africain (demande du propriétaire, 16/11/2026). Dépôt `ShuyahBF/ShuyahStore`, branche `main`.
- `backend/` : FastAPI + MongoDB (collections préfixées `ss_`) ; `frontend/` : React, Vite, Tailwind, `lucide-react`.
- Version : source unique `frontend/src/version.js` (VERSION + 1 à chaque déploiement, LOT = numéro de la PR fusionnée) ; le serveur la relit.
  Libellé court dans le pied de page et la page de connexion ; libellé détaillé (lot, commit) seulement dans l'administration.

## Décisions du propriétaire
- Les APK sont stockés **dans la base MongoDB**, en binaire, découpés en morceaux (`backend/stockage.py`) — pas de stockage externe (16/11/2026).
- L'interdiction des captures d'écran n'est PAS appliquée sur ShuyahStore (catalogue public ; décision du 16/11/2026).
- Clé de signature permanente (16/11/2026) : l'espace développeur permet de CRÉER sa clé (`frontend/src/lib/cleSignature.js`, `components/CleSignature.jsx`),
  de la télécharger en JSON (et en magasin .p12) et avertit de bien la conserver. La clé est fabriquée dans le navigateur : le serveur ne la reçoit
  JAMAIS et n'en garde aucune copie ; le mot de passe n'est pas écrit dans le fichier. Test : `cd frontend && node tests/cleSignature.test.mjs`.
- Double authentification (lot 3, 16/11/2026) : chaque utilisateur l'ACTIVE ou la DÉSACTIVE dans « Mon Compte » (code TOTP d'une application
  d'authentification + 8 codes de secours à usage unique). Secret gardé chiffré en base (clé dérivée de JWT_SECRET), codes de secours en empreinte ;
  activer exige le mot de passe, désactiver exige mot de passe + code. Changer JWT_SECRET rend les secrets illisibles (les codes de secours restent valables).
- Application Android ShuyahStore (lot 4, 16/11/2026), dossier `android/` (paquet `com.shuyah.store`) : application HYBRIDE — le site dans une fenêtre
  intégrée + le pont `window.ShuyahStoreAndroid` (`Pont.kt` ↔ `frontend/src/lib/pontAndroid.js`) pour installer, mettre à jour, désinstaller, ouvrir,
  connaître ce qui est installé, et le verrou par empreinte (activable / désactivable dans « Mon Compte » / « Réglages »).
  - Avant d'installer, le TÉLÉPHONE vérifie l'empreinte du fichier, le nom de paquet et le certificat (`Installeur.kt`) ; Android demande toujours confirmation.
  - Mises à jour : le téléphone reçoit l'index du catalogue (`GET /api/index`) et compare SUR PLACE ; la liste des applications installées n'est jamais envoyée.
  - Installations / désinstallations (`POST /api/appareils/evenement`) : comptées une fois par appareil et par application, et seulement si le serveur a vu
    cet appareil télécharger la version (en-tête `X-Appareil`, identifiant aléatoire).
  - Build : `cd android && gradle :app:assembleRelease -PsignerAvecCleLocale=true` (clé de test) ou variables `ANDROID_KEYSTORE_FILE` / `_PASSWORD` /
    `ANDROID_KEY_ALIAS` / `ANDROID_KEY_PASSWORD` (clé permanente, jamais dans le dépôt). Adresses : `-PsiteUrl=…` et `-PapiUrl=…`.
  - Règle « APK livré à chaque livraison » : toute livraison qui touche `android/` ou le pont envoie l'APK release (`shuyahstore-X.Y.apk`, version + 1).

- Vérification de l'e-mail (lot 6) : code à 6 chiffres envoyé par SMTP (`backend/email_envoi.py`, variables `SMTP_*` saisies par le propriétaire dans Render, jamais dans le dépôt).
  Valable 15 min, 5 essais, 1 envoi / minute et 5 / jour ; seule l'empreinte du code est gardée. Réglage `EMAIL_VERIFIE_POUR_DEPOSER` (auto = exigée seulement si SMTP est configuré :
  un service d'e-mail absent ne bloque jamais l'utilisateur honnête). La fiche d'une application montre « e-mail vérifié » du développeur.

- Clés d'accès (lot 7) : connexion au SITE par empreinte, visage ou code du téléphone (WebAuthn, `backend/routes/passkeys.py`, `frontend/src/lib/passkeys.js`). Se règle dans « Mon Compte »
  (ajout et suppression avec le mot de passe). Vérification de l'utilisateur EXIGÉE, défi à usage unique de 5 min, compteur de signatures contre les clés clonées ; une connexion par clé
  d'accès vaut authentification forte (pas de second code). Liée au nom de domaine du site (`WEBAUTHN_RP_ID`, par défaut le domaine de `FRONTEND_ORIGIN`) : changer de domaine oblige à recréer les clés.
  Dans l'application Android (fenêtre intégrée), les clés d'accès ne sont pas proposées : on y utilise le verrou par empreinte. `cryptography` est épinglée à la version exigée par `webauthn`.

## Règles propres à ShuyahStore (sécurité, règle 21)
- Règles de qualité des APK (lot 5) : `backend/regles_qualite.py`, fonction pure testée. BLOQUANT (dépôt refusé avec explication) : version débogable, niveau cible
  Android < 23 (refusée par Android 14+), combinaison SMS + accessibilité + superposition d'écran. ALERTE (dépôt accepté, montrée au développeur ET à l'administrateur) :
  autorisation sensible non annoncée dans la description, nouvelles autorisations sensibles par rapport à la version précédente, niveau cible ancien, clé de test.
  Une alerte aide la décision de l'administrateur, elle ne décide pas seule.
- Rien de ce que déclare un développeur n'est cru sur parole : paquet, version, autorisations et certificat sont LUS dans l'APK par `backend/apk.py`,
  qui VÉRIFIE la signature v2 / v3 et l'intégrité du fichier. Toute évolution de ce module garde ses tests (`tests/test_apk.py`) et reste
  conforme à l'outil officiel `apksigner`.
- Une mise à jour porte le même certificat et un numéro de version plus grand ; un paquet appartient à son premier déposant ; une version
  débogable est refusée ; chaque version est validée par l'administrateur avant publication ; un changement de clé n'est possible qu'avec
  l'autorisation de l'administrateur et reste affiché aux utilisateurs.
- Compteurs honnêtes : un téléchargement compté par version, par origine et par jour ; la mention « a téléchargé » d'un avis est constatée par le serveur.
- Le téléchargement et la consultation ne demandent jamais de compte.
- Écran : dire clairement ce qui est « vérifié par ShuyahStore » (signature, intégrité) et ce qui est seulement « déclaré » (nom du signataire, e-mail).

## Tests avant toute livraison
- `cd backend && python -m pytest tests -q` (base en mémoire, petits APK signés fabriqués par `tests/fabrique_apk.py`).
- `cd frontend && npm run build`.

- Jetons de dépôt (lot 8) : un jeton `ssd_…` permet de DÉPOSER des APK depuis un script (`/api/dev/depot`, `/api/dev/apps`), rien d'autre. Création / révocation dans « Mon Compte » (mot de passe redemandé,
  `frontend/src/components/JetonsDepot.jsx`, `backend/routes/auth.py`). Seule l'empreinte est gardée, le jeton n'est montré qu'une fois. « Publication directe » : administrateur seulement, et seulement
  pour un dépôt sans alerte (hors clé de test) ; sinon la validation de l'administrateur reste obligatoire.

- Sauvegardes en ligne chiffrées (lot 9, 16/11/2026) : `backend/routes/sauvegardes.py` — coffre anonyme à deux clés pour les applications (Personnel de maison). Le téléphone chiffre TOUT (AES-256-GCM, clé
  dérivée de la phrase secrète de l'utilisateur) et n'envoie que des octets illisibles + un identifiant et un jeton DÉRIVÉS de la phrase ; le serveur ne garde que l'empreinte du jeton. Deux versions
  gardées (courante + précédente, comme auRor), 60 Mo au plus, 6 envois par heure et par adresse IP, 3000 sauvegardes au plus. Même principe que la sauvegarde en ligne d'auRor, sans compte.

- Version en cours et durée depuis la dernière publication (17/11/2026) : le catalogue (carte), la fiche et « Toutes les applications » (administration) affichent « Version X » et « il y a 3 mois » (`ilYa` dans `frontend/src/lib/format.js`, testé par `frontend/tests/ilYa.test.mjs`). La date vient de `version_courante.publie_le`, posée à chaque publication ; `remplir_dates_publication` (db.py) la reprend au démarrage pour les applications déjà publiées.

- Mises à jour signalées (lot 21, 17/11/2026) : (1) SITE — `components/NouvelleVersionBandeau.jsx` + `lib/versionSite.js` (même principe que SAWALI et ALBARKA) : toutes les 5 minutes et quand la page redevient visible, la page d'accueil est relue sans cache ; si les noms des fichiers principaux ont changé, un bandeau « Une nouvelle version de ShuyahStore est disponible » propose « Actualiser ». Test : `node tests/versionSite.test.mjs`. (2) APPLICATION ANDROID (1.1) — `MajNotifications.kt` : tâche planifiée (JobScheduler, toutes les 6 h, rejouée au redémarrage) qui compare l'index du catalogue aux versions installées SUR le téléphone et notifie ; une mise à jour n'est annoncée que si l'application installée porte la MÊME clé de signature, chaque version n'est annoncée qu'une fois ; un clic ouvre « Mes applications ». Réglage dans « Mon Compte » (pont `notificationsMaj` / `definirNotificationsMaj`) ; permission POST_NOTIFICATIONS demandée une fois (Android 13+).

- Installation refusée à tort (application 1.1, corrigé en 1.2, 17/11/2026) : les APK sont signés en schéma v2 SEUL (pas de chaîne de certificats v3) ; la 1.1 ne lisait que `signingCertificateHistory`, vide dans ce cas, et refusait toute installation (« sa signature n'est pas celle affichée par ShuyahStore »). `Installeur.lireArchive` réunit maintenant `apkContentsSigners` et l'historique ; le message de refus cite les 8 premiers caractères des deux empreintes ; une application DÉJÀ installée avec une autre clé (ex. clé de test) donne un message clair (sauvegarder, désinstaller, réinstaller). Leçon : un contrôle de l'application Android doit être essayé sur un vrai téléphone avant la livraison.

- Connexion par NUMÉRO WhatsApp (lot 23, 17/11/2026 : « j'essaie de me connecter par numéro de téléphone ») : `POST /api/auth/connexion-whatsapp/demande` puis `POST /api/auth/connexion-whatsapp` (numéro VÉRIFIÉ exigé, sans e-mail ni mot de passe). Même code et mêmes limites que
  la connexion par e-mail (1 envoi par minute, 10 par jour, 5 essais, usage unique, 10 minutes) ; réponse identique que le numéro existe ou non ; un numéro inconnu compte comme un essai raté ; la double authentification par application reste exigée si elle est activée.

- CNIB à l'inscription (lot 24, 17/11/2026 : « photo couleur de sa CNIB… analysée, date d'expiration vérifiée… comme beAuthentik ») : `backend/cnib.py` + `backend/routes/cnib.py`
  (`POST /auth/inscription-cnib`, `/moi/cnib`, `/admin/cnib…`), site : `ChampCnib`, `CarteCnib`, `RevueCnib`. Réglage `CNIB_A_L_INSCRIPTION` (défaut oui), âge minimum 18 ans.
  Chaîne : examen de l'image (format, taille, COULEUR, métadonnées retirées) → lecture par l'IA (clé `ANTHROPIC_API_KEY`, SECRET saisi par le propriétaire dans Render) qui
  TRANSCRIT seulement → décision par du code pur (`decider`, testée) : défaut certain = refus (rien n'est gardé), doute ou IA absente = revue humaine, jamais d'approbation automatique sans lecture.
  Une même CNIB (empreinte HMAC du numéro) n'ouvre pas deux comptes ; photo CHIFFRÉE (Fernet) en base, lisible par l'administrateur seul, à la demande, sans cache ; seul le numéro masqué est gardé.
  Les comptes créés avant le lot 24 ne sont pas touchés ; un compte avec CNIB non vérifiée ou expirée ne dépose pas d'APK. 6 analyses par heure et par adresse IP. Tests : `tests/test_cnib.py`.
  Confidentialité : la photo est envoyée au service d'IA d'Anthropic pour lecture (à dire dans la politique de confidentialité).

- RÈGLE DE SÉCURITÉ DES IDENTITÉS (propriétaire, 17/11/2026 : « le pays veut accroître la lutte contre le grand banditisme et les actes violents : tout ce qui peut être une occasion de voler des identités doit être bien sécurisé. C'est une nouvelle règle ») — pour TOUTE plateforme qui touche une pièce d'identité (CNIB, passeport, photo de visage, numéro) :
  1. MINIMISER : ne garder la photo que si une revue humaine est nécessaire ; la supprimer dès la décision (ou après un délai fixé, ici 30 jours) ; ne garder que les champs lus, numéro MASQUÉ + empreinte HMAC.
  2. CHIFFRER avec une clé DÉDIÉE (`CNIB_CLE`, distincte de JWT_SECRET, secret saisi dans Render) ; l'ancienne clé reste lisible en lecture pour la rotation.
  3. RESTREINDRE : administrateur seul, avec double authentification OBLIGATOIRE, à la demande, jamais en cache (`no-store`).
  4. JOURNALISER chaque consultation et décision (qui, quoi, quand, IP) — jamais le contenu ni le numéro — et rendre le journal consultable.
  5. LIMITER les abus (essais par IP) et ne jamais approuver automatiquement sans lecture fiable ; une même pièce n'ouvre pas deux comptes.
  6. Dire l'envoi à un service d'IA dans la politique de confidentialité. Tests : `tests/test_cnib.py`.

- Enregistrement d'écran de débogage (application Android 1.3, 17/11/2026) : petite icône discrète (rond translucide en bas à gauche, visible aussi sur la page de connexion) qui filme tout l'écran (10 min au plus, sans son, accord d'Android à chaque fois, notification pendant l'enregistrement). La vidéo reste sur le téléphone, partagée par l'utilisateur lui-même, effacée après 7 jours. Code : `android/.../EnregistreurEcran.kt` (+ `EnregistreurEcranLogique.kt` testé). Retrait à la compilation : `-PsansEnregistrement=true`.
- Vérification manuelle forcée (lot 26, 17/11/2026 : « donne à l'administrateur de forcer une validation des pièces si l'appareil photo est de mauvaise qualité ») : case « Demander une vérification manuelle » à l'inscription et dans « Ma CNIB ».
  Cochée, un défaut de QUALITÉ (flou, petite photo, noir et blanc) mène à la revue humaine au lieu d'un refus ; les défauts de FOND (pas une CNIB, photocopie / capture, expirée, mineur, fichier illisible) restent refusés. L'administrateur approuve en « forçant » (journal : `approuvee_forcee`) ou refuse avec motif.

- Mises à jour du catalogue (site 26, lot 30, 18/11/2026 : « marquer les applications installées et non à jour », dans l'application Android seulement) : sur les cartes du catalogue, repère « Installée · mise à jour disponible » ou « Installée · à jour » ; petit rond bleu nuit avec badge orange (en bas à droite, même allure que le rond d'enregistrement) qui ouvre la liste des mises à jour avec « Mettre à jour » et « Tout mettre à jour » (une après l'autre, Android confirme chaque installation). La comparaison est faite SUR le téléphone (`GET /index` + `etatPaquets`), rien n'est envoyé. Code : `frontend/src/components/BoutonMisesAJour.jsx`, `lib/misesAJour.js` (test : `node tests/misesAJour.test.mjs`).

- Chargement d'une CNIB par l'ADMINISTRATEUR à partir d'un fichier (lot 25, 18/11/2026) : `POST /api/admin/cnib/charger` (e-mail du compte + fichier + case « vérification manuelle »), écran « Charger une CNIB (fichier) » dans « Vérification des CNIB ». Administrateur SEUL, avec la double authentification (comme toute consultation de CNIB). Aucun contournement : mêmes contrôles que l'inscription (image, lecture, décision, unicité du numéro) ; un doute envoie la fiche à la revue ; photo chiffrée, supprimée à la décision. Journalisé (`chargee_par_admin` : qui, quel compte, d'où ; jamais le contenu ni le numéro). Test : `test_admin_charge_une_cnib_depuis_un_fichier`.
- Pas de mise en veille pendant un téléchargement d'application (application Android 1.11, 19/11/2026 : « bloquer les mises en veille » ; publiée d'abord en 1.7 puis 1.9, écrasée à chaque fois par une nouvelle version de la branche principale (1.8, 1.10) tant que la PR n'était pas fusionnée, rétablie en 1.11) : `android/.../SansVeille.kt` — écran allumé (FLAG_KEEP_SCREEN_ON), processeur éveillé (WakeLock partiel, 30 min au plus) et Wi-Fi à pleine puissance (WifiLock) tant qu'un téléchargement est en cours ; rendus à la fin du DERNIER (compteur `CompteurTelechargements`, « Tout mettre à jour » enchaîne plusieurs téléchargements), dans un bloc `finally` de `Installeur.installer`. Permissions `WAKE_LOCK` et `ACCESS_WIFI_STATE`. Test : `SansVeilleTest`. Limite : si l'utilisateur quitte l'application, Android peut quand même l'arrêter (un service au premier plan serait l'étape suivante).

## Tableaux de plus de 30 lignes : barre de défilement (règle 24, 18/11/2026 : « C'est une règle à considérer partout sur toutes les plateformes »)
- Tout tableau qui présente PLUS DE 30 LIGNES défile dans son cadre (hauteur = 30 lignes + l'en-tête) au lieu d'allonger la page ; l'en-tête reste visible en haut pendant le défilement ;
  à l'impression, toutes les lignes sortent. Exception possible : `<table data-sans-defilement>`.
- Mise en œuvre ici : module global `frontend/src/lib/defilementTableaux.js` installé au démarrage du site (règles CSS dans `index.css`) : rien à ajouter tableau par tableau.

## Compte rendu par e-mail AUTOMATIQUE après toute livraison (règle du propriétaire, 19/11/2026 : « L'envoi de l'e-mail doit être automatique »)
- L'e-mail HTML à jfrancois.ouoba@gmail.com (outil Gmail, voir règle 12) part TOUT SEUL à la fin de CHAQUE livraison, sans que le
  propriétaire ait à le demander ni à le rappeler, et sans demander confirmation avant l'envoi.
- « Livraison » = tout ce qui atteint le propriétaire ou les utilisateurs, même sans fusion ni déploiement Render : dépôt d'un APK ou d'une
  nouvelle version dans ShuyahStore, publication d'une version, correction, changement de libellé, simple règle ajoutée au CLAUDE.md, fichier
  envoyé au propriétaire. Aucune exception de taille.
- Ne pas conclure « la règle ne s'applique pas, rien n'a été déployé sur Render » : en cas de doute, envoyer l'e-mail.
- Contenu : date et heure, identification (dépôt, branche, commit, version, lot), périmètre, comment vérifier, à activer, points
  d'attention, reste à faire. Jamais de secret (clé, mot de passe, chaîne de connexion) dans l'e-mail.
- Charger l'outil Gmail avec ToolSearch AVANT de dire qu'il manque ; s'il est vraiment indisponible, le dire dans le chat et ne pas clore la livraison.


## Pastilles de notifications dans le menu (RÈGLE PERMANENTE du propriétaire, 19/11/2026 : « pour toutes les plateformes disposant d'une sidebar »)
- Chaque lien de menu (sidebar, barre de navigation) qui reçoit des notifications affiche une BULLE avec le NOMBRE d'éléments non encore lus / traités : Centre de Messagerie, Réservations, Alertes, Stock, Demandes… Le nombre est écrit (jamais la couleur seule), plafonné à « 99+ », avec une étiquette d'accessibilité.
- Une seule route légère de compteurs par plateforme (filtrée par droits), relue périodiquement (30 s) et après chaque action qui change un compteur ; calculs lourds gardés quelques dizaines de secondes (règle 7). Tout NOUVEAU lien qui reçoit des notifications ajoute sa clé et sa pastille.
- Modèle : Dialyse, `GET /notifications/compteurs` (`backend/app/notifications.py`) et `frontend/src/composants/MiseEnPage.jsx`.

## Adresse de retour de SAWALI (règle 7, lot 39, propriétaire 20/11/2026)
- `POST /api/webhooks/liluvine-retour` (`backend/routes/retours_sawali.py`), signée avec `LILUVINE_WA_HMAC` (X-Timestamp, X-Signature = HMAC-SHA256(clé, "<horodatage>.<corps brut>"), 5 minutes) ; sans clé 503, signature fausse 401.
- `stats_du_jour` → indicateurs agrégés (applications publiées / en attente, comptes, téléchargements du jour), sans donnée personnelle, + `version` et `deploye_le` ; `desinscription` (STOP) → compte marqué `whatsapp_desinscrit` ; `statut`, `reponse` et autres types → trace minimale (`retours_sawali`), JAMAIS le contenu d'un message.
- Dans SAWALI : émetteur « shuyahstore » → « URL de retour » = `https://api.shuyahstore.store/api/webhooks/liluvine-retour` (« URL des statistiques » vide). Tests : `backend/tests/test_retours_sawali.py`.

## Journal de diagnostic des retours de SAWALI (lot 40, propriétaire 20/11/2026)
- `POST /api/webhooks/liluvine-retour` écrit dans le journal du serveur (visible dans Render, logger « uvicorn.error ») : pour un `statut`, l'état de remise, l'identifiant du message et la cause éventuelle ; pour les autres types, le type seul. JAMAIS le texte d'un message ni un numéro. Sert à comprendre pourquoi un code WhatsApp n'arrive pas. Test : `test_journal_de_diagnostic_sans_contenu`.

## Règle de communication : TOUJOURS donner l'URL de retour SAWALI (propriétaire, 20/11/2026 : « donne-moi toujours cette URL de retour si elle doit être configurée, n'attends pas que je te le demande »)
- Chaque fois qu'une livraison touche WhatsApp / Liluvine ou qu'un réglage reste à faire dans SAWALI, le compte rendu (chat ET e-mail) donne l'URL À SAISIR, prête à copier : émetteur « shuyahstore » → « URL de retour » = `https://api.shuyahstore.store/api/webhooks/liluvine-retour` (« URL des statistiques » vide). Même principe pour toute autre plateforme (Dialyse : `https://api.looisdialyse.cloud/api/webhooks/liluvine-retour`).

## Icônes générées par l'IA, heure de publication, anciennes adresses (lot 42, propriétaire, 20/11/2026)
- **Icône par l'IA** : cadre « Icône de l'application (dessinée par l'IA) » dans « Modifier la fiche » de l'espace développeur (`components/IconeIA.jsx`). `POST /api/dev/apps/{id}/icone/ia` (propriétaire de l'application ou administrateur ; 8 générations par heure et par compte ; clé `ANTHROPIC_API_KEY` dans Render, sinon 503 clair) fait dessiner 3 propositions par Claude : des SVG VECTORIELS à deux couches de 108 x 108 (`fond` + `premier_plan` dans la zone de sécurité de 66 x 66), jamais des pixels (Claude ne fabrique pas d'images).
  `backend/icone_ia.py` : liste blanche de balises et d'attributs, refus de tout script, texte, style, image, lien ou adresse externe, 24 Ko au plus par couche ; la réponse de l'IA n'est jamais crue sur parole. Le navigateur compose les PNG (`lib/iconeAndroid.js`) : « Utiliser cette icône » envoie un PNG 512 x 512 à `POST /apps/{id}/icone` (REMPLACE l'icône du magasin, règle 15 : rien d'enregistré avant le clic) ; « Pack APK (.zip) » fabrique `res/` (icônes classiques, rondes et adaptatives, 5 densités, XML adaptatif, `play-store-512.png`, `LISEZ-MOI.txt`) pour une prochaine version de l'application (l'icône DANS l'APK ne change qu'avec une nouvelle version). Archive ZIP maison sans dépendance (`lib/zipMinimal.js`). Tests : `backend/tests/test_icone_ia.py`, `frontend/tests/zip.test.mjs`.
- **Heure de publication** : la date de publication d'une version s'affiche avec son HEURE (`dateHeure`) sur la fiche, dans la liste des versions, l'espace développeur, l'administration et l'infobulle du catalogue.
- **Anciennes adresses (corrigé, lot 43)** : `App.jsx` n'affiche que `components/EcranAncienneAdresse.jsx` quand la page est ouverte par une adresse `*.onrender.com` (`lib/adresses.js`, test `node tests/adresses.test.mjs`) : TOUT le reste est masqué (menu, catalogue, connexion, boutons flottants), il ne reste qu'un message et UN bouton. Dans l'application Android (versions 1.7 et avant) le bouton « Mettre à jour ShuyahStore » télécharge lui-même la dernière version (`GET /apps/com.shuyah.store` puis `installerEtSignaler` : empreinte, paquet et signature vérifiés, Android demande confirmation), avec barre de progression, message d'erreur et bouton « Réessayer » (le premier essai, un simple lien vers la fiche, ne faisait rien : constat du propriétaire sur capture, 20/11/2026) ; dans un navigateur, le bouton ouvre la même page sur `shuyahstore.store`. Les applications qui appellent seulement l'ancienne API (ex. Personnel de maison ≤ 1.49) n'affichent rien : elles passent à la nouvelle adresse à leur mise à jour. Vérifié dans un vrai navigateur avec un pont Android simulé (un seul bouton visible, appel du pont avec la bonne version et les bons certificats).

## CORS de transition : l'ancienne adresse du site reste autorisée (lot 44, constat du propriétaire sur capture, 20/11/2026 : « serveur injoignable »)
- `FRONTEND_ORIGIN` (render.yaml ET variable Render, qui doivent rester identiques : la fusion d'une PR peut réappliquer le fichier) contient `https://shuyahstore.store`, `https://www.shuyahstore.store` ET `https://shuyahstore-site.onrender.com`. Sans cette dernière, l'ancienne application Android (1.7 et avant, qui charge l'ancien site) reçoit « Serveur injoignable » (blocage CORS) et son écran de mise à jour ne peut rien faire. À retirer seulement quand plus aucune ancienne version n'est utilisée. Contrôle : `curl -I https://api.shuyahstore.store/api/apps/com.shuyah.store -H "Origin: https://shuyahstore-site.onrender.com"` doit répondre `Access-Control-Allow-Origin`.

## Liste des autorisations : plus de débordement (lot 45, constat du propriétaire sur capture, 20/11/2026)
- `components/BlocSignature.jsx` (`Autorisations`) : cases de la grille en `min-w-0`, texte en `[overflow-wrap:anywhere]`, une colonne sur téléphone : un nom technique long (FOREGROUND_SERVICE_CONNECTED_DEVICE…) passe à la ligne au lieu de recouvrir la case voisine ; l'étiquette « sensible » ne se coupe plus. Vérifié avec le CSS construit à 390 et 700 px.
- `backend/referentiel.py` : traduction des services d'arrière-plan (caméra, position, micro, médias, projection d'écran, appareil connecté, appel) et du Bluetooth ; une autorisation inconnue garde son nom technique, jamais de traduction inventée. Test : `tests/test_autorisations_libelles.py`.

## Icônes par l'IA : « Aperçu impossible » corrigé (lot 46, constat du propriétaire sur capture, 20/11/2026)
- Cause : le SVG « assaini » renvoyé par `icone_ia.assainir_svg` portait deux fois l'attribut `xmlns` (XML INVALIDE) et n'avait aucune taille intrinsèque ; les tests d'alors ne vérifiaient que des morceaux de texte, jamais la validité. Maintenant : espace de noms enregistré par défaut (un seul `xmlns`, jamais `ns0:`), ajouté si l'IA l'oublie, casse des attributs SVG conservée (`gradientUnits`, `viewBox`), `width="108" height="108"` explicites, et un garde-fou final qui REPARSE la sortie (XML invalide = proposition écartée). Tests : sortie validée avec un vrai analyseur XML (`test_la_sortie_est_un_xml_valide_avec_un_seul_xmlns`).
- Côté écran (`lib/iconeAndroid.js`, `components/IconeIA.jsx`) : chargement de l'image par `onload` (plus fiable que `decode()` pour un SVG), repli de `roundRect`, message d'erreur dans la console, et APERÇU SIMPLIFIÉ (couches empilées) si la composition par canvas échoue, au lieu de « Aperçu impossible ».
- Règle : un fichier produit par du code ou par l'IA se teste en le RELISANT avec un analyseur (XML, JSON, image), pas en cherchant des morceaux de texte.

## Débordement de page sur téléphone : éléments absolus dans un cadre qui défile (lot 47, constat du propriétaire sur capture, 21/11/2026 : « toujours un débordement »)
- Cause trouvée en reproduisant l'écran à 360 px : le champ fichier `sr-only` (position absolue) d'un bouton de tableau n'était pas rogné par le cadre `overflow-x-auto` (cadre non positionné) ; il élargissait la page à 518 px (bande vide à droite, page déplaçable de côté). Un tableau seul ne suffit pas à déborder : c'est l'élément absolu à l'intérieur.
- Règle : `.overflow-x-auto, .overflow-auto { position: relative }` (`index.css`) ; le bouton « icône » du développeur est aussi `relative`. Vérification : `window.innerWidth` doit rester égal à la largeur de l'écran (360) sur « Espace développeur », avec le tableau des applications.

## Sauvegardes : identifiant de l'installation (lot 48, propriétaire 23/11/2026 : « prévenir quand le casier contient déjà une sauvegarde d'un autre appareil »)
- `PUT /api/sauvegardes/{id}` accepte l'en-tête facultatif `X-Appareil` (16 à 64 caractères hexadécimaux ALÉATOIRES, propres à l'installation : rien de personnel) ; il est gardé par version et rendu par `GET /api/sauvegardes/{id}/info` (`appareil`, null pour une sauvegarde plus ancienne ou un en-tête mal formé).
  L'application (Personnel de maison 1.60) s'en sert pour ne jamais écraser en silence la sauvegarde d'un AUTRE appareil. Le serveur ne sait toujours rien de la phrase, de l'identifiant (e-mail ou téléphone) ni du contenu. Tests : `tests/test_sauvegardes.py`.

## Installation refusée : « fichier : illisible » (application 1.10, propriétaire 23/11/2026, vidéo de la tablette)
- Cause : sur certaines tablettes, `getPackageArchiveInfo` ne rend AUCUNE signature (le paquet est reconnu, les certificats sont vides) : l'application refusait d'installer (« sa signature n'est pas celle affichée par ShuyahStore (fichier : illisible…) »).
- Remèdes (`Installeur.lireArchive`, `LecteurSignature.kt`) : (1) on demande les DEUX formes de signature (`GET_SIGNING_CERTIFICATES` ET `GET_SIGNATURES`) ; (2) si Android ne rend toujours rien, `LecteurSignature` lit lui-même les certificats dans le « bloc de signature APK » (v2, v3, v3.1) du fichier, sans le vérifier (Android vérifie à l'installation, l'intégrité du fichier est contrôlée à part par son SHA-256).
  Tests : `LecteurSignatureTest` (petit APK v2 fabriqué, `src/test/resources/apk_signe_v2.apk`) ; contrôlé aussi sur le vrai APK de Personnel de maison 1.60 (38 Mo) : empreinte lue = celle affichée par ShuyahStore. À essayer sur la tablette.

## Connexion par compte Google (site 41, Android 1.12, propriétaire 24/11/2026)
- Même conception que sur auRor (`backend/google_auth.py` logique pure, `backend/routes/google.py`, test `tests/test_google.py`, aucun accès réseau) : flux OpenID Connect « à code » serveur → Google → serveur, état signé 10 min, code à usage unique 2 min remis au site, e-mail Google VÉRIFIÉ exigé, identité Google = un seul compte (index unique `google.sub`).
- SÉCURITÉ : aucun compte n'est créé ni rapproché par e-mail ; seul un compte DÉJÀ LIÉ (« Mon Compte » → Compte Google, connecté) ouvre une session par Google ; la liaison se retire avec le mot de passe. Google remplace le mot de passe, PAS les seconds facteurs : la double authentification (code de l'application ou de secours) et le code WhatsApp de connexion restent exigés dans `/auth/google/echange` (le code Google n'est consommé qu'à l'ouverture de la session). L'inscription (CNIB) ne passe jamais par Google.
- ACTIVATION (propriétaire) : Google Cloud Console → « ID client OAuth » de type APPLICATION WEB, URI de redirection `https://api.shuyahstore.store/api/auth/google/retour` ; variables Render `GOOGLE_CLIENT_ID` et `GOOGLE_CLIENT_SECRET` (SECRET, saisi par le propriétaire, jamais dans le chat). Sans elles, le bouton n'apparaît pas.
- Android : pont `ouvrirNavigateur` (adresses Google ou « /api/auth/google/ » seulement), retour par `shuyahstore://google?code=…` (filtre d'intention, `launchMode singleTask`, `onNewIntent` → `/connexion-google`). Site : `lib/google.js`, `pages/ConnexionGoogle.jsx`, `components/GoogleCompte.jsx`.

## Limites d'envoi des sauvegardes (site 42, lot 51, propriétaire 24/11/2026 : « Trop d'envois, essayez dans 1 heure : pour un test c'est long »)
- `routes/sauvegardes.py` : 40 envois par heure et par ADRESSE IP (plusieurs téléphones partagent un Wi-Fi) + 15 envois par heure et par CASIER (`limiteur_casier`) : la protection contre l'écrasement répété d'un casier est la limite par casier, le jeton reste exigé. Avant : 6 par heure et par adresse. Test : `test_limite_par_casier_et_large_par_adresse`.

## Catalogue : « Actualiser » toujours visible (site 43, lot 52, propriétaire 24/11/2026 : « le bouton Actualiser du catalogue n'est pas visible »)
- Sur téléphone, la rangée Chercher / Actualiser débordait de l'écran (liste déroulante trop large, boutons coupés). Les champs sont maintenant `min-w-0` / pleine largeur, et les deux boutons passent à la ligne (`flex-wrap`, 8 rem au moins chacun) : « Actualiser » (toast « Actualisation du catalogue en cours… » puis « Catalogue relu : n applications ») est toujours visible. `data-testid="actualiser-catalogue"`.

## Sonde Réseau (application Android, dossier `sonde-android/`, 26/11/2026)
- Projet Android INDÉPENDANT de l'application du magasin (`android/`) : paquet `com.shuyah.sonde`, publié dans ShuyahStore comme n'importe quelle application (dépôt par `POST /api/dev/depot`, signée avec la clé permanente). Toucher `sonde-android/` ne déclenche PAS la règle « APK ShuyahStore + 1 ».
- Elle mesure la connexion du téléphone (ping, HTTPS, débits soutenus vers Cloudflare) et envoie les mesures à SAWALI par la CLÉ DE LA SONDE (`X-Cle-Sonde` = variable `SONDE_RESEAU_CLE` de Render, saisie par le propriétaire, jamais dans le dépôt). Voir `sonde-android/README.md`. Tests : `cd sonde-android && gradle :app:testDebugUnitTest`.
- Version 1.1 (27/11/2026) : surveillance continue (service au premier plan `SurveillanceService`, type `specialUse`, notification permanente avec bouton Arrêter, durée choisie, relance au démarrage par `BootReceiver`, mesure de secours `SondeWorker` qui ne double jamais les mesures du service). Calculs purs testés : `Surveillance.kt` / `SurveillanceTest.kt`. Les autorisations ajoutées (FOREGROUND_SERVICE, FOREGROUND_SERVICE_SPECIAL_USE, POST_NOTIFICATIONS, WAKE_LOCK, RECEIVE_BOOT_COMPLETED) ne sont pas « sensibles » pour `regles_qualite.py`.

- Sonde Réseau 1.2 à 1.5 (27/11/2026) : **1.2** boutons exclusifs (`Activite.etat`, règle pure testée), hauteur des boutons qui s'adapte au texte, mesures SUSPENDUES sans Internet (reprise automatique), historique par réseau (`Reseau.kt` : `wifi:<routeur>` / `mobile:<opérateur>`, Wi-Fi préféré au mobile sous VPN) ; **1.3** graphiques en direct et par mesure (`Graphiques.kt`, `GraphiqueView.kt`) ; **1.4** test de débit dû une fois par heure selon l'HEURE (`Calculs.debitDu`), raison d'un échec affichée, relance après mise à jour ;
  **1.5** COMPTE GOOGLE OBLIGATOIRE + accord écrit à la première utilisation (refus = aucun accès, `AccesActivity`, `Compte.CONSENTEMENT_VERSION` = celle de `backend/sonde_communaute.py` de SAWALI : à changer ensemble), mesures envoyées à l'ESPACE COMMUN de SAWALI (`POST /api/sonde-reseau/communaute/envoi`, jeton par téléphone) additionnées par jour × zone de 2 km × connexion × opérateur, lieu APPROXIMATIF (ACCESS_COARSE_LOCATION seule, partage activé par défaut et désactivable, `Zone.kt`), verrou biométrique optionnel, déconnexion et retrait de l'accord. Jamais envoyés : nom du téléphone, nom du Wi-Fi, routeur, heure exacte.
  Côté SAWALI : lot 485 (`ShuyahBF/Emergent`, PR #610) ; Paramètres → « 🌍 Sonde réseau — espace commun des téléphones ». Tests : `cd sonde-android && gradle :app:testDebugUnitTest` (43).

## Partage de ShuyahStore par WhatsApp et points des développeurs (site 46, lot 62, propriétaire 09/12/2026)
- Bouton « Partager par WhatsApp » (`frontend/src/components/PartageWhatsApp.jsx`) dans l'Espace développeur et sur la fiche de ShuyahStore : le clic appelle `POST /api/dev/partage` (le SERVEUR compte le point, `backend/routes/partage.py`), puis ouvre `wa.me` avec le lien personnel `…/app/com.shuyah.store?p=<code>` (code de 8 caractères propre au compte, `users.code_partage`).
- Points : 1 point par partage, au plus `PARTAGES_PAR_JOUR` (20) comptés par jour et par développeur (anti-abus, réglable) ; le partage au-delà s'ouvre mais ne rapporte rien. Collection `partages`.
- Installations : seules comptent celles faites par le lien, UNE fois par origine (appareil ou adresse hachée) : le code `p` voyage dans l'adresse du téléchargement, la ligne `telechargements` garde `ref`, et l'installation est attribuée (`attribuer_installation`, collection `parrainages`, index unique application + origine) quand le téléchargement est COMPLET. Le premier partageur garde l'installation ; son propre téléchargement ne compte pas ; seule l'application ShuyahStore est concernée. Limite : des personnes derrière une même connexion sans identifiant d'appareil comptent comme une seule origine.
- Administration : tableau trié « Développeurs les plus actifs » (`GET /api/admin/developpeurs-actifs` : publications, installations, points de partage, installations par partage ; activité = publications + installations). Tests : `backend/tests/test_partage_whatsapp.py`.

## Trois cartes d'accueil : nouveautés, populaires, recommandées (site 47, lot 63, application 1.13, propriétaire 09/12/2026)
- `GET /api/apps/vitrine` (`routes/catalogue.py`, cache 60 s) : 6 applications par carte. Nouveautés = les plus récemment mises à jour ; Populaires = les plus téléchargées ; Recommandées = applications des développeurs dont les points (partages comptés + installations par leur lien) atteignent `POINTS_RECOMMANDATION` (20 par défaut), plus celles recommandées à la main par l'administrateur ; classées par points. Site : `CarteVitrine` dans `pages/Accueil.jsx`. Tests : `backend/tests/test_vitrine.py`.

## Personnes intéressées : formulaire hors Facebook (site 48, propriétaire 10/12/2026 : « recueillir les infos des personnes intéressées », versions française et anglaise)
- Pages publiques `/interesse` (FR) et `/en/interested` (EN), `frontend/src/pages/Interesse.jsx` : prénom, numéro WhatsApp, pays (liste déroulante qui propose l'indicatif), ville facultative, intérêt (installer / publier / partenaire), case de consentement OBLIGATOIRE. La source vient de l'adresse (`?src=facebook` ou `?utm_source=…`) : à mettre dans chaque lien de publicité ou de publication.
- But : seuls comptent ceux qui remplissent le formulaire (les clics « J'aime » d'une publicité Facebook ne prouvent rien). Publicités : objectif « Trafic » vers ces pages, jamais « Interaction ».
- Serveur `backend/routes/interesses.py` (`POST /api/interesses`) : champ piège `site_web` (robot → « merci » sans rien écrire), 5 envois par heure et par adresse IP, une fiche par numéro (index unique, même réponse si le numéro est déjà connu), IP gardée seulement en empreinte HMAC, effacement automatique après 2 ans (TTL sur `expire`).
- WhatsApp par Liluvine, APRÈS la réponse : message de bienvenue à la personne dans SA langue (lien de l'APK, STOP) + alerte à l'équipe aux numéros de la variable Render `INTERESSES_ALERTE_WHATSAPP` (séparés par des virgules ; vide = pas d'alerte). Rien n'est bloqué si Liluvine n'est pas configuré.
- Administration : section « Personnes intéressées » (`components/Interesses.jsx`) : chiffres par état, sources, tableau trié, filtre par état, état par ligne (Nouveau / Contacté / A installé / Sans suite), « Écrire » (wa.me), suppression avec confirmation, export CSV (« ; », BOM, cellules saisies neutralisées contre l'injection de formule). Pastille du lien « Administration » = fiches « Nouveau » (`GET /api/admin/interesses/compteur`, relue toutes les 30 s). Tests : `backend/tests/test_interesses.py`.

## Assistant de la Page Facebook : Messenger + commentaires (site 49, lot 65, propriétaire 10/12/2026 : « option 3 »)
- Webhook Meta `GET|POST /api/meta/webhook` (`backend/routes/messenger.py`) : vérification de l'abonnement par `META_VERIFY_TOKEN` ; chaque envoi est REFUSÉ sans signature `X-Hub-Signature-256` valide (HMAC-SHA256 du corps BRUT avec `META_APP_SECRET`) ; réponse 200 immédiate, traitement en tâche de fond ; un même événement n'est traité qu'une fois (index unique `messenger.id`) ; effacement après 1 an.
- Logique `backend/messenger.py` : lecture des événements (messages privés, commentaires ajoutés ; jamais nos propres échos ni les commentaires de la Page), rédaction par l'IA (`MESSENGER_MODELE`, défaut claude-haiku-5-5) À PARTIR DE LA FICHE `FICHE` UNIQUEMENT (à tenir à jour quand ShuyahStore change), réponse JSON CONTRÔLÉE (`lire_json_ia`) ; sans IA ou en cas d'échec : réponse fixe qui oriente vers l'APK, le formulaire et Liluvine, et demande un humain.
- Modes (Administration → « Messenger Et Commentaires Facebook ») : **Arrêt**, **Brouillon** (défaut : chaque réponse attend la validation, modifiable), **Automatique** (réponse immédiate ; spam en commentaire MASQUÉ, jamais supprimé). « Besoin d'un humain » (plainte, paiement, partenariat, question hors fiche) : alerte WhatsApp aux numéros `INTERESSES_ALERTE_WHATSAPP` et l'échange reste « À traiter ». Pastille du menu = personnes intéressées nouvelles + échanges à traiter.
- Envois : Messenger par Send API (`messaging_type: RESPONSE`, fenêtre de 24 h imposée par Meta), commentaires par réponse publique. Jeton de la Page DÉDUIT de `META_SYSTEM_TOKEN` (utilisateur système « Claude ShuyahStore » de l'entreprise Alphasofti) et gardé 1 h en mémoire ; `META_PAGE_ID` = 1583559888164092 ; `META_GRAPH_VERSION` (défaut v27.0 depuis le lot 80).
- Secrets saisis par le propriétaire dans Render, jamais dans le dépôt ni le chat : `META_APP_SECRET`, `META_SYSTEM_TOKEN` (+ `META_VERIFY_TOKEN`, mot de passe choisi par lui). Dans Meta : produit Webhooks → objet Page → URL `https://api.shuyahstore.store/api/meta/webhook`, champs `messages` et `feed`, puis abonner la Page à l'application. Pour répondre à TOUT le monde (pas seulement aux rôles de l'application), Meta exige l'accès AVANCÉ à `pages_messaging` (revue de l'application). Tests : `backend/tests/test_messenger.py` (Meta et IA simulés).
- Diagnostic (lot 66) : bouton « Tester La Connexion À Meta » (`GET /api/admin/messenger/diagnostic`) : le SERVEUR vérifie le jeton système (`debug_token` : validité, expiration, autorisations), l'accès à la Page (son jeton se déduit) et l'abonnement de la Page aux champs `messages` et `feed` ; AUCUN jeton n'est jamais renvoyé. Bouton « Abonner La Page » (`POST /api/admin/messenger/abonner` → `/{page}/subscribed_apps`). Jeton système créé SANS expiration (choix du propriétaire, 10/12/2026) : en cas de fuite, le révoquer dans Utilisateurs système puis en générer un nouveau.

## Parallélisation automatique des traitements (règle du propriétaire, 12/12/2026 : « parallélise automatiquement tous traitements/tâches qui le peuvent »)
- Tout traitement ou tâche dont les parties sont INDÉPENDANTES (lectures de base, comptages, appels à des services, calculs) est lancé EN PARALLÈLE dès sa conception : serveur Python = `asyncio.gather(...)` (avec `return_exceptions=True`
  quand une lecture qui échoue ne doit pas casser les autres) ; jamais une suite de `await` l'un après l'autre quand rien ne les lie. Même principe côté site (`Promise.all`) et en tâche de fond (`asyncio.create_task`).
- On ne parallélise PAS ce qui dépend d'un résultat précédent, ni des écritures qui doivent rester ordonnées (numérotation, solde, transaction) ; deux écritures sur la même fiche restent en série.
- Un code existant que l'on retouche et qui enchaîne des lectures indépendantes est parallélisé au passage. Modèles : `backend/consignes_stats.py` (6 lectures ensemble), `routes/liluvine_wa_autoreply.py` (contexte du compte + RAG métier, base de connaissances + mémoire Qdrant, lectures de consignes).
- Cette règle prolonge la règle 7 (chargement des pages et gros calculs) : elle vaut pour TOUTES les plateformes, existantes ou à venir.


## Vérifier un APK publié ailleurs (lot 83, propriétaire 19/12/2026 : « passer un APK existant sur le Play Store ou toute page de téléchargement pour vérification »)
- Administration → carte « Vérifier un APK publié ailleurs » (`frontend/src/components/AnalyseExterne.jsx`) ← `POST /api/admin/analyser-apk-externe` (`routes/admin.py`, administrateur seul) : le SERVEUR télécharge l'adresse directe d'un .apk, l'analyse (`apk.analyser` : autorisations, signature VÉRIFIÉE, empreinte) et applique `regles_qualite.evaluer`. Rien n'est enregistré ni publié.
- Le Play Store n'offre aucun téléchargement d'APK : une adresse `play.google.com` est refusée avec ce message ; il faut l'adresse directe du fichier (site de l'éditeur, miroir).
- SÉCURITÉ (`backend/analyse_externe.py`, pur et testé) : https seulement, adresses internes refusées (boucle locale, privées, lien-local, métadonnées), au plus 3 redirections REVÉRIFIÉES, taille plafonnée pendant la lecture, contenu doit commencer par « PK ». Limite : un changement de DNS entre le contrôle et le téléchargement n'est pas couvert (route réservée à l'administrateur). Tests : `tests/test_analyse_externe.py`.

## Contrôler une application avant de l'installer : fausses copies (lot 84, propriétaire 19/12/2026 : des fausses copies d'applications mobile money / bancaires vident les comptes au Burkina Faso)
- Constat : le Play Store ne permet aucun téléchargement d'APK par un serveur (et héberger la copie d'un tiers serait illégitime) ; le danger vient des COPIES reçues par WhatsApp / Facebook / SMS / sites miroirs. Une fausse copie peut imiter le nom et l'icône, jamais la clé de signature de l'éditeur.
- Page PUBLIQUE `/controler` (`pages/Controler.jsx`, utilisable sur téléphone seul) ← `POST /api/controler-lien` (`routes/verification.py`) : l'utilisateur colle le lien d'un .apk, le SERVEUR le télécharge (`analyse_externe.py` : https, adresses internes refusées, 100 Mo, redirections revérifiées), lit signature et droits, compare à la liste des applications OFFICIELLES et répond en mots simples : **authentique / FAUSSE COPIE / dangereuse / inconnue** (`officielles.verdict`, pur et testé). Un lien du Play Store répond « c'est la bonne version, le danger vient des copies » et montre la signature officielle connue. Rien n'est enregistré ; 8 contrôles par heure et par IP, 3 téléchargements simultanés.
- Liste des applications officielles : collection `officielles` (paquet unique, nom, éditeur, empreintes SHA-256), gérée par l'administrateur (carte « Applications officielles », `components/OfficiellesAdmin.jsx`, `/api/admin/officielles`). L'empreinte doit venir d'une source SÛRE (application installée depuis le Play Store, site de l'éditeur), jamais d'un fichier reçu par message. « Dangereuse » = inconnue + au moins 2 droits de vol (lire / intercepter les SMS, accessibilité, superposition, lecture des notifications, administrateur de l'appareil). Limite à redire : « inconnue » n'est pas « saine » (analyse statique, l'application n'est pas exécutée). Tests : `tests/test_officielles.py`.
- Reste (lots suivants) : application Android ShuyahStore = « Partager vers ShuyahStore » un APK déjà téléchargé, « Contrôler mes applications installées » (repérer une fausse copie installée) et lecture de la signature d'une application installée depuis le Play Store pour alimenter la liste officielle.
- Application Android 1.14 et contrôle sans fichier (lot 85, propriétaire 19/12/2026, étape 3) : (1) « PARTAGER vers ShuyahStore » : l'application s'inscrit pour « Partager » et « Ouvrir avec » un APK (WhatsApp, Fichiers, navigateur) ; `Installeur.analyserApkPartage` le recopie dans le cache, lit paquet, version, empreintes SHA-256 et droits SUR le téléphone, EFFACE la copie, puis la page `/controler?partage=1` envoie seulement ces renseignements (jamais le fichier) à `POST /api/controler-empreintes` (même verdict que le lien). Rien n'est installé.
  (2) « Contrôler mes applications installées » (page `/controler`, application seulement) : la liste PUBLIQUE `GET /api/officielles` est comparée SUR le téléphone (`signaturesInstallees`, `lib/controleInstallees.js`, test `node tests/controleInstallees.test.mjs`) : la liste des applications installées ne quitte jamais l'appareil ; une application officielle installée dont aucune signature n'est celle de l'éditeur = FAUSSE COPIE. Signature illisible : jamais conclue « fausse ».
  (3) Administration : dans l'application, « Lire mes applications » (`applicationsInstallees`) remplit paquet, nom et signature d'une application installée depuis le Play Store (source sûre). Tests : `backend/tests/test_officielles.py`. À essayer sur téléphone (partage réel, application installée).
- Import des signatures officielles depuis le site de l'éditeur (lot 86, propriétaire 19/12/2026 : « je ne veux pas installer d'applications pour alimenter la liste ») : Administration → Applications officielles → « Importer depuis le site de l'éditeur » : on saisit le site, le SERVEUR lit `https://<site>/.well-known/assetlinks.json` (`POST /api/admin/officielles/chercher-assetlinks`, mêmes protections réseau que l'analyse d'un lien, 512 Ko au plus, `analyse_externe.telecharger(..., attendu_zip=False)`), propose les applications Android déclarées (paquet + empreintes SHA-256), l'administrateur COCHE et nomme, puis « Importer » (même route d'enregistrement que la saisie à la main). Rien n'est enregistré avant l'import ; une application déjà enregistrée est signalée « sera remplacée ». Source SÛRE = le site officiel de l'éditeur ; limite : seuls les éditeurs qui publient ce fichier y figurent. Tests : `tests/test_officielles.py`.

## Couleurs des libellés et des valeurs (règle du propriétaire, 31/12/2026)
- Sur tout écran et page (web, WinForms, Android) : les TEXTES (libellés de champs, en-têtes de colonnes, intitulés) sont en BLEU NUIT (`#0A1E3D`)
  et en GRAS ; les VALEURS des données (listes, champs de saisie, cellules de tableau) sont en NOIR. Les couleurs qui signalent un état (montant,
  alerte, référence, ligne sélectionnée, onglet actif) restent. Mise en œuvre globale (feuille de style ou fonction unique) ; les écrans existants
  suivent lot par lot, tout écran créé ou retouché applique la règle.

## Installation bloquée sur « Patientez… » (application 1.15, propriétaire, 01/01/2027, vidéo de la tablette)
- La réponse d'Android à une installation arrive dans un récepteur (`ResultatInstallation`), jamais en relançant la fenêtre principale (`singleTask` détruisait la fenêtre de confirmation ou de code PIN posée au-dessus, sans aucune réponse).
- La fenêtre de confirmation est ouverte dans sa propre pile ; de retour dans ShuyahStore avec une installation en attente : « Rouvrir la fenêtre », « Patienter », « Annuler ». À essayer sur la tablette.

## Journal des mises à jour (application 1.16, site 70, propriétaire, 02/01/2027)
- « Réglages » → « Journal des mises à jour » : activer, partager, effacer. Chaque étape d'une installation (`JournalMaj.kt`) ; le fichier reste sur l'appareil, sans nom, numéro ni jeton. Toute nouvelle étape d'installation y est notée.

## Vérification Android après confirmation (application 1.17, journal du propriétaire, 02/01/2027)
- Après « Mettre à jour », Android vérifie (Play Protect) parfois plusieurs minutes ; chaque réouverture de la confirmation lançait une vérification de plus. « Rouvrir la fenêtre » n'est proposé qu'après 3 minutes ; `INSTALL_FAILED_VERIFICATION_FAILURE` est expliqué en français. Lire le journal avant de conclure à un blocage.

## Réglages réservés aux personnes connectées (site 71, propriétaire, 02/01/2027)
- Plus de lien « Réglages » hors connexion : verrou, notifications et journal des mises à jour sont dans « Mon Compte », après connexion.

## Déploiement du serveur à chaque version (site 72, propriétaire, capture du 02/01/2027 : « Version 69 » après la 71)
- À CHAQUE changement de VERSION dans `frontend/src/version.js`, écrire le même numéro dans `backend/deploiement.txt` (test `test_deploiement.py`) : sinon le serveur ne se redéploie pas et l'administration affiche l'ancienne version.
- Les cartes de chiffres de l'Administration sont cliquables et mènent à leur section.
