import { useCallback, useEffect, useState } from "react";
import { MessageCircle, RefreshCw, Smartphone, Trophy } from "lucide-react";
import { useToast } from "@/components/Toast";
import { apiClient, messageErreur } from "@/lib/api";
import { nombre } from "@/lib/format";

// PARTAGE de ShuyahStore par WhatsApp (propriétaire, 09/12/2026) : chaque partage lancé ajoute 1 point au développeur
// (au plus N points comptés par jour, réglé par le serveur) ; seules comptent les installations UNIQUES faites par son lien.
// Le point est attribué par le SERVEUR au moment du clic ; WhatsApp s'ouvre ensuite avec le message prêt à envoyer.
export default function PartageWhatsApp({ compact = false }) {
  const toast = useToast();
  const [etat, setEtat] = useState(null);                  // { code, lien, texte, points, installations, plafond_jour }
  const [occupe, setOccupe] = useState(false);

  const lire = useCallback(async (annonce = false) => {
    if (annonce) toast.info("Actualisation de vos points de partage en cours…");
    try {
      const { data } = await apiClient.get("/dev/partage"); setEtat(data);
      if (annonce) toast.succes(`Points relus : ${data.points} partage(s), ${data.installations} installation(s) par votre lien`);
    } catch (err) { if (annonce) toast.erreur(messageErreur(err, "Points indisponibles")); }
  }, [toast]);
  useEffect(() => { lire(); }, [lire]);

  // Clic : le serveur compte le partage, puis on ouvre WhatsApp avec le texte et le lien personnel
  const partager = async () => {
    setOccupe(true); toast.info("Préparation du partage en cours…");
    try {
      const { data } = await apiClient.post("/dev/partage");
      setEtat((e) => ({ ...(e || {}), ...data }));
      window.open(`https://wa.me/?text=${encodeURIComponent(data.texte)}`, "_blank", "noopener,noreferrer");
      toast.succes(data.compte ? `Partage compté : ${data.points} point(s) au total` : "Partage ouvert, mais la limite de points du jour est atteinte");
    } catch (err) { toast.erreur(messageErreur(err, "Partage impossible")); } finally { setOccupe(false); }
  };

  return (
    <section className={`card space-y-2 ${compact ? "" : "border-emerald-200"}`} data-testid="partage-whatsapp">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-lg font-bold"><MessageCircle className="h-5 w-5 text-emerald-700" aria-hidden="true" />Partager ShuyahStore par WhatsApp</h2>
        <button type="button" className="btn-outline btn-sm" onClick={() => lire(true)} title="Relire mes points"><RefreshCw className="h-4 w-4 text-primary" aria-hidden="true" />Actualiser</button>
      </div>
      <p className="text-sm text-gray-700">Chaque partage compte <b>1 point</b>{etat?.plafond_jour ? ` (jusqu'à ${etat.plafond_jour} par jour)` : ""}. Les installations faites par votre lien, une seule fois par appareil, sont comptées à part.</p>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn-primary" onClick={partager} disabled={occupe} data-testid="partager-whatsapp"><MessageCircle className="h-4 w-4" aria-hidden="true" />{occupe ? "Patientez…" : "Partager par WhatsApp"}</button>
        <span className="inline-flex items-center gap-1 font-semibold tabular-nums text-amber-800" title="Partages comptés"><Trophy className="h-4 w-4" aria-hidden="true" />{nombre(etat?.points || 0)} point{(etat?.points || 0) > 1 ? "s" : ""}</span>
        <span className="inline-flex items-center gap-1 font-semibold tabular-nums text-emerald-800" title="Installations uniques par votre lien"><Smartphone className="h-4 w-4" aria-hidden="true" />{nombre(etat?.installations || 0)} installation{(etat?.installations || 0) > 1 ? "s" : ""} par votre lien</span>
      </div>
    </section>
  );
}
