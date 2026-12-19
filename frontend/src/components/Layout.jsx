import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import NouvelleVersionBandeau from "@/components/NouvelleVersionBandeau";
import BoutonMisesAJour from "@/components/BoutonMisesAJour";   // lot 10 : petit rond « mises à jour » (application Android)
import { Code2, Facebook, FileSearch, LayoutGrid, LogIn, LogOut, MessageCircleMore, ShieldAlert, ShieldCheck, Smartphone, Store, UserRound } from "lucide-react";
import { MESSENGER, PAGE_FACEBOOK } from "@/lib/adresses";
import { ExigerWhatsApp } from "@/components/NumeroWhatsApp";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/components/Toast";
import { armerNotifications, armerSon, bip, doitSonner, notifier, titreAvecCompteur } from "@/lib/bip";
import { apiClient } from "@/lib/api";
import { titreMenu } from "@/lib/format";
import { dansApplication } from "@/lib/pontAndroid";
import { libelleVersion } from "@/version";

/** État du serveur : « Serveur actif », lent ou injoignable (pastille + texte).
 *  Lot 60 (28/11/2026) : un seul essai à l'ouverture laissait « Serveur injoignable » affiché pour de bon après une simple coupure du réseau
 *  du téléphone (VPN, passage 4G / Wi-Fi). Désormais : 3 essais avant de conclure « injoignable », nouvelle vérification toutes les 60 s,
 *  au retour du réseau (événement « online ») et quand la page redevient visible (application remise au premier plan). */
export function EtatServeur() {
  const [etat, setEtat] = useState("verification");
  useEffect(() => {
    let actif = true;                                   // évite de mettre à jour l'état après la fermeture de la page
    let enCours = false;                                // une seule vérification à la fois
    const attendre = (ms) => new Promise((r) => setTimeout(r, ms));
    // Vérifie le serveur : jusqu'à 3 essais espacés de 2 s, puis « injoignable » seulement si tous échouent
    const verifier = async () => {
      if (enCours) return;
      enCours = true;
      for (let essai = 1; essai <= 3 && actif; essai++) {
        const debut = performance.now();
        try {
          await apiClient.get("/health", { timeout: 15000 });
          if (actif) setEtat(performance.now() - debut > 3000 ? "lent" : "actif");
          enCours = false;
          return;
        } catch {
          if (essai < 3) await attendre(2000);       // échec : on réessaie avant de conclure
        }
      }
      if (actif) setEtat("injoignable");
      enCours = false;
    };
    verifier();
    const minuterie = setInterval(verifier, 60000);                                     // vérification régulière
    const auRetourDuReseau = () => verifier();                                          // le téléphone retrouve le réseau
    const auRetourAuPremierPlan = () => { if (document.visibilityState === "visible") verifier(); };   // application rouverte
    window.addEventListener("online", auRetourDuReseau);
    document.addEventListener("visibilitychange", auRetourAuPremierPlan);
    return () => { actif = false; clearInterval(minuterie); window.removeEventListener("online", auRetourDuReseau); document.removeEventListener("visibilitychange", auRetourAuPremierPlan); };
  }, []);
  const [texte, couleur] = { verification: ["Vérification du serveur…", "bg-gray-400"], actif: ["Serveur actif", "bg-emerald-500"],
    lent: ["Serveur lent", "bg-amber-500"], injoignable: ["Serveur injoignable", "bg-red-500"] }[etat];
  return <span className="inline-flex items-center gap-1.5"><span className={`h-2 w-2 rounded-full ${couleur}`} aria-hidden="true" />{texte}</span>;
}

