const assert = require('node:assert/strict');
const { elegir, puedeUsar } = require('../static/voz.js');

const remota = { lang: 'es-CL', localService: false };
const local = { lang: 'es-ES', localService: true };
const idiomaNoEspañol = { lang: 'en-US', localService: true };

assert.equal(elegir([remota, local], true), local, 'sin internet solo debe seleccionar una voz local');
assert.equal(elegir([remota], true), null, 'no debe usar una voz de red cuando falta una local');
assert.equal(puedeUsar(remota, true), false);
assert.equal(puedeUsar(local, true), true);
assert.equal(puedeUsar({ lang: 'es-CL' }, true), false, 'una voz sin indicador local no se admite sin internet');
assert.equal(puedeUsar(remota, false), true, 'en modo conectado se conserva el comportamiento del navegador');
assert.equal(elegir([idiomaNoEspañol], true), null, 'sin voz española local no debe leer una respuesta en una voz incompatible');

console.log('OK: selección de voces locales y bloqueo de voces de red sin internet.');
