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
