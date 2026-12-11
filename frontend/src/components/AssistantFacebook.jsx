import { useCallback, useEffect, useState } from "react";
import { Bot, CheckCircle2, Copy, EyeOff, Link2, MessageSquare, PlugZap, RefreshCw, Send, Trash2, XCircle } from "lucide-react";
import Modal from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";
import { dateHeure, nombre } from "@/lib/format";

// ADMINISTRATION — ASSISTANT DE LA PAGE FACEBOOK (Messenger + commentaires, lot 65).
// Mode (Arrêt / Brouillon / Automatique), état de la configuration (sans aucune valeur secrète), échanges reçus,
// envoi d'une réponse corrigée (fenêtre), ou « Ignorer ».

const MODES = { arret: "Arrêt (aucune réponse)", brouillon: "Brouillon (je valide chaque réponse)", auto: "Automatique (réponse immédiate)" };
const ETATS = { a_traiter: "À traiter", envoye: "Envoyé", ignore: "Ignoré", echec: "Échec", masque: "Masqué (spam)" };
const COULEUR = { a_traiter: "bg-orange-100 text-orange-900", envoye: "bg-emerald-100 text-emerald-900", ignore: "bg-gray-200 text-gray-800",
  echec: "bg-red-100 text-red-900", masque: "bg-purple-100 text-purple-900" };
// Libellés des onglets (pluriel), dans l'ordre d'affichage
const ONGLETS = { a_traiter: "À Traiter", envoye: "Envoyés", ignore: "Ignorés", echec: "Échecs", masque: "Masqués (Spam)" };
const CATEGORIES = { question: "Question", prospect: "Prospect", humain: "Humain requis", spam: "Spam", remerciement: "Remerciement", autre: "Autre" };

