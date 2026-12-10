// Test de la règle du bip d'alerte : sonne seulement quand un compteur augmente
import assert from "node:assert/strict";
import { doitSonner } from "../src/lib/bip.js";

assert.equal(doitSonner(null, { messenger: 3, interesses: 1 }), false, "premier chargement : pas de bip");
assert.equal(doitSonner({ messenger: 3, interesses: 1 }, { messenger: 3, interesses: 1 }), false, "rien de nouveau");
assert.equal(doitSonner({ messenger: 3, interesses: 1 }, { messenger: 4, interesses: 1 }), true, "nouveau message Facebook");
assert.equal(doitSonner({ messenger: 3, interesses: 1 }, { messenger: 3, interesses: 2 }), true, "nouvelle personne intéressée");
assert.equal(doitSonner({ messenger: 3, interesses: 1 }, { messenger: 2, interesses: 1 }), false, "un message traité : pas de bip");
console.log("bip : OK");
