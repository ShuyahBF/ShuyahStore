// Journal des mises à jour (application Android 1.16) : activation, partage et effacement. Le fichier reste sur l'appareil.
import { useState } from "react";
import { FileText, Share2, Trash2 } from "lucide-react";
import { useToast } from "@/components/Toast";
import { definirJournalMaj, effacerJournalMaj, journalMaj, partagerJournalMaj } from "@/lib/pontAndroid";

export default function JournalMises() {
  const toast = useToast();
  const [etat, setEtat] = useState(journalMaj);
  if (!etat) return null;                                   // site dans un navigateur, ou application plus ancienne
  const relire = () => setTimeout(() => setEtat(journalMaj()), 300);
  const basculer = () => {
    definirJournalMaj(!etat.actif);
    toast.succes(etat.actif ? "Journal désactivé" : "Journal activé : refaites la mise à jour qui échoue, puis partagez");
    relire();
  };
  return (
    <section className="card space-y-3" data-testid="bloc-journal-maj">
      <h2 className="text-lg font-bold">Journal des mises à jour</h2>
      <p className="text-sm text-gray-700">Note chaque étape des installations sur cet appareil, pour comprendre un échec. Aucun nom, numéro ni mot de passe ; rien n'est envoyé sans votre partage.</p>
      <p className="text-sm font-semibold">{etat.actif ? "🟢 Activé" : "⚪ Désactivé"} · {etat.lignes} ligne{etat.lignes > 1 ? "s" : ""}</p>
      <div className="flex flex-wrap gap-2">
        <button type="button" className={etat.actif ? "btn-outline" : "btn-vert"} onClick={basculer}><FileText className="h-4 w-4" aria-hidden="true" />{etat.actif ? "Désactiver" : "Activer le journal"}</button>
        <button type="button" className="btn-primary" disabled={!etat.lignes}
                onClick={() => { if (!partagerJournalMaj()) toast.erreur("Journal vide"); relire(); }}><Share2 className="h-4 w-4" aria-hidden="true" />Partager le journal</button>
        <button type="button" className="btn-outline border-red-300 text-red-800" disabled={!etat.lignes}
                onClick={() => { effacerJournalMaj(); toast.succes("Journal effacé"); relire(); }}><Trash2 className="h-4 w-4" aria-hidden="true" />Effacer</button>
      </div>
    </section>
  );
}
