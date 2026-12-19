import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldQuestion, Store, XOctagon } from "lucide-react";

// BANDEAU DE VERDICT (lot 84) : l'état est dit par un PICTOGRAMME, un TITRE et une phrase (jamais par la couleur seule).
const STYLES = {
  authentique: { Picto: CheckCircle2, classe: "border-emerald-300 bg-emerald-50 text-emerald-900" },
  fausse_copie: { Picto: XOctagon, classe: "border-red-400 bg-red-50 text-red-900" },
  dangereuse: { Picto: ShieldAlert, classe: "border-red-400 bg-red-50 text-red-900" },
  inconnue: { Picto: ShieldQuestion, classe: "border-amber-300 bg-amber-50 text-amber-900" },
  play_store: { Picto: Store, classe: "border-blue-300 bg-blue-50 text-blue-900" },
};

export default function BanniereVerdict({ resultat }) {
  const s = STYLES[resultat.verdict] || { Picto: AlertTriangle, classe: "border-gray-300 bg-gray-50 text-gray-900" };
  return (
    <div className={`rounded-xl border-2 p-4 ${s.classe}`} role="status" data-testid={`verdict-${resultat.verdict}`}>
      <p className="flex items-center gap-2 text-lg font-bold"><s.Picto className="h-7 w-7 shrink-0" aria-hidden="true" />{resultat.titre}</p>
      <p className="mt-2 text-sm">{resultat.explication}</p>
      {resultat.droits_de_vol?.length > 0 && resultat.verdict !== "authentique" && (
        <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm">{resultat.droits_de_vol.map((d) => <li key={d}>Elle veut {d}</li>)}</ul>
      )}
      <p className="mt-2 text-sm font-semibold">{resultat.conseil}</p>
    </div>
  );
}
