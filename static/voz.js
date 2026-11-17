/* Selección estricta de voz local al trabajar sin internet. */
(() => {
  'use strict';
  const orden = ['es-CL', 'es-MX', 'es-US', 'es-419', 'es-AR', 'es-ES', 'es'];

  function elegir(voces, sinInternet = false) {
    const candidatas = [...(voces || [])].filter((voz) => !sinInternet || voz.localService === true);
    for (const pref of orden) {
      const voz = candidatas.find((x) => String(x.lang || '').replace('_', '-').startsWith(pref));
      if (voz) return voz;
    }
    return sinInternet ? null : candidatas[0] || null;
  }

  function puedeUsar(voz, sinInternet = false) {
    return !!voz && (!sinInternet || voz.localService === true);
  }

  const api = Object.freeze({ elegir, puedeUsar });
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (typeof window !== 'undefined') window.KoriVoz = api;
})();
