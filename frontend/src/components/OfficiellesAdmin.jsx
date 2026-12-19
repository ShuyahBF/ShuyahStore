import { useCallback, useEffect, useState } from "react";
import { BadgeCheck, Plus, RefreshCw, Trash2 } from "lucide-react";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";
import { applicationsInstallees, dansApplication } from "@/lib/pontAndroid";

// APPLICATIONS OFFICIELLES (lot 84) : paquet + signature authentique de l'éditeur. C'est ce qui permet de reconnaître une FAUSSE COPIE.
// L'empreinte doit venir d'une source SÛRE : application installée depuis le Play Store, ou site de l'éditeur. Jamais d'un fichier reçu par message.
export default function OfficiellesAdmin() {
  const toast = useToast();
  const [liste, setListe] = useState(null);
  const [form, setForm] = useState({ paquet: "", nom: "", editeur: "", empreintes: "" });
  const [occupe, setOccupe] = useState(false);

  const charger = useCallback(async (annonce = false) => {
    if (annonce) toast.info("Relecture des applications officielles en cours…");
    try { const r = await apiClient.get("/admin/officielles"); setListe(r.data.officielles); if (annonce) toast.succes(`${r.data.officielles.length} application(s) officielle(s)`); }
    catch (err) { toast.erreur(messageErreur(err)); }
  }, [toast]);
  useEffect(() => { charger(); }, [charger]);

  // Dans l'application Android : choisir une application INSTALLÉE (idéalement depuis le Play Store) pour en lire la signature : source sûre, rien à recopier.
  const [installees, setInstallees] = useState(null);
  const lireInstallees = () => {
    const l = applicationsInstallees();
    setInstallees(l); toast.succes(`${l.length} application(s) lue(s) sur ce téléphone`);
  };
  const choisirInstallee = (paquet) => {
    const a = (installees || []).find((x) => x.paquet === paquet);
    if (a) setForm({ paquet: a.paquet, nom: a.nom, editeur: form.editeur, empreintes: a.certificats_sha256.join(" ") });
  };

  const ajouter = async (e) => {
    e.preventDefault(); setOccupe(true);
    try {
      await apiClient.post("/admin/officielles", { paquet: form.paquet.trim(), nom: form.nom.trim(), editeur: form.editeur.trim(), certificats_sha256: form.empreintes.split(/[\s,;]+/).filter(Boolean) });
      toast.succes("Application officielle enregistrée"); setForm({ paquet: "", nom: "", editeur: "", empreintes: "" }); charger();
    } catch (err) { toast.erreur(messageErreur(err)); } finally { setOccupe(false); }
  };
  const retirer = async (p) => {
    if (!window.confirm(`Retirer « ${p.nom} » de la liste officielle ? Ses copies ne seront plus reconnues.`)) return;
    try { await apiClient.delete(`/admin/officielles/${encodeURIComponent(p.paquet)}`); toast.succes("Retirée de la liste"); charger(); } catch (err) { toast.erreur(messageErreur(err)); }
  };

  return (
    <section className="card space-y-3 text-sm" data-testid="officielles">
      <div className="flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-base font-bold"><BadgeCheck className="h-5 w-5 text-primary" aria-hidden="true" />Applications officielles (signatures authentiques)</h2>
        <button type="button" className="btn-outline btn-sm" onClick={() => charger(true)}><RefreshCw className="h-4 w-4" aria-hidden="true" />Actualiser</button>
      </div>
      <p className="text-xs text-gray-600">Pour chaque application sensible (mobile money, banque), la signature SHA-256 authentique : un fichier de même nom mais signé autrement est annoncé « FAUSSE COPIE ». Source sûre uniquement : application installée depuis le Play Store, site de l'éditeur.</p>
      {dansApplication() && (
        <div className="rounded-lg border bg-gray-50 p-2 text-xs">
          <p className="mb-1">Sur ce téléphone : lisez la signature d'une application installée depuis le Play Store (source sûre).</p>
          {installees === null
            ? <button type="button" className="btn-outline btn-sm" onClick={lireInstallees}><RefreshCw className="h-4 w-4" aria-hidden="true" />Lire mes applications</button>
            : <select className="input w-full" defaultValue="" onChange={(e) => choisirInstallee(e.target.value)} aria-label="Application installée"><option value="">— Choisir une application installée —</option>{installees.map((a) => <option key={a.paquet} value={a.paquet}>{a.nom} ({a.paquet})</option>)}</select>}
        </div>
      )}
      <form onSubmit={ajouter} className="grid gap-2 sm:grid-cols-2">
        <div><label className="label" htmlFor="of-paquet">Nom de paquet *</label><input id="of-paquet" className="input w-full" placeholder="com.orange.myorange.ocm" value={form.paquet} onChange={(e) => setForm({ ...form, paquet: e.target.value })} required /></div>
        <div><label className="label" htmlFor="of-nom">Nom de l'application *</label><input id="of-nom" className="input w-full" placeholder="Orange Max it" value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></div>
        <div><label className="label" htmlFor="of-editeur">Éditeur</label><input id="of-editeur" className="input w-full" placeholder="Orange" value={form.editeur} onChange={(e) => setForm({ ...form, editeur: e.target.value })} /></div>
        <div><label className="label" htmlFor="of-emp">Empreinte(s) SHA-256 du certificat *</label><input id="of-emp" className="input w-full font-mono" placeholder="64 caractères hexadécimaux" value={form.empreintes} onChange={(e) => setForm({ ...form, empreintes: e.target.value })} required /></div>
        <div className="sm:col-span-2"><button type="submit" className="btn-bleu" disabled={occupe}><Plus className="h-4 w-4" aria-hidden="true" />Enregistrer</button></div>
      </form>
      {liste === null ? <p className="text-gray-600">Chargement…</p> : liste.length === 0 ? <p className="text-gray-600">Aucune application officielle enregistrée.</p> : (
        <ul className="divide-y rounded-lg border">
          {liste.map((o) => (
            <li key={o.paquet} className="flex items-start justify-between gap-2 p-2">
              <div className="min-w-0"><p className="font-semibold">{o.nom} <span className="font-normal text-gray-600">· {o.editeur}</span></p><p className="break-all text-xs text-gray-600">{o.paquet}</p><p className="break-all font-mono text-xs">{o.certificats_sha256.join(" · ")}</p></div>
              <button type="button" className="rounded p-2 text-red-700 hover:bg-red-50" onClick={() => retirer(o)} title="Retirer de la liste" aria-label={`Retirer ${o.nom}`}><Trash2 className="h-4 w-4" /></button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
