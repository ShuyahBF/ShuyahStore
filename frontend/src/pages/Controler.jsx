import { useCallback, useEffect, useState } from "react";
import { Link2, RefreshCw, ShieldCheck, Smartphone } from "lucide-react";
import BanniereVerdict from "@/components/BanniereVerdict";
import { Patientez } from "@/components/Communs";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";
import { taille } from "@/lib/format";
import { apkPartage, dansApplication, signaturesInstallees } from "@/lib/pontAndroid";
import { comparerInstallees } from "@/lib/controleInstallees";

// CONTRÔLER UNE APPLICATION AVANT DE L'INSTALLER (lot 84, propriétaire 19/12/2026) : page PUBLIQUE, utilisable sur un simple téléphone.
// On colle le lien d'un fichier .apk reçu (WhatsApp, Facebook, SMS, site miroir) : le SERVEUR le télécharge, lit sa signature et ses droits et
// le compare à la liste des applications officielles ; la réponse est écrite en mots simples. Rien n'est installé ni enregistré.
export default function Controler() {
  const toast = useToast();
  const [url, setUrl] = useState("");
  const [resultat, setResultat] = useState(null);
  const [enCours, setEnCours] = useState(false);
  const [installees, setInstallees] = useState(null);     // résultat du contrôle des applications installées (application Android seulement)
  const appli = dansApplication();

  // LOT 85 : un APK PARTAGÉ vers l'application ShuyahStore (WhatsApp, Fichiers, navigateur…) est lu SUR le téléphone (signature, droits) ;
  // seuls ces renseignements (jamais le fichier) sont envoyés au serveur, qui répond par le même verdict que pour un lien.
  const lirePartage = useCallback(async () => {
    const lu = apkPartage();
    if (!lu || lu.encours) return;
    setEnCours(true); setResultat(null);
    toast.info("Contrôle du fichier partagé en cours…");
    try {
      if (lu.erreur) throw new Error(lu.erreur);
      const r = await apiClient.post("/controler-empreintes", { paquet: lu.paquet, certificats_sha256: lu.certificats_sha256, autorisations: lu.autorisations, version_nom: lu.version_nom });
      setResultat(r.data); toast.succes("Contrôle terminé");
    } catch (err) { toast.erreur(err?.response ? messageErreur(err) : err.message); } finally { setEnCours(false); }
  }, [toast]);
  useEffect(() => {
    if (!appli) return undefined;
    lirePartage();
    window.addEventListener("apk-partage", lirePartage);          // le téléphone prévient quand la lecture du fichier partagé est terminée
    return () => window.removeEventListener("apk-partage", lirePartage);
  }, [appli, lirePartage]);

  // LOT 85 : contrôle des applications INSTALLÉES. La liste officielle (publique) vient du serveur ; la comparaison est faite ICI, sur le téléphone :
  // la liste des applications installées ne quitte jamais l'appareil.
  const controlerInstallees = async () => {
    setEnCours(true); setInstallees(null);
    toast.info("Contrôle de vos applications installées en cours…");
    try {
      const { data } = await apiClient.get("/officielles");
      const lues = signaturesInstallees(data.officielles.map((o) => o.paquet));
      const r = comparerInstallees(data.officielles, lues);
      setInstallees(r);
      toast[r.fausses.length ? "erreur" : "succes"](r.fausses.length ? `${r.fausses.length} fausse(s) copie(s) trouvée(s)` : `Aucune fausse copie parmi les ${data.officielles.length} application(s) officielle(s) connues`);
    } catch (err) { toast.erreur(messageErreur(err)); } finally { setEnCours(false); }
  };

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
        <p className="text-xs text-gray-600">Rien n'est installé ni enregistré. 8 contrôles par heure au plus. Un fichier déjà téléchargé ? Dans l'application ShuyahStore pour Android, partagez-le (« Partager » → ShuyahStore) : il est lu sur votre téléphone, sans rien envoyer.</p>
      </form>
      {appli && (
        <section className="card space-y-3" data-testid="controle-installees">
          <h2 className="flex items-center gap-2 text-base font-bold"><Smartphone className="h-5 w-5 text-primary" aria-hidden="true" />Contrôler mes applications installées</h2>
          <p className="text-sm text-gray-700">Vérifie, sur ce téléphone, si une application mobile money ou bancaire installée est une fausse copie. La liste de vos applications reste sur le téléphone : elle n'est jamais envoyée.</p>
          <button type="button" className="btn-bleu" onClick={controlerInstallees} disabled={enCours}><RefreshCw className="h-4 w-4" aria-hidden="true" />Contrôler mes applications</button>
          {installees && (
            <div className="space-y-2 text-sm" data-testid="resultat-installees">
              {installees.fausses.map((a) => (
                <div key={a.paquet} className="rounded-xl border-2 border-red-400 bg-red-50 p-3 text-red-900" role="alert">
                  <p className="font-bold">FAUSSE COPIE installée : {a.nom}</p>
                  <p>Cette application ({a.paquet}) n'est pas signée par l'éditeur officiel. Désinstallez-la, puis installez la vraie depuis le Play Store. Si vous l'avez utilisée, prévenez votre opérateur ou votre banque et changez vos codes.</p>
                </div>
              ))}
              {installees.authentiques.map((a) => <p key={a.paquet} className="rounded-lg border border-emerald-300 bg-emerald-50 p-2 text-emerald-900">✔ {a.nom} : signature authentique.</p>)}
              {installees.illisibles.map((a) => <p key={a.paquet} className="rounded-lg border border-amber-300 bg-amber-50 p-2 text-amber-900">? {a.nom} : signature illisible sur ce téléphone, rien ne peut être affirmé.</p>)}
              {installees.fausses.length + installees.authentiques.length + installees.illisibles.length === 0 && <p className="text-gray-700">Aucune application de la liste officielle n'est installée sur ce téléphone.</p>}
            </div>
          )}
        </section>
      )}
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
