import React from 'react';
import { createRoot, hydrateRoot } from 'react-dom/client';
import { App } from './App.jsx';
import { resolvePage } from '../scripts/site-routes.mjs';
import './styles.css';
import './redesign.css';
const root = document.getElementById('root');
const embedded = document.getElementById('jakh-page-data');
const initialPage = embedded ? JSON.parse(embedded.textContent) : null;
const expected = resolvePage(location.pathname);
if (!initialPage || !expected || initialPage.id !== expected.id || initialPage.locale !== expected.locale) {
  throw new Error('The rendered page does not match this canonical route.');
}
const app = <React.StrictMode><App initialPage={initialPage}/></React.StrictMode>;
if (root.hasChildNodes()) hydrateRoot(root, app); else createRoot(root).render(app);
