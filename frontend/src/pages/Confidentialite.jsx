import { useEffect } from "react";
import { Link, useLocation } from "react-router-dom";
import { Database, Globe, MessageCircle, MessageCircleMore, ShieldCheck, Trash2 } from "lucide-react";
import { MESSENGER } from "@/lib/adresses";

// POLITIQUE DE CONFIDENTIALITÉ (lot 69, 10/12/2026) : exigée par Meta pour la vérification de l'application (« App Review ») de l'assistant
// Messenger et commentaires Facebook, et utile à tous les visiteurs. Français (/confidentialite) et anglais (/en/privacy).
// La section « Supprimer vos données » (#suppression) sert d'adresse « instructions de suppression des données » dans Meta.
// Les durées indiquées ici correspondent au code : interesses 2 ans, messenger 1 an, telechargements ~400 jours (index TTL de backend/db.py).

const LILUVINE = "https://wa.me/22625658165";
const MAJ = "10/12/2026";

// Tous les textes dans les deux langues. Chaque section : titre + paragraphes (ou liste).
const T = {
  fr: {
    titre: "Politique de confidentialité", maj: `Mise à jour le ${MAJ}`, autre: "English version", autreLien: "/en/privacy",
    intro: "ShuyahStore est un magasin d'applications Android édité par Alphasofti (Ouagadougou, Burkina Faso). Cette page explique quelles données nous recevons, pourquoi, combien de temps nous les gardons et comment les faire supprimer.",
    sections: [
      { icone: Globe, titre: "Sans compte : télécharger et consulter",
        textes: ["Consulter le catalogue et télécharger une application ne demandent aucun compte.",
          "Pour compter les téléchargements et les installations, l'application ShuyahStore crée un identifiant d'appareil aléatoire (il ne révèle ni votre nom ni votre numéro). Ces mesures sont effacées automatiquement après environ 13 mois."] },
      { icone: Database, titre: "Avec un compte (développeurs, avis)",
        textes: ["Nous gardons votre nom, votre adresse e-mail, votre numéro WhatsApp et votre mot de passe sous forme chiffrée (jamais lisible). La connexion avec Google ne nous transmet que votre nom et votre adresse e-mail.",
          "Pour les développeurs, la photo de la CNIB est chiffrée avant d'être stockée et n'est lisible que par l'administrateur ; seul un numéro masqué est conservé. Elle est lue automatiquement par une intelligence artificielle (Anthropic) pour vérifier sa validité.",
          "La session utilise un seul cookie technique, indispensable à la connexion. Aucun cookie publicitaire, aucun traceur publicitaire."] },
      { icone: MessageCircle, titre: "Messages et commentaires sur notre Page Facebook",
        textes: ["Quand vous écrivez à la Page Facebook ShuyahStore (Messenger) ou commentez une de ses publications, Facebook nous transmet le texte, votre identifiant propre à notre Page et, pour un commentaire, votre nom public.",
          "Ces informations servent uniquement à vous répondre. Une intelligence artificielle (Anthropic) propose une réponse à partir de votre texte et des derniers échanges ; un membre de l'équipe peut la relire avant l'envoi. Lorsque votre demande nécessite une personne, l'équipe ShuyahStore est prévenue sur WhatsApp avec un extrait de votre message.",
          "Ces échanges sont effacés automatiquement après 1 an. Ils ne servent ni à la publicité, ni au profilage, et ne sont jamais vendus."] },
      { icone: ShieldCheck, titre: "Formulaire « Je suis intéressé(e) »",
        textes: ["Prénom, numéro WhatsApp, pays, ville et votre intérêt servent uniquement à vous recontacter au sujet de ShuyahStore. Votre adresse IP n'est conservée que sous forme d'empreinte, pour limiter les abus.",
          "Ces informations sont effacées après 2 ans. Répondez STOP sur WhatsApp pour ne plus être contacté."] },
    ],
    partageTitre: "Avec qui ces données sont-elles partagées ?",
    partage: ["Nous ne vendons ni ne louons aucune donnée. Elles sont traitées uniquement par nos prestataires techniques, pour le service décrit ici : Render (hébergement du serveur), MongoDB Atlas (base de données), Anthropic (intelligence artificielle), Meta (Messenger, Facebook et WhatsApp) et Google (connexion avec Google, si vous la choisissez)."],
    suppTitre: "Supprimer vos données",
    supp: ["Vous pouvez demander à tout moment l'accès, la correction ou la suppression de vos données :",
      "• sur WhatsApp, en écrivant « SUPPRIMER MES DONNÉES » à Liluvine (+226 25 65 81 65) ;",
      "• ou en envoyant ce même message à la Page Facebook ShuyahStore sur Messenger (m.me/shuyahstore).",
      "Indiquez ce qui vous concerne (compte, messages Facebook, formulaire). Nous supprimons vos données dans un délai de 30 jours et vous confirmons la suppression par le même canal. Les messages Facebook sont de toute façon effacés automatiquement au bout d'un an."],
    ecrire: "Écrire à Liluvine sur WhatsApp", messenger: "Écrire sur Messenger", accueil: "Retour au catalogue",
  },
  en: {
    titre: "Privacy policy", maj: `Updated on ${MAJ}`, autre: "Version française", autreLien: "/confidentialite",
    intro: "ShuyahStore is an Android app store published by Alphasofti (Ouagadougou, Burkina Faso). This page explains what data we receive, why, how long we keep it and how to have it deleted.",
    sections: [
      { icone: Globe, titre: "Without an account: browsing and downloading",
        textes: ["Browsing the catalogue and downloading an app require no account.",
          "To count downloads and installs, the ShuyahStore app creates a random device identifier (it reveals neither your name nor your number). These measurements are deleted automatically after about 13 months."] },
      { icone: Database, titre: "With an account (developers, reviews)",
        textes: ["We keep your name, email address, WhatsApp number and your password in hashed form (never readable). Signing in with Google only gives us your name and email address.",
          "For developers, the ID card (CNIB) photo is encrypted before storage and can only be read by the administrator; only a masked number is kept. It is read automatically by an artificial intelligence (Anthropic) to check its validity.",
          "The session uses a single technical cookie, required to stay signed in. No advertising cookie, no advertising tracker."] },
      { icone: MessageCircle, titre: "Messages and comments on our Facebook Page",
        textes: ["When you write to the ShuyahStore Facebook Page (Messenger) or comment on one of its posts, Facebook sends us the text, your identifier specific to our Page and, for a comment, your public name.",
          "This information is used only to answer you. An artificial intelligence (Anthropic) suggests a reply based on your text and the latest exchanges; a team member may review it before it is sent. When your request needs a person, the ShuyahStore team is notified on WhatsApp with an excerpt of your message.",
          "These exchanges are deleted automatically after 1 year. They are never used for advertising or profiling, and never sold."] },
      { icone: ShieldCheck, titre: "“I'm interested” form",
        textes: ["First name, WhatsApp number, country, city and your interest are used only to contact you about ShuyahStore. Your IP address is kept only as a fingerprint, to limit abuse.",
          "This information is deleted after 2 years. Reply STOP on WhatsApp to stop being contacted."] },
    ],
    partageTitre: "Who is this data shared with?",
    partage: ["We never sell or rent any data. It is processed only by our technical providers, for the service described here: Render (server hosting), MongoDB Atlas (database), Anthropic (artificial intelligence), Meta (Messenger, Facebook and WhatsApp) and Google (Sign in with Google, if you choose it)."],
    suppTitre: "Delete your data",
    supp: ["You can ask at any time to access, correct or delete your data:",
      "• on WhatsApp, by writing “DELETE MY DATA” to Liluvine (+226 25 65 81 65);",
      "• or by sending the same message to the ShuyahStore Facebook Page on Messenger (m.me/shuyahstore).",
      "Tell us what concerns you (account, Facebook messages, form). We delete your data within 30 days and confirm the deletion through the same channel. Facebook messages are deleted automatically after one year in any case."],
    ecrire: "Write to Liluvine on WhatsApp", messenger: "Write on Messenger", accueil: "Back to the catalogue",
  },
};

