/* Aplica la apariencia guardada antes de cargar la hoja de estilos. */
(() => {
  'use strict';

  let tema = '';
  try {
    tema = localStorage.getItem('kori-tema') || '';
  } catch {
    // El almacenamiento puede estar bloqueado; usa la preferencia del sistema.
  }

  if (tema !== 'dark' && tema !== 'light') {
    tema = window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  document.documentElement.dataset.theme = tema;
})();
