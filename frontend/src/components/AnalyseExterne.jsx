import { useState } from "react";
import { Link2, ShieldCheck } from "lucide-react";
import BanniereVerdict from "@/components/BanniereVerdict";
import BlocSignature, { Alertes, Autorisations } from "@/components/BlocSignature";
import { Patientez } from "@/components/Communs";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";
import { taille } from "@/lib/format";

// ANALYSE D'UN APK EXTERNE (lot 82) : l'administrateur colle l'adresse directe d'un fichier .apk publié ailleurs (site d'un éditeur, miroir) ;
// le SERVEUR le télécharge, lit ses autorisations, VÉRIFIE sa signature et applique les règles de qualité. Rien n'est enregistré ni publié.
// Le Play Store n'offre pas de téléchargement d'APK : l'adresse d'une page du Play Store est refusée avec une explication.
export default function AnalyseExterne() {
  const toast = useToast();
  const [url, setUrl] = useState("");
  const [rapport, setRapport] = useState(null);
  const [enCours, setEnCours] = useState(false);

  const analyser = async (e) => {
    e.preventDefault();
    setEnCours(true); setRapport(null);
    toast.info("Téléchargement et analyse de l'APK en cours…");
    try {
      const r = await apiClient.post("/admin/analyser-apk-externe", { url: url.trim() }, { timeout: 120000 });
      setRapport(r.data);
      toast.succes(`Analyse terminée : ${r.data.paquet} ${r.data.version_nom || ""}`);
    } catch (err) { toast.erreur(messageErreur(err)); } finally { setEnCours(false); }
  };

  return (
    <section className="card space-y-3 text-sm" data-testid="analyse-externe">
      <h2 className="flex items-center gap-2 text-base font-bold"><ShieldCheck className="h-5 w-5 text-primary" aria-hidden="true" />Vérifier un APK publié ailleurs</h2>
      <form onSubmit={analyser} className="flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1">
          <label className="label" htmlFor="url-externe">Adresse directe du fichier .apk (https)</label>
          <input id="url-externe" type="url" className="input w-full" placeholder="https://exemple.org/application.apk" value={url} onChange={(e) => setUrl(e.target.value)} required />
        </div>
        <button type="submit" className="btn-bleu" disabled={enCours || url.trim().length < 8}><Link2 className="h-4 w-4" aria-hidden="true" />Analyser</button>
      </form>
      <p className="text-xs text-gray-600">Le serveur télécharge le fichier, lit ses autorisations et vérifie sa signature ; rien n'est publié ni enregistré. Le Play Store ne permet pas de télécharger un APK : utilisez le site de l'éditeur ou un miroir.</p>
      {enCours && <Patientez texte="Patientez… téléchargement et analyse en cours" />}
      {rapport && (
        <div className="space-y-3" data-testid="rapport-externe">
          <BanniereVerdict resultat={rapport.verdict} />
          <p><b>{rapport.paquet}</b> · version {rapport.version_nom || "?"} (code {rapport.version_code}) · {taille(rapport.taille)} · Android {rapport.sdk_min ?? "?"} et plus (cible {rapport.sdk_cible ?? "?"})
            {rapport.deja_dans_shuyahstore ? " · déjà déposé dans ShuyahStore" : ""}</p>
          <BlocSignature version={rapport} app={null} compact />
          <Alertes liste={rapport.constats} titre="Constats des règles de ShuyahStore" />
          <div><p className="mb-1 font-semibold">Autorisations demandées ({rapport.autorisations.length}, dont {rapport.sensibles.length} sensibles)</p><Autorisations liste={rapport.autorisations} /></div>
        </div>
      )}
    </section>
  );
}