export default function Confidentialite({ langue = "fr" }) {
  const t = T[langue] || T.fr;
  const { hash } = useLocation();
  // Adresse …/confidentialite#suppression (donnée à Meta) : on descend directement à la section « Supprimer vos données »
  useEffect(() => { if (hash) document.getElementById(hash.slice(1))?.scrollIntoView(); }, [hash]);
  return (
    <article className="mx-auto max-w-3xl space-y-5" lang={langue}>
      <header className="space-y-2">
        <h1 className="text-3xl font-bold">{t.titre}</h1>
        <p className="text-sm text-gray-600">{t.maj} · <Link className="underline" to={t.autreLien}>{t.autre}</Link></p>
        <p>{t.intro}</p>
      </header>
      {/* Une carte par catégorie de données */}
      {t.sections.map(({ icone: Icone, titre, textes }) => (
        <section key={titre} className="card space-y-2">
          <h2 className="flex items-center gap-2 text-lg font-semibold"><Icone className="h-5 w-5 text-primary" aria-hidden="true" />{titre}</h2>
          {textes.map((x) => <p key={x}>{x}</p>)}
        </section>))}
      <section className="card space-y-2">
        <h2 className="text-lg font-semibold">{t.partageTitre}</h2>
        {t.partage.map((x) => <p key={x}>{x}</p>)}
      </section>
      {/* Ancre #suppression : adresse donnée à Meta comme « instructions de suppression des données » */}
      <section id="suppression" className="card space-y-2 border-2 border-primary/30">
        <h2 className="flex items-center gap-2 text-lg font-semibold"><Trash2 className="h-5 w-5 text-primary" aria-hidden="true" />{t.suppTitre}</h2>
        {t.supp.map((x) => <p key={x}>{x}</p>)}
        <div className="flex flex-wrap gap-2">
        <a className="btn-primary inline-flex" href={LILUVINE} rel="noopener noreferrer"><MessageCircle className="h-4 w-4" aria-hidden="true" />{t.ecrire}</a>
        {/* Même demande possible par Messenger, auprès de la Page ShuyahStore */}
        <a className="btn-outline inline-flex" href={MESSENGER} target="_blank" rel="noopener noreferrer"><MessageCircleMore className="h-4 w-4" aria-hidden="true" />{t.messenger}</a>
        </div>
      </section>
      <p><Link className="underline" to="/">{t.accueil}</Link></p>
    </article>
  );
}
