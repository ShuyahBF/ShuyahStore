import { useCallback, useEffect, useState } from "react";
import { Download, MessageCircle, RefreshCw, Trash2, UserPlus } from "lucide-react";
import { ThTri } from "@/components/Communs";
import Modal from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";
import { dateHeure, nombre } from "@/lib/format";
import { useTri } from "@/lib/tri";

// ADMINISTRATION — PERSONNES INTÉRESSÉES (formulaire /interesse et /en/interested du site).
// Table triable, filtre par état (liste déroulante), changement d'état par ligne, suppression avec confirmation, export CSV.

const ETATS = { nouveau: "Nouveau", contacte: "Contacté", installe: "A installé", sans_suite: "Sans suite" };
const INTERETS = { installer: "Installer ShuyahStore", publier: "Publier son application", partenaire: "Devenir partenaire" };
const COULEUR_ETAT = { nouveau: "bg-orange-100 text-orange-900", contacte: "bg-blue-100 text-blue-900", installe: "bg-emerald-100 text-emerald-900", sans_suite: "bg-gray-200 text-gray-800" };
const COLONNES = { cree_le: { type: "date" }, prenom: { type: "texte" }, whatsapp: { type: "texte" }, pays: { type: "texte" }, interet: { type: "texte" },
  langue: { type: "texte" }, source: { type: "texte" }, etat: { type: "texte" } };