export default function AssistantFacebook({ surChangement }) {
  const toast = useToast();
  const [d, setD] = useState(null);                 // { mode, configuration, echanges, totaux, adresse_webhook }
  const [filtre, setFiltre] = useState("a_traiter");
  const [edition, setEdition] = useState(null);     // échange dont on prépare la réponse (fenêtre)
  const [texte, setTexte] = useState("");
  const [occupe, setOccupe] = useState(false);
  const [aEffacer, setAEffacer] = useState(null);  // échange dont on efface TOUTES les données de la personne (demande de suppression), fenêtre de confirmation
  const [diag, setDiag] = useState(null);          // résultat de « Tester la connexion à Meta » : { ok, etapes[] }

  // Le SERVEUR contrôle la liaison avec Meta (jeton, autorisations, Page, abonnement) ; aucun jeton n'arrive jusqu'ici
  const tester = async () => {
    setOccupe(true); toast.info("Test de la connexion à Meta en cours…");
    try {
      const { data } = await apiClient.get("/admin/messenger/diagnostic");
      setDiag(data);
      if (data.ok) toast.succes("Connexion à Meta : tout est prêt"); else toast.erreur("Connexion à Meta : une étape est à corriger");
    } catch (err) { toast.erreur(messageErreur(err, "Test impossible")); } finally { setOccupe(false); }
  };

  // Abonne la Page ShuyahStore aux messages et aux commentaires, puis refait le test
  const abonner = async () => {
    setOccupe(true); toast.info("Abonnement de la Page en cours…");
    try { await apiClient.post("/admin/messenger/abonner"); toast.succes("Page abonnée aux messages et commentaires"); }
    catch (err) { toast.erreur(messageErreur(err, "Abonnement refusé par Meta")); } finally { setOccupe(false); }
    await tester();
  };

  // silencieux = relecture automatique en arrière-plan : aucun message à l'écran (ni succès, ni erreur passagère)
  const charger = useCallback(async (annonce = false, silencieux = false) => {
    if (annonce) toast.info("Actualisation des messages Facebook en cours…");
    try {
      const { data } = await apiClient.get("/admin/messenger", { params: { etat: filtre } });
      setD(data);
      if (annonce) toast.succes(`Relu : ${data.echanges.length} échange(s)`);
    } catch (err) { if (!silencieux) toast.erreur(messageErreur(err, "Lecture des messages Facebook impossible")); }
  }, [filtre, toast]);
  useEffect(() => { charger(); }, [charger]);

  // RELECTURE AUTOMATIQUE (propriétaire, 10/12/2026 : « pourquoi faut-il toujours cliquer sur Actualiser ? ») :
  // toutes les 15 s tant que l'onglet est visible, et dès qu'on revient sur l'onglet. Suspendue pendant qu'une fenêtre
  // (réponse en cours de rédaction, effacement) est ouverte, pour ne jamais déranger la saisie.
  const fenetreOuverte = !!edition || !!aEffacer;
  useEffect(() => {
    if (fenetreOuverte) return undefined;
    const relire = () => { if (document.visibilityState === "visible") charger(false, true); };
    const minuterie = setInterval(relire, 15000);
    document.addEventListener("visibilitychange", relire);
    return () => { clearInterval(minuterie); document.removeEventListener("visibilitychange", relire); };
  }, [charger, fenetreOuverte]);

  const changerMode = async (mode) => {
    toast.info("Changement du mode de l'assistant en cours…");
    try { await apiClient.put("/admin/messenger/mode", { mode }); toast.succes(`Assistant : ${MODES[mode]}`); await charger(); }
    catch (err) { toast.erreur(messageErreur(err, "Changement impossible")); }
  };

  const envoyer = async () => {
    setOccupe(true); toast.info("Envoi de la réponse à Facebook en cours…");
    try {
      await apiClient.post(`/admin/messenger/${encodeURIComponent(edition.id)}/envoyer`, { texte });
      toast.succes("Réponse envoyée"); setEdition(null); await charger(); surChangement?.();
    } catch (err) { toast.erreur(messageErreur(err, "Envoi impossible")); } finally { setOccupe(false); }
  };

  // Demande de suppression des données (page Confidentialité) : efface tous les messages et commentaires de cette personne
  const effacer = async () => {
    setOccupe(true); toast.info("Effacement des données de cette personne en cours…");
    try {
      const r = await apiClient.delete(`/admin/messenger/auteur/${encodeURIComponent(aEffacer.auteur)}`);
      toast.succes(`Données effacées : ${r.data.effaces} échange(s)`); setAEffacer(null); await charger(); surChangement?.();
    } catch (err) { toast.erreur(messageErreur(err, "Effacement impossible")); } finally { setOccupe(false); }
  };

  // Lot 81 — « Refaire la proposition » : l'IA rédige de nouveau la réponse (rien n'est envoyé à Facebook)
  const refaire = async (e) => {
    toast.info("Nouvelle proposition de l'IA en cours…");
    try {
      const r = await apiClient.post(`/admin/messenger/${encodeURIComponent(e.id)}/rediger`);
      if (r.data.source === "repli") toast.erreur(`L'IA n'a pas répondu : ${r.data.raison_repli || "raison inconnue"}`);
      else toast.succes("Nouvelle proposition de l'IA prête");
      await charger();
    } catch (err) { toast.erreur(messageErreur(err, "Proposition impossible")); }
  };

  const ignorer = async (e) => {
    toast.info("Classement en cours…");
    try { await apiClient.post(`/admin/messenger/${encodeURIComponent(e.id)}/ignorer`); toast.succes("Échange ignoré : il quitte la liste « À traiter »"); await charger(); surChangement?.(); }
    catch (err) { toast.erreur(messageErreur(err, "Action impossible")); }
  };

  const copierAdresse = async () => {
    try { await navigator.clipboard.writeText(d.adresse_webhook); toast.succes("Adresse copiée"); } catch { toast.erreur("Copie impossible : sélectionnez l'adresse"); }
  };

  const c = d?.configuration || {};
  const pret = c.secret_application && c.jeton_verification && c.jeton;
  return (
    <section className="space-y-2" data-testid="assistant-facebook">
      <h2 className="flex items-center gap-2 text-lg font-bold"><Bot className="h-5 w-5 text-primary" aria-hidden="true" />Messenger Et Commentaires Facebook</h2>
      {d && (
        <div className="card space-y-3 text-sm">
          {/* État de la configuration : seulement « saisi / manquant », jamais une valeur */}
          <div className="flex flex-wrap gap-2">
            {[["Secret de l'application", c.secret_application], ["Jeton de vérification", c.jeton_verification], ["Jeton d'accès", c.jeton], ["IA", c.ia]].map(([libelle, ok]) => (
              <span key={libelle} className={`badge ${ok ? "bg-emerald-100 text-emerald-900" : "bg-red-100 text-red-900"}`}>
                {ok ? <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> : <XCircle className="h-3.5 w-3.5" aria-hidden="true" />}{libelle} : {ok ? "saisi" : "manquant"}</span>))}
            <span className="badge bg-blue-100 text-blue-900">Page {c.page_id || "—"} · Graph {c.version_graph}</span>
          </div>
          {!pret && <p className="text-amber-800">L'assistant ne peut pas encore répondre : saisissez dans Render les variables manquantes (META_APP_SECRET, META_VERIFY_TOKEN, META_SYSTEM_TOKEN).</p>}
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold">Adresse du webhook (à saisir dans Meta) :</span>
            <code className="break-all rounded bg-gray-100 px-2 py-1">{d.adresse_webhook}</code>
            <button type="button" className="btn-outline btn-sm" onClick={copierAdresse}><Copy className="h-4 w-4" aria-hidden="true" />Copier</button>
          </div>
          {/* Test de la liaison avec Meta, étape par étape */}
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn-bleu" disabled={occupe} onClick={tester}><PlugZap className="h-4 w-4" aria-hidden="true" />Tester La Connexion À Meta</button>
            {diag && diag.etapes.some((e) => e.nom === "Abonnement de la Page" && !e.ok) && diag.etapes.some((e) => e.nom === "Page" && e.ok) && (
              <button type="button" className="btn-primary" disabled={occupe} onClick={abonner}><Link2 className="h-4 w-4" aria-hidden="true" />Abonner La Page</button>)}
          </div>
          {diag && (
            <ul className="space-y-1" data-testid="diagnostic-meta">
              {diag.etapes.map((e) => (
                <li key={e.nom} className="flex items-start gap-2">
                  {e.ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />}
                  <span><b>{e.nom}</b> : {e.detail}</span>
                </li>))}
            </ul>)}
          <div className="flex flex-wrap items-end gap-2">
            <div><label className="label" htmlFor="fb-mode">Mode de l'assistant</label>
              <select id="fb-mode" className="input" value={d.mode} onChange={(e) => changerMode(e.target.value)}>
                {Object.entries(MODES).map(([cle, libelle]) => <option key={cle} value={cle}>{libelle}</option>)}
              </select></div>
            <button type="button" className="btn-outline" onClick={() => charger(true)}><RefreshCw className="h-4 w-4" aria-hidden="true" />Actualiser</button>
          </div>
        </div>
      )}
      {/* ONGLETS PAR ÉTAT (propriétaire, 10/12/2026 : « place des onglets en fonction des types de messages ») :
          chaque onglet porte sa pastille (nombre d'échanges) ; « À traiter » en premier, « Tous » en dernier. */}
      {d && (
        <div role="tablist" aria-label="Échanges par état" className="flex gap-1 overflow-x-auto border-b border-gray-200">
          {[...Object.entries(ONGLETS), ["", "Tous"]].map(([cle, libelle]) => {
            const n = cle ? (d.totaux[cle] || 0) : Object.values(d.totaux).reduce((a, b) => a + b, 0);
            const actif = filtre === cle;
            return (
              <button key={cle || "tous"} type="button" role="tab" aria-selected={actif} onClick={() => setFiltre(cle)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-t-lg border-b-2 px-3 py-2 text-sm font-semibold ${actif ? "border-ocre bg-orange-50 text-nuit" : "border-transparent text-gray-600 hover:bg-gray-50"}`}>
                {libelle}
                <span className={`rounded-full px-1.5 text-xs tabular-nums ${cle === "a_traiter" && n > 0 ? "bg-ocre text-white" : "bg-gray-200 text-gray-800"}`}>{nombre(n)}</span>
              </button>);
          })}
        </div>
      )}
      {!d ? <p className="card text-sm text-gray-600">Chargement…</p> : !d.echanges.length ? <p className="card text-sm text-gray-600">Aucun échange dans cet onglet.</p> : (
        // BLOC À DÉFILEMENT : la liste garde une hauteur fixe (70 % de l'écran) avec sa propre barre de défilement,
        // la page d'administration ne s'allonge plus avec le nombre de messages.
        <div className="max-h-[70vh] space-y-2 overflow-y-auto rounded-lg border border-gray-200 bg-gray-50/50 p-2" role="tabpanel">
          {d.echanges.map((e) => (
            // Un échange déjà traité (envoyé, ignoré, masqué) reste visible dans « Tous » mais grisé, pour le distinguer d'un échange à traiter
            <article key={e.id} className={`card space-y-2 text-sm ${filtre === "" && e.etat !== "a_traiter" && e.etat !== "echec" ? "opacity-60" : ""}`}>
              <div className="flex flex-wrap items-center gap-2">
                <MessageSquare className="h-4 w-4 text-primary" aria-hidden="true" />
                <b>{e.type === "message" ? "Message privé" : `Commentaire${e.nom ? ` de ${e.nom}` : ""}`}</b>
                <span className="text-gray-600">{dateHeure(e.recu_le)}</span>
                <span className={`badge ${COULEUR[e.etat] || ""}`}>{ETATS[e.etat] || e.etat}</span>
                {e.categorie && <span className="badge bg-blue-50 text-blue-900">{CATEGORIES[e.categorie] || e.categorie}</span>}
                {e.besoin_humain && <span className="badge bg-red-100 text-red-900">Un humain doit répondre</span>}
              </div>
              <p className="max-h-40 overflow-y-auto whitespace-pre-wrap rounded-lg bg-gray-50 p-2 [overflow-wrap:anywhere]">{e.texte}</p>
              {e.reponse && <p className="max-h-40 overflow-y-auto whitespace-pre-wrap rounded-lg border-l-4 border-ocre bg-orange-50 p-2 [overflow-wrap:anywhere]"><b>{e.etat === "envoye" ? "Réponse envoyée" : "Réponse proposée"} :</b> {e.reponse}</p>}
              {/* Lot 81 — réponse de secours (texte fixe) : on dit pourquoi l'IA n'a pas rédigé la réponse */}
              {e.reponse && e.source === "repli" && e.etat !== "envoye" && (
                <p className="text-xs text-amber-800" data-testid="messenger-repli">
                  Réponse de secours (texte fixe), pas une réponse de l'IA{e.raison_repli ? ` : ${e.raison_repli}` : ""}.
                </p>)}
              {e.erreur && <p className="text-red-700">{e.erreur}</p>}
              {/* Toujours disponible, quel que soit l'état : traiter une demande de suppression des données */}
              {e.auteur && <button type="button" className="btn-outline btn-sm text-red-700" onClick={() => setAEffacer(e)}><Trash2 className="h-4 w-4" aria-hidden="true" />Effacer Les Données De Cette Personne</button>}
              {e.etat !== "envoye" && e.etat !== "masque" && (
                <div className="flex flex-wrap gap-2">
                  <button type="button" className="btn-primary btn-sm" onClick={() => { setEdition(e); setTexte(e.reponse || ""); }}><Send className="h-4 w-4" aria-hidden="true" />Répondre</button>
                  {/* « Ignorer » n'apparaît plus sur un échange déjà ignoré (avant : bouton toujours présent, l'action semblait sans effet) */}
                  {e.etat !== "ignore" && <button type="button" className="btn-outline btn-sm" onClick={() => ignorer(e)}><EyeOff className="h-4 w-4" aria-hidden="true" />Ignorer</button>}
                  <button type="button" className="btn-outline btn-sm" onClick={() => refaire(e)} data-testid="messenger-refaire"><RefreshCw className="h-4 w-4" aria-hidden="true" />Refaire La Proposition</button>
                </div>)}
            </article>))}
        </div>
      )}
      <Modal ouvert={!!edition} titre={edition?.type === "message" ? "Répondre en message privé" : "Répondre au commentaire (public)"} onFermer={() => setEdition(null)}>
        <p className="mb-2 rounded-lg bg-gray-50 p-2 text-sm [overflow-wrap:anywhere]">{edition?.texte}</p>
        <label className="label" htmlFor="fb-texte">Réponse</label>
        <textarea id="fb-texte" className="input min-h-[8rem]" maxLength={900} value={texte} onChange={(e) => setTexte(e.target.value)} />
        <p className="mt-1 text-xs text-gray-600">{texte.length} / 900 · Messenger : réponse possible dans les 24 h qui suivent le message de la personne.</p>
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <button type="button" className="btn-outline" onClick={() => setEdition(null)}>Annuler</button>
          <button type="button" className="btn-primary" disabled={occupe || !texte.trim()} onClick={envoyer}><Send className="h-4 w-4" aria-hidden="true" />Envoyer La Réponse</button>
        </div>
      </Modal>
      <Modal ouvert={!!aEffacer} titre="Effacer les données de cette personne" onFermer={() => setAEffacer(null)}>
        <p className="text-sm">Tous les messages et commentaires reçus de cette personne, avec les réponses, seront <b>définitivement effacés</b> de ShuyahStore.
          À utiliser pour une demande de suppression des données. Ce qui est publié sur Facebook n'est pas touché.</p>
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <button type="button" className="btn-outline" onClick={() => setAEffacer(null)}>Annuler</button>
          <button type="button" className="btn-primary" disabled={occupe} onClick={effacer}><Trash2 className="h-4 w-4" aria-hidden="true" />Effacer Définitivement</button>
        </div>
      </Modal>
    </section>
  );
}
