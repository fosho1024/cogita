import { decider, heureParis } from "./worker.js";
import assert from "node:assert/strict";
const b = { siteDuJour: false, enCours: false, lancementsDuJour: 0, alerteDejaOuverte: false };
assert.equal(decider({ ...b, minutes: 30 }), "rien");                    // 0h30 : trop tôt
assert.equal(decider({ ...b, minutes: 90 }), "lancer");                  // 1h30 : lance
assert.equal(decider({ ...b, minutes: 90, siteDuJour: true }), "rien");  // déjà construit
assert.equal(decider({ ...b, minutes: 200, enCours: true }), "rien");    // collecte en cours
assert.equal(decider({ ...b, minutes: 300, lancementsDuJour: 3 }), "rien"); // 3 essais max
assert.equal(decider({ ...b, minutes: 405 }), "alerte");                 // 6h45 : alerte
assert.equal(decider({ ...b, minutes: 420, alerteDejaOuverte: true }), "rien"); // une seule alerte
assert.equal(decider({ ...b, minutes: 420, enCours: true }), "alerte");  // en cours à 7h = en retard quand même
assert.equal(decider({ ...b, minutes: 490 }), "rien");                   // après 8h : plus rien
assert.deepEqual(heureParis(new Date("2026-12-10T05:45:00Z")), { jour: "2026-12-10", minutes: 405 });
assert.deepEqual(heureParis(new Date("2026-07-10T04:45:00Z")), { jour: "2026-07-10", minutes: 405 });
assert.deepEqual(heureParis(new Date("2026-12-09T23:30:00Z")), { jour: "2026-12-10", minutes: 30 });
console.log("decider + heureParis : 12 cas OK");