export default function Interesses({ surChangement }) {
  const toast = useToast();
  const [donnees, setDonnees] = useState(null);                   // { interesses, total, par_etat, par_interet, par_source }
  const [filtre, setFiltre] = useState("");                        // état affiché (vide = tous)
  const [aSupprimer, setASupprimer] = useState(null);              // fiche dont on confirme la suppression (fenêtre)
  const [occupe, setOccupe] = useState(false);
  const tri = useTri(donnees?.interesses, COLONNES);

  const charger = useCallback(async (annonce = false) => {
    if (annonce) toast.info("Actualisation des personnes intéressées en cours…");
    try {
      const { data } = await apiClient.get("/admin/interesses", { params: { etat: filtre } });
      setDonnees(data);
      if (annonce) toast.succes(`Relu : ${data.interesses.length} personne(s)`);
    } catch (err) { toast.erreur(messageErreur(err, "Lecture des personnes intéressées impossible")); }
  }, [filtre, toast]);
  useEffect(() => { charger(); }, [charger]);

  // Changement d'état d'une fiche (Nouveau → Contacté → A installé / Sans suite)
  const changerEtat = async (fiche, etat) => {
    toast.info("Changement d'état en cours…");
    try {
      await apiClient.post(`/admin/interesses/${fiche.id}/etat`, { etat });
      toast.succes(`${fiche.prenom} : ${ETATS[etat]}`);
      await charger(); surChangement?.();                          // la pastille du menu se met à jour
    } catch (err) { toast.erreur(messageErreur(err, "Changement impossible")); }
  };

  const supprimer = async () => {
    setOccupe(true); toast.info("Suppression en cours…");
    try {
      await apiClient.delete(`/admin/interesses/${aSupprimer.id}`);
      toast.succes("Fiche supprimée définitivement"); setASupprimer(null);
      await charger(); surChangement?.();
    } catch (err) { toast.erreur(messageErreur(err, "Suppression impossible")); } finally { setOccupe(false); }
  };

  // Export : le fichier est demandé avec la session (cookie), puis enregistré par le navigateur
  const exporter = async () => {
    toast.info("Préparation du fichier CSV en cours…");
    try {
      const { data } = await apiClient.get("/admin/interesses/export.csv", { responseType: "blob" });
      const lien = document.createElement("a");
      lien.href = URL.createObjectURL(data); lien.download = "personnes-interessees.csv"; lien.click();
      setTimeout(() => URL.revokeObjectURL(lien.href), 5000);
      toast.succes("Fichier CSV téléchargé");
    } catch (err) { toast.erreur(messageErreur(err, "Export impossible")); }
  };

  const pe = donnees?.par_etat || {};
  return (
    <section className="space-y-2" data-testid="interesses">
      <h2 className="flex items-center gap-2 text-lg font-bold"><UserPlus className="h-5 w-5 text-ocre" aria-hidden="true" />Personnes intéressées
        <span className="text-sm font-normal text-gray-600">(formulaire <a className="underline" href="/interesse" target="_blank" rel="noopener noreferrer">/interesse</a> · <a className="underline" href="/en/interested" target="_blank" rel="noopener noreferrer">/en/interested</a>)</span></h2>
      {/* Chiffres par état : le total des fiches, et combien restent à contacter */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        {[["Total", donnees?.total], ...Object.entries(ETATS).map(([cle, libelle]) => [libelle, pe[cle] || 0])].map(([libelle, n]) => (
          <div key={libelle} className="card py-3"><p className="text-xs font-semibold uppercase tracking-wider text-gray-600">{libelle}</p><p className="font-display text-2xl font-bold tabular-nums text-primary">{nombre(n || 0)}</p></div>))}
      </div>
      {donnees?.par_source && Object.keys(donnees.par_source).length > 0 && (
        <p className="text-sm text-gray-700">Sources : {Object.entries(donnees.par_source).sort((a, b) => b[1] - a[1]).map(([s, n]) => `${s} (${n})`).join(" · ")}</p>)}
      <div className="flex flex-wrap items-end gap-2">
        <div><label className="label" htmlFor="int-filtre">État affiché</label>
          <select id="int-filtre" className="input" value={filtre} onChange={(e) => setFiltre(e.target.value)}>
            <option value="">Tous</option>{Object.entries(ETATS).map(([cle, libelle]) => <option key={cle} value={cle}>{libelle}</option>)}
          </select></div>
        <button type="button" className="btn-outline" onClick={() => charger(true)}><RefreshCw className="h-4 w-4" aria-hidden="true" />Actualiser</button>
        <button type="button" className="btn-bleu" onClick={exporter}><Download className="h-4 w-4" aria-hidden="true" />Exporter En CSV</button>
      </div>
      {!donnees ? <p className="card text-sm text-gray-600">Chargement…</p> : !donnees.interesses.length ? <p className="card text-sm text-gray-600">Aucune personne intéressée pour le moment.</p> : (
        <div className="card overflow-x-auto p-0 sm:p-0">
          <table className="table">
            <thead><tr><ThTri cle="cree_le" {...tri}>Inscrit le</ThTri><ThTri cle="prenom" {...tri}>Prénom</ThTri><ThTri cle="whatsapp" {...tri}>WhatsApp</ThTri>
              <ThTri cle="pays" {...tri}>Pays / ville</ThTri><ThTri cle="interet" {...tri}>Intérêt</ThTri><ThTri cle="langue" {...tri}>Langue</ThTri>
              <ThTri cle="source" {...tri}>Source</ThTri><ThTri cle="etat" {...tri}>État</ThTri><th>Actions</th></tr></thead>
            <tbody>{tri.triees.map((p) => (
              <tr key={p.id}>
                <td className="tabular-nums">{dateHeure(p.cree_le)}</td>
                <td className="font-semibold">{p.prenom}</td>
                <td className="tabular-nums">{p.whatsapp}{p.bienvenue && <span className={`ml-1 text-xs ${p.bienvenue.ok ? "text-emerald-700" : "text-red-700"}`} title={p.bienvenue.ok ? "Message de bienvenue remis à Liluvine" : `Bienvenue non envoyée : ${p.bienvenue.erreur || ""}`}>{p.bienvenue.ok ? "✓" : "⚠"}</span>}</td>
                <td>{p.pays}{p.ville ? <span className="block text-xs text-gray-600">{p.ville}</span> : null}</td>
                <td>{INTERETS[p.interet] || p.interet}</td>
                <td>{(p.langue || "").toUpperCase()}</td>
                <td className="text-xs">{p.source}</td>
                <td><span className={`badge ${COULEUR_ETAT[p.etat] || ""}`}>{ETATS[p.etat] || p.etat}</span></td>
                <td>
                  <div className="flex flex-wrap items-center gap-1">
                    <label className="sr-only" htmlFor={`etat-${p.id}`}>Changer l'état de {p.prenom}</label>
                    <select id={`etat-${p.id}`} className="input w-auto py-1 text-sm" value={p.etat} onChange={(e) => changerEtat(p, e.target.value)}>
                      {Object.entries(ETATS).map(([cle, libelle]) => <option key={cle} value={cle}>{libelle}</option>)}
                    </select>
                    <a className="btn-vert btn-sm" href={`https://wa.me/${p.whatsapp.replace(/\D/g, "")}`} target="_blank" rel="noopener noreferrer" title={`Écrire à ${p.prenom} sur WhatsApp`}><MessageCircle className="h-4 w-4" aria-hidden="true" />Écrire</a>
                    <button type="button" className="btn-danger btn-sm" onClick={() => setASupprimer(p)}><Trash2 className="h-4 w-4" aria-hidden="true" />Supprimer</button>
                  </div>
                </td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
      <Modal ouvert={!!aSupprimer} titre="Supprimer cette fiche ?" onFermer={() => setASupprimer(null)}>
        <p className="text-sm">La fiche de <b>{aSupprimer?.prenom}</b> ({aSupprimer?.whatsapp}) sera supprimée <b>définitivement</b>. À faire par exemple si la personne le demande.</p>
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <button type="button" className="btn-outline" onClick={() => setASupprimer(null)}>Annuler</button>
          <button type="button" className="btn-danger" disabled={occupe} onClick={supprimer}><Trash2 className="h-4 w-4" aria-hidden="true" />Supprimer Définitivement</button>
        </div>
      </Modal>
    </section>
  );
}
