import { useState } from "react";
import { Link2, ShieldCheck } from "lucide-react";
import BanniereVerdict from "@/components/BanniereVerdict";
import { Patientez } from "@/components/Communs";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";
import { taille } from "@/lib/format";

// CONTRÔLER UNE APPLICATION AVANT DE L'INSTALLER (lot 84, propriétaire 19/12/2026) : page PUBLIQUE, utilisable sur un simple téléphone.
// On colle le lien d'un fichier .apk reçu (WhatsApp, Facebook, SMS, site miroir) : le SERVEUR le télécharge, lit sa signature et ses droits et
// le compare à la liste des applications officielles ; la réponse est écrite en mots simples. Rien n'est installé ni enregistré.
export default function Controler() {
  const toast = useToast();
  const [url, setUrl] = useState("");
  const [resultat, setResultat] = useState(null);
  const [enCours, setEnCours] = useState(false);

  const controler = async (e) => {
    e.preventDefault();
    setEnCours(true); setResultat(null);
    toast.info("Contrôle en cours : téléchargement et analyse du fichier…");
    try {
      const r = await apiClient.post("/controler-lien", { url: url.trim() }, { timeout: 120000 });
      setResultat(r.data);
      toast.succes("Contrôle terminé");
    } catch (err) { toast.erreur(messageErreur(err)); } finally { setEnCours(false); }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <header>
        <h1 className="flex items-center gap-2 font-display text-2xl font-bold"><ShieldCheck className="h-7 w-7 text-primary" aria-hidden="true" />Contrôler une application avant de l'installer</h1>
        <p className="mt-1 text-sm text-gray-700">Des fausses copies d'applications mobile money et de banque circulent par WhatsApp, Facebook et SMS : elles vident les comptes. Collez ici le lien du fichier .apk que l'on vous a envoyé : nous vérifions qu'il est bien signé par l'éditeur officiel.</p>
      </header>
      <form onSubmit={controler} className="card space-y-3">
        <div>
          <label className="label" htmlFor="lien-apk">Lien du fichier .apk (ou page du Play Store)</label>
          <input id="lien-apk" type="url" className="input w-full" placeholder="https://…" value={url} onChange={(e) => setUrl(e.target.value)} required />
        </div>
        <button type="submit" className="btn-bleu" disabled={enCours || url.trim().length < 8}><Link2 className="h-4 w-4" aria-hidden="true" />Contrôler ce lien</button>
        <p className="text-xs text-gray-600">Rien n'est installé ni enregistré. 8 contrôles par heure au plus. Un fichier déjà téléchargé ? Partagez-le plutôt depuis l'application ShuyahStore (bientôt).</p>
      </form>
      {enCours && <Patientez texte="Patientez… téléchargement et analyse en cours" />}
      {resultat && (
        <div className="space-y-3" data-testid="resultat-controle">
          <BanniereVerdict resultat={resultat} />
          {resultat.type === "apk" && (
            <dl className="card space-y-2 text-xs">
              <div><dt className="font-semibold text-gray-600">Application</dt><dd>{resultat.paquet} · version {resultat.version_nom || "?"} · {taille(resultat.taille)}</dd></div>
              <div><dt className="font-semibold text-gray-600">Signature de ce fichier (SHA-256)</dt><dd className="break-all font-mono">{resultat.certificats_sha256.join(" · ")}</dd></div>
              {resultat.officielle && <div><dt className="font-semibold text-gray-600">Signature officielle connue de {resultat.officielle.nom}</dt><dd className="break-all font-mono">{resultat.officielle.certificats_sha256.join(" · ")}</dd></div>}
              {resultat.sensibles?.length > 0 && <div><dt className="font-semibold text-gray-600">Droits sensibles demandés</dt><dd>{resultat.sensibles.join(" ; ")}</dd></div>}
            </dl>
          )}
          {resultat.type === "play_store" && resultat.officielle && (
            <dl className="card text-xs"><dt className="font-semibold text-gray-600">Signature officielle de {resultat.officielle.nom} (SHA-256)</dt><dd className="break-all font-mono">{resultat.officielle.certificats_sha256.join(" · ")}</dd></dl>
          )}
        </div>
      )}
    </div>
  );
}
