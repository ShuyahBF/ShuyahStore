// Comparaison, SUR LE TÉLÉPHONE, des applications installées avec la liste officielle (lot 85). Fonction pure : aucun accès au téléphone ni au réseau.
//
// `officielles` : [{ paquet, nom, editeur, certificats_sha256 }] (liste publique du serveur)
// `installees`  : { paquet: [empreintes] } rendu par le téléphone pour les paquets de la liste qui sont installés
// Rend { fausses, authentiques, illisibles } : une FAUSSE COPIE est une application officielle installée dont AUCUNE signature n'est celle de l'éditeur.
export function comparerInstallees(officielles, installees) {
  const fausses = [], authentiques = [], illisibles = [];
  for (const o of officielles || []) {
    const lues = installees?.[o.paquet];
    if (!lues) continue;                                   // pas installée ici : rien à dire
    if (lues.length === 0) { illisibles.push(o); continue; }  // installée mais signature illisible : on ne conclut pas
    const bonnes = new Set((o.certificats_sha256 || []).map((e) => e.toLowerCase()));
    (lues.some((e) => bonnes.has(String(e).toLowerCase())) ? authentiques : fausses).push({ ...o, lues });
  }
  return { fausses, authentiques, illisibles };
}