// Cadre commun à toutes les pages : bandeau (logo, menu, compte) et pied de page avec la version (règle 2).
export default function Layout() {
  const { user, deconnecter } = useAuth();
  const toast = useToast();
  const naviguer = useNavigate();
  // Menu : libellés passés par titreMenu (règle 18 : une majuscule à chaque mot), pictogramme + légende (règle 15)
  // Pastille (règle des pastilles) : personnes intéressées à contacter, relu toutes les 30 s et après chaque changement dans l'administration
  const [nouveaux, setNouveaux] = useState(0);
  useEffect(() => {
    if (user?.role !== "admin") { setNouveaux(0); return undefined; }
    let actif = true;
    let precedent = null;                                        // compteurs de la lecture précédente (bip seulement s'ils augmentent)
    armerSon();                                                   // le navigateur n'autorise le son qu'après un premier clic sur la page
    armerNotifications();                                         // autorisation des notifications Windows / Android (demandée une fois)
    // Somme : personnes intéressées « nouvelles » + messages / commentaires Facebook « à traiter » (une lecture en échec compte pour 0)
    const lire = () => Promise.all([
      apiClient.get("/admin/interesses/compteur").then(({ data }) => data.nouveaux || 0).catch(() => 0),
      apiClient.get("/admin/messenger/compteur").then(({ data }) => data.a_traiter || 0).catch(() => 0),
    ]).then(([a, b]) => {
      if (!actif) return;
      const compteurs = { interesses: a, messenger: b };
      // BIP sur TOUTES les pages (le cadre est commun) dès qu'un nouveau message Facebook ou une nouvelle personne intéressée arrive
      if (doitSonner(precedent, compteurs)) {
        bip();
        const texte = b > (precedent?.messenger || 0) ? "Nouveau message Facebook à traiter" : "Nouvelle personne intéressée";
        toast.info(texte);
        notifier("ShuyahStore · " + texte, "Ouvrez l'administration pour le traiter.");   // seulement si l'onglet est caché
      }
      precedent = compteurs;
      setNouveaux(a + b);
      document.title = titreAvecCompteur(document.title, a + b);  // « (2) ShuyahStore » dans la barre des onglets
    });
    lire();
    const minuterie = setInterval(lire, 15000);                 // toutes les 15 s (avant : 30 s)
    window.addEventListener("interesses-maj", lire);               // envoyé par l'écran « Personnes intéressées »
    return () => { actif = false; clearInterval(minuterie); window.removeEventListener("interesses-maj", lire); document.title = titreAvecCompteur(document.title, 0); };
  }, [user?.role, toast]);
  const liens = [
    { vers: "/", libelle: "catalogue", Picto: LayoutGrid, fin: true },
    ...(dansApplication() ? [{ vers: "/mes-applications", libelle: "mes applications", Picto: Smartphone }] : []),   // application Android seulement
    { vers: "/controler", libelle: "contrôler une application", Picto: ShieldAlert },
    { vers: "/verifier", libelle: "vérifier un fichier", Picto: FileSearch },
    { vers: "/developpeur", libelle: "espace développeur", Picto: Code2 },
    ...(user?.role === "admin" ? [{ vers: "/admin", libelle: "administration", Picto: ShieldCheck, pastille: nouveaux, aide: "élément(s) à traiter : personnes intéressées et messages Facebook" }] : []),
  ];
  const quitter = async () => { toast.info("Déconnexion en cours…"); await deconnecter(); toast.succes("Vous êtes déconnecté"); naviguer("/"); };
  return (
    <div className="flex min-h-screen flex-col">
      {/* BARRE FIXE (propriétaire, 10/12/2026 : « la barre n'est pas rendue fixe ») : reste en haut de l'écran pendant le défilement ;
          z-40 : au-dessus du contenu, sous les fenêtres (z-60) et les messages (z-100). */}
      <header className="sticky top-0 z-40 bg-nuit text-white shadow-md print:static">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
          <Link to="/" className="flex items-center gap-2 font-display text-xl font-bold"><Store className="h-7 w-7 text-ocre-clair" aria-hidden="true" /><span>Shuyah<span className="text-ocre-clair">Store</span></span></Link>
          <nav className="order-3 flex w-full gap-1 overflow-x-auto text-sm sm:order-none sm:w-auto" aria-label="Menu principal">
            {liens.map(({ vers, libelle, Picto, fin, pastille, aide }) => (
              <NavLink key={vers} to={vers} end={fin} className={({ isActive }) => `inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 font-semibold ${isActive ? "bg-white text-nuit" : "text-white/90 hover:bg-white/10"}`}>
                <Picto className="h-4 w-4" aria-hidden="true" />{titreMenu(libelle)}
                {pastille > 0 && <span className="ml-0.5 rounded-full bg-ocre px-1.5 text-xs font-bold tabular-nums text-white" aria-label={`${pastille} ${aide}`}>{pastille > 99 ? "99+" : pastille}</span>}</NavLink>
            ))}
          </nav>
          <div className="ml-auto flex shrink-0 items-center gap-2 text-sm">
            {user ? (<>
              <NavLink to="/compte" className={({ isActive }) => `inline-flex items-center gap-1.5 rounded-lg px-3 py-2 font-semibold ${isActive ? "bg-white text-nuit" : "text-white/90 hover:bg-white/10"}`} title={user.nom}><UserRound className="h-4 w-4" aria-hidden="true" />{titreMenu("mon compte")}</NavLink>
              <button type="button" onClick={quitter} className="inline-flex items-center gap-1.5 rounded-lg border border-white/30 px-3 py-2 font-semibold hover:bg-white/10"><LogOut className="h-4 w-4" aria-hidden="true" />{titreMenu("déconnexion")}</button>
            </>) : user === null && (<>
              {/* Dans l'application, les réglages du téléphone (verrou par empreinte) restent accessibles sans compte */}
              {dansApplication() && <NavLink to="/compte" className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 font-semibold text-white/90 hover:bg-white/10"><UserRound className="h-4 w-4" aria-hidden="true" />{titreMenu("réglages")}</NavLink>}
              <Link to="/connexion" className="inline-flex items-center gap-1.5 rounded-lg bg-ocre px-3 py-2 font-semibold hover:bg-orange-800"><LogIn className="h-4 w-4" aria-hidden="true" />{titreMenu("connexion")}</Link>
            </>)}
          </div>
        </div>
        <div className="h-1 bg-gradient-to-r from-ocre via-ocre-clair to-emerald-500" aria-hidden="true" />
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6"><Outlet /></main>
      <NouvelleVersionBandeau />
      <BoutonMisesAJour />
      <ExigerWhatsApp />
      <footer className="border-t border-gray-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs text-gray-600">
          <span>ShuyahStore — le magasin d'applications africain. Aucune commission, aucun compte exigé pour télécharger.</span>
          <span className="flex flex-wrap items-center gap-3">
            {/* Page Facebook et conversation Messenger avec ShuyahStore (s'ouvrent dans un nouvel onglet) */}
            <a className="inline-flex items-center gap-1 underline" href={PAGE_FACEBOOK} target="_blank" rel="noopener noreferrer"><Facebook className="h-3.5 w-3.5" aria-hidden="true" />Facebook</a>
            <a className="inline-flex items-center gap-1 underline" href={MESSENGER} target="_blank" rel="noopener noreferrer"><MessageCircleMore className="h-3.5 w-3.5" aria-hidden="true" />Messenger</a>
            <Link className="underline" to="/confidentialite">Confidentialité</Link><EtatServeur /><span data-testid="version">{libelleVersion()}</span></span>
        </div>
      </footer>
    </div>
  );
}
