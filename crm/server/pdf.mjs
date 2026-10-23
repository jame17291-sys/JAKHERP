// PDFs from the sandboxed renderer (deploy/pdf/README.md): the CRM's own copy of
// the ERP's offline Chromium service on a network shared only with the CRM. It
// receives a self-contained page (fonts embedded) and returns the PDF.
import { readFileSync } from 'node:fs';

export function createPdfRenderer(env, { fetchImpl = fetch } = {}) {
  const url = env.CRM_PDF_URL;
  if (!url || !env.CRM_PDF_TOKEN_FILE) return null;
  let token;
  try {
    token = readFileSync(env.CRM_PDF_TOKEN_FILE, 'utf8').trim();
  } catch {
    return null;
  }
  if (token.length < 32) return null;
  return async function render(page) {
    const response = await fetchImpl(url, {
      method: 'POST', signal: AbortSignal.timeout(60_000),
      headers: { 'content-type': 'application/json', 'x-jakh-pdf-token': token },
      body: JSON.stringify({ documents: [Buffer.from(page, 'utf8').toString('base64')] }),
    });
    if (!response.ok) throw new Error(`pdf-service-${response.status}`);
    const pdf = Buffer.from((await response.json()).pdfs?.[0] || '', 'base64');
    if (pdf.subarray(0, 5).toString('latin1') !== '%PDF-') throw new Error('pdf-service-invalid');
    return pdf;
  };
}
