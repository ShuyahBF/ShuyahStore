import assert from "node:assert/strict";
import { comparerInstallees } from "../src/lib/controleInstallees.js";

const A = "a".repeat(64), B = "b".repeat(64);
const off = [{ paquet: "com.x", nom: "X", certificats_sha256: [A] }, { paquet: "com.y", nom: "Y", certificats_sha256: [A] }, { paquet: "com.z", nom: "Z", certificats_sha256: [A] }];

// X bonne signature, Y fausse, Z non installée
let r = comparerInstallees(off, { "com.x": [A.toUpperCase()], "com.y": [B] });
assert.equal(r.authentiques.length, 1); assert.equal(r.fausses.length, 1); assert.equal(r.fausses[0].paquet, "com.y");
// signature illisible : jamais « fausse copie » par erreur
r = comparerInstallees(off, { "com.x": [] });
assert.equal(r.fausses.length, 0); assert.equal(r.illisibles.length, 1);
// rien d'installé
r = comparerInstallees(off, {});
assert.deepEqual([r.fausses.length, r.authentiques.length, r.illisibles.length], [0, 0, 0]);
console.log("controleInstallees : OK");
