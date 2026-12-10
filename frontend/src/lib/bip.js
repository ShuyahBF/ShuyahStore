// BIP D'ALERTE DE L'ADMINISTRATEUR (propriétaire, 10/12/2026 : « émettre un beep lors de l'arrivée de messages d'alerte, peu importe la page »).
// Le son est fabriqué par le navigateur (Web Audio) : aucun fichier à télécharger.
// Règle des navigateurs : un son n'est autorisé qu'APRÈS un premier geste de l'utilisateur sur la page (clic, touche) ;
// armerSon() attend ce premier geste pour préparer le son, sans rien jouer.

let contexte = null;

/** Prépare le son au premier clic / première touche (obligatoire pour que le navigateur accepte de jouer un son ensuite). */
export function armerSon() {
  if (typeof window === "undefined") return;
  const armer = () => {
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!contexte && Ctx) contexte = new Ctx();
      if (contexte?.state === "suspended") contexte.resume();
    } catch { /* son indisponible : on continue sans bip */ }
  };
  window.addEventListener("pointerdown", armer, { once: true });
  window.addEventListener("keydown", armer, { once: true });
}

/** Joue deux notes courtes (« bip-bip »). Ne fait rien si le son n'a pas encore été autorisé par un geste. */
export function bip() {
  try {
    if (!contexte || contexte.state !== "running") return false;
    const debut = contexte.currentTime;
    [[880, 0], [1175, 0.18]].forEach(([frequence, decalage]) => {
      const oscillateur = contexte.createOscillator();
      const volume = contexte.createGain();
      oscillateur.type = "sine";
      oscillateur.frequency.value = frequence;
      // Attaque et extinction douces : pas de « clic » désagréable
      volume.gain.setValueAtTime(0.0001, debut + decalage);
      volume.gain.exponentialRampToValueAtTime(0.25, debut + decalage + 0.02);
      volume.gain.exponentialRampToValueAtTime(0.0001, debut + decalage + 0.15);
      oscillateur.connect(volume).connect(contexte.destination);
      oscillateur.start(debut + decalage);
      oscillateur.stop(debut + decalage + 0.16);
    });
    return true;
  } catch { return false; }
}

/** Faut-il sonner ? Oui seulement si un compteur a AUGMENTÉ depuis la lecture précédente (pas au premier chargement, pas quand il baisse). */
export function doitSonner(avant, apres) {
  if (!avant) return false;                       // première lecture : on ne connaît pas encore l'état précédent
  return Object.keys(apres).some((cle) => (apres[cle] || 0) > (avant[cle] || 0));
}

// ── NOTIFICATION DU SYSTÈME (propriétaire, 10/12/2026 : « s'il travaille sur Claude par exemple ? ») ──
// Le bip s'entend même quand l'onglet est en arrière-plan, mais ne dit pas QUOI regarder.
// La notification de Windows / Android (bandeau dans le coin de l'écran) apparaît par-dessus les autres applications.
// Le navigateur exige une autorisation, demandée une seule fois au premier clic de l'administrateur.

/** Demande l'autorisation d'afficher des notifications, au premier clic (les navigateurs refusent une demande sans geste). */
export function armerNotifications() {
  if (typeof window === "undefined" || !("Notification" in window)) return;   // navigateur sans notifications
  if (Notification.permission !== "default") return;                           // déjà accepté ou refusé : on ne redemande pas
  const demander = () => { try { Notification.requestPermission(); } catch { /* ignoré */ } };
  window.addEventListener("pointerdown", demander, { once: true });
}

/** Affiche une notification du système SEULEMENT si l'onglet n'est pas regardé (sinon le message à l'écran suffit). */
export function notifier(titre, corps) {
  try {
    if (typeof window === "undefined" || !("Notification" in window)) return false;
    if (Notification.permission !== "granted" || document.visibilityState === "visible") return false;
    // tag : une nouvelle alerte REMPLACE la précédente au lieu d'empiler les bandeaux
    const n = new Notification(titre, { body: corps, tag: "shuyahstore-admin", renotify: true });
    n.onclick = () => { window.focus(); n.close(); };                          // clic : retour sur l'onglet ShuyahStore
    return true;
  } catch { return false; }
}

/** Titre de l'onglet avec le nombre d'éléments à traiter, ex. « (2) ShuyahStore » : visible dans la barre des onglets. */
export function titreAvecCompteur(titre, nombre) {
  const sansCompteur = String(titre || "").replace(/^\(\d+\)\s*/, "");          // retire un ancien « (n) »
  return nombre > 0 ? `(${nombre}) ${sansCompteur}` : sansCompteur;
}
