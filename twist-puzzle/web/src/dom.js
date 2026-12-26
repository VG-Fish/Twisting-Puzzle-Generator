// Finding the page's own elements. A Part has the properties of every kind of element we look up, so the type check
// (npm run types) still notices a misspelled one.

/** @typedef {HTMLInputElement & HTMLSelectElement & HTMLAnchorElement & HTMLImageElement & HTMLCanvasElement & HTMLDialogElement & HTMLDetailsElement} Part */

/** @param {string} id @returns {Part} */
export const $ = (id) => /** @type {Part} */ (document.getElementById(id));

/** @param {string} selector @returns {Part} */
export const find = (selector) => document.querySelector(selector);

/** @param {string} selector @returns {NodeListOf<Part>} */
export const all = (selector) => document.querySelectorAll(selector);

/** What an event happened to. @param {Event} event @returns {Part} */
export const target = (event) => /** @type {Part} */ (event.target);
