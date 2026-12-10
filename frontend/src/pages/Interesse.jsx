import { useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { CheckCircle2, Download, Globe, MessageCircle, MessageCircleMore, Send, ShieldCheck } from "lucide-react";
import { MESSENGER } from "@/lib/adresses";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";

// PERSONNES INTÉRESSÉES (propriétaire, 10/12/2026) : formulaire public, en français (/interesse) ou en anglais (/en/interested).
// But : recueillir de VRAIS prospects hors de Facebook. La source (« facebook », « whatsapp »…) est lue dans l'adresse : ?src=… ou ?utm_source=…
// Le serveur (routes/interesses.py) refait TOUS les contrôles ; ceux d'ici servent seulement à aider la saisie.

// Liste finie → liste déroulante (règle du propriétaire). Code pays = indicatif WhatsApp proposé dans le champ numéro.
const PAYS = [
  ["Burkina Faso", "226"], ["Côte d'Ivoire", "225"], ["Mali", "223"], ["Niger", "227"], ["Sénégal", "221"], ["Togo", "228"], ["Bénin", "229"],
  ["Guinée", "224"], ["Cameroun", "237"], ["Gabon", "241"], ["Congo", "242"], ["RD Congo", "243"], ["Tchad", "235"], ["Mauritanie", "222"],
  ["Ghana", "233"], ["Nigeria", "234"], ["Kenya", "254"], ["Rwanda", "250"], ["Maroc", "212"], ["Tunisie", "216"], ["Algérie", "213"],
  ["France", "33"], ["Belgique", "32"], ["Canada", "1"], ["États-Unis", "1"],
];

// Tous les textes de la page dans les deux langues
const T = {
  fr: {
    titre: "Je suis intéressé(e) par ShuyahStore", intro: "Laissez votre prénom et votre numéro WhatsApp : Liluvine vous envoie le lien d'installation et répond à vos questions. Aucun compte à créer.",
    prenom: "Prénom", prenomEx: "Awa", whatsapp: "Numéro WhatsApp", whatsappAide: "Avec l'indicatif du pays, ex. +226 70 12 34 56",
    pays: "Pays", choisir: "Choisir…", autre: "Autre pays", autrePays: "Nom du pays", ville: "Ville (facultatif)", villeEx: "Ouagadougou",
    interet: "Je veux…", interets: { installer: "Installer ShuyahStore sur mon téléphone", publier: "Publier mon application", partenaire: "Devenir partenaire" },
    accord: "J'accepte que ShuyahStore me contacte sur WhatsApp au sujet de ShuyahStore. Je peux répondre STOP à tout moment pour ne plus recevoir de messages.",
    envoyer: "Envoyer", envoi: "Envoi en cours…", ok: "Merci ! Vos informations sont enregistrées",
    merciTitre: "Merci, c'est noté !", merci: "Liluvine vous écrira sur WhatsApp. Vous pouvez déjà installer ShuyahStore :",
    apk: "Télécharger l'APK", site: "Voir le catalogue", lilu: "Écrire à Liluvine", messenger: "Écrire sur Messenger", liluMsg: "Bonjour Liluvine, je viens de m'inscrire sur ShuyahStore.",
    confidentialite: "Vos informations servent uniquement à vous recontacter au sujet de ShuyahStore. Elles ne sont jamais vendues ni partagées, et sont effacées après 2 ans (ou plus tôt sur simple demande à Liluvine).",
    autreLangue: "English version", autreLien: "/en/interested",
  },
  en: {
    titre: "I'm interested in ShuyahStore", intro: "Leave your first name and WhatsApp number: Liluvine will send you the install link and answer your questions. No account needed.",
    prenom: "First name", prenomEx: "John", whatsapp: "WhatsApp number", whatsappAide: "With the country code, e.g. +226 70 12 34 56",
    pays: "Country", choisir: "Choose…", autre: "Other country", autrePays: "Country name", ville: "City (optional)", villeEx: "Accra",
    interet: "I want to…", interets: { installer: "Install ShuyahStore on my phone", publier: "Publish my app", partenaire: "Become a partner" },
    accord: "I agree that ShuyahStore may contact me on WhatsApp about ShuyahStore. I can reply STOP at any time to stop receiving messages.",
    envoyer: "Send", envoi: "Sending…", ok: "Thank you! Your details have been saved",
    merciTitre: "Thank you, we've got it!", merci: "Liluvine will message you on WhatsApp. You can already install ShuyahStore:",
    apk: "Download the APK", site: "Browse the catalogue", lilu: "Message Liluvine", messenger: "Message us on Messenger", liluMsg: "Hello Liluvine, I just signed up on ShuyahStore.",
    confidentialite: "Your details are only used to contact you about ShuyahStore. They are never sold or shared, and are deleted after 2 years (or sooner on request to Liluvine).",
    autreLangue: "Version française", autreLien: "/interesse",
  },
};

const LILUVINE = "https://wa.me/22625658165";

export default function Interesse({ langue = "fr" }) {
  const t = T[langue];
  const toast = useToast();
  const { search } = useLocation();
  // Source de la visite : ?src=facebook ou ?utm_source=facebook (gardée telle quelle, le serveur la nettoie)
  const source = useMemo(() => { const p = new URLSearchParams(search); return p.get("src") || p.get("utm_source") || ""; }, [search]);
  const [f, setF] = useState({ prenom: "", whatsapp: "+226 ", pays: "", autrePays: "", ville: "", interet: "installer", consentement: false, site_web: "" });
  const [occupe, setOccupe] = useState(false);
  const [fini, setFini] = useState(null);                       // réponse du serveur ({ lien }) après un envoi réussi
  const champ = (cle) => (e) => setF((x) => ({ ...x, [cle]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));

  // Choisir un pays propose son indicatif dans le numéro, si l'utilisateur n'a encore rien tapé après l'indicatif
  const choisirPays = (e) => {
    const nom = e.target.value;
    const indicatif = PAYS.find(([n]) => n === nom)?.[1];
    setF((x) => ({ ...x, pays: nom, whatsapp: indicatif && /^\+?\d{0,4}\s*$/.test(x.whatsapp) ? `+${indicatif} ` : x.whatsapp }));
  };

  const envoyer = async (e) => {
    e.preventDefault();
    setOccupe(true); toast.info(t.envoi);
    try {
      const pays = f.pays === "__autre" ? f.autrePays : f.pays;
      const { data } = await apiClient.post("/interesses", { prenom: f.prenom, whatsapp: f.whatsapp, pays, ville: f.ville, interet: f.interet,
        langue, consentement: f.consentement, source, site_web: f.site_web });
      setFini(data); toast.succes(t.ok);
    } catch (err) { toast.erreur(messageErreur(err, langue === "fr" ? "Envoi impossible, réessayez" : "Could not send, please try again")); } finally { setOccupe(false); }
  };

  // Écran de remerciement : les trois liens de l'annonce
  if (fini) return (
    <div className="mx-auto max-w-xl space-y-4" lang={langue}>
      <div className="card space-y-4 text-center" data-testid="interesse-merci">
        <CheckCircle2 className="mx-auto h-12 w-12 text-verifie" aria-hidden="true" />
        <h1 className="text-2xl font-bold">{t.merciTitre}</h1>
        <p className="text-gray-700">{t.merci}</p>
        <div className="grid gap-2">
          <a className="btn-primary w-full" href={fini.lien}><Download className="h-4 w-4" aria-hidden="true" />{t.apk}</a>
          <Link className="btn-bleu w-full" to="/"><Globe className="h-4 w-4" aria-hidden="true" />{t.site}</Link>
          <a className="btn-vert w-full" href={`${LILUVINE}?text=${encodeURIComponent(t.liluMsg)}`} target="_blank" rel="noopener noreferrer"><MessageCircle className="h-4 w-4" aria-hidden="true" />{t.lilu}</a>
          {/* Autre canal : la Page Facebook ShuyahStore sur Messenger (assistant de la Page) */}
          <a className="btn-outline w-full" href={MESSENGER} target="_blank" rel="noopener noreferrer"><MessageCircleMore className="h-4 w-4" aria-hidden="true" />{t.messenger}</a>
        </div>
      </div>
    </div>
  );

  return (
    <div className="mx-auto max-w-xl space-y-4" lang={langue}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h1 className="flex items-center gap-2 text-2xl font-bold"><ShieldCheck className="h-6 w-6 text-primary" aria-hidden="true" />{t.titre}</h1>
        <Link to={`${t.autreLien}${search}`} className="text-sm font-semibold text-primary underline" lang={langue === "fr" ? "en" : "fr"}>{t.autreLangue}</Link>
      </div>
      <p className="text-sm text-gray-600">{t.intro}</p>
      <form className="card space-y-4" onSubmit={envoyer} data-testid="form-interesse">
        <div><label className="label" htmlFor="i-prenom">{t.prenom}</label>
          <input id="i-prenom" className="input" required maxLength={60} autoComplete="given-name" placeholder={t.prenomEx} value={f.prenom} onChange={champ("prenom")} /></div>
        <div><label className="label" htmlFor="i-pays">{t.pays}</label>
          <select id="i-pays" className="input" required value={f.pays} onChange={choisirPays}>
            <option value="">{t.choisir}</option>
            {PAYS.map(([nom]) => <option key={nom} value={nom}>{nom}</option>)}
            <option value="__autre">{t.autre}</option>
          </select></div>
        {f.pays === "__autre" && (
          <div><label className="label" htmlFor="i-autre">{t.autrePays}</label>
            <input id="i-autre" className="input" required minLength={2} maxLength={60} value={f.autrePays} onChange={champ("autrePays")} /></div>)}
        <div><label className="label" htmlFor="i-wa">{t.whatsapp}</label>
          <input id="i-wa" className="input" required type="tel" inputMode="tel" autoComplete="tel" maxLength={30} pattern="[+0-9 ()\-]{8,30}" value={f.whatsapp} onChange={champ("whatsapp")} aria-describedby="i-wa-aide" />
          <p id="i-wa-aide" className="mt-1 text-xs text-gray-600">{t.whatsappAide}</p></div>
        <div><label className="label" htmlFor="i-ville">{t.ville}</label>
          <input id="i-ville" className="input" maxLength={60} autoComplete="address-level2" placeholder={t.villeEx} value={f.ville} onChange={champ("ville")} /></div>
        <div><label className="label" htmlFor="i-interet">{t.interet}</label>
          <select id="i-interet" className="input" value={f.interet} onChange={champ("interet")}>
            {Object.entries(t.interets).map(([cle, libelle]) => <option key={cle} value={cle}>{libelle}</option>)}
          </select></div>
        {/* Champ PIÈGE contre les robots : invisible et ignoré par les lecteurs d'écran ; un humain ne le remplit jamais */}
        <div aria-hidden="true" style={{ position: "absolute", left: "-10000px", width: 1, height: 1, overflow: "hidden" }}>
          <label htmlFor="i-site">Site web</label><input id="i-site" tabIndex={-1} autoComplete="off" value={f.site_web} onChange={champ("site_web")} />
        </div>
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1 h-5 w-5 shrink-0 accent-orange-700" required checked={f.consentement} onChange={champ("consentement")} data-testid="i-accord" />
          <span>{t.accord}</span>
        </label>
        <button type="submit" className="btn-primary w-full" disabled={occupe}><Send className="h-4 w-4" aria-hidden="true" />{occupe ? t.envoi : t.envoyer}</button>
        <p className="text-xs text-gray-600">{t.confidentialite}</p>
      </form>
    </div>
  );
}
