// Catalogues: price lists shared with buyers by link, and the interest they send
// back (upande_crm/api/catalogues.py, catalogue_import.py).
import { api } from '@shared/api';

const C = 'upande_crm.api.catalogues.';
const json = (v) => JSON.stringify(v);

export const cataloguesApi = () => api(C + 'crm_catalogues', {});
export const catalogueGetApi = (name) => api(C + 'crm_catalogue_get', { name });
export const catalogueSaveApi = (catalogue) => api(C + 'crm_catalogue_save', { catalogue: json(catalogue) });
export const catalogueStatusApi = (name, status) => api(C + 'crm_catalogue_status', { name, status });
export const catalogueDuplicateApi = (name) => api(C + 'crm_catalogue_duplicate', { name });
export const catalogueImportApi = (file_url, currencies, catalogue, template) =>
  api('upande_crm.api.catalogue_import.crm_catalogue_import', {
    file_url, currencies: json(currencies), catalogue: catalogue || '', template: template || '' });
export const templatesApi = () => api(C + 'crm_catalogue_templates', {});
// Catalogue setup: box types, lengths, bunching and pack rates (catalogue_setup.py).
export const catalogueSetupApi = () => api(C + 'crm_catalogue_setup_get', {});
export const catalogueSetupSaveApi = (setup) => api(C + 'crm_catalogue_setup_save', { setup: json(setup) });
// L × W × H ÷ 6000, as catalogue_setup.volumetric.
export const volumetric = (l, w, h) => (l && w && h ? Math.round((l * w * h / 6000) * 100) / 100 : 0);
export const templateGetApi = (name) => api(C + 'crm_catalogue_template_get', { name });
export const templateSaveApi = (template) => api(C + 'crm_catalogue_template_save', { template: json(template) });
export const templateCopyApi = (name, new_name) => api(C + 'crm_catalogue_template_copy', { name, new_name });
export const templateDeleteApi = (name) => api(C + 'crm_catalogue_template_delete', { name });
export const shareOptionsApi = (name, party_type, party) => api(C + 'crm_catalogue_share_options', { name, party_type, party });
export const shareApi = (args) => api(C + 'crm_catalogue_share', args);
export const catalogueLinksApi = (name) => api(C + 'crm_catalogue_links', { name });
export const interestsApi = (args = {}) => api(C + 'crm_catalogue_interests', args);
export const interestGetApi = (name) => api(C + 'crm_catalogue_interest_get', { name });
export const interestStatusApi = (name, status) => api(C + 'crm_catalogue_interest_status', { name, status });
export const makeOpportunityApi = (name) => api(C + 'crm_catalogue_make_opportunity', { name });

export const CATALOGUE_TONE = { Draft: 'bdg-other', Live: 'bdg-good', Closed: 'bdg-bad' };
export const INTEREST_TONE = { New: 'bdg-info', Contacted: 'bdg-warn', Converted: 'bdg-good', Dropped: 'bdg-other' };

// Upload a file through Frappe's standard endpoint; resolves to its file_url.
// Cover images are shown to guests, so they go up public.
export const uploadPublic = (file) => uploadFile(file, false);
export const uploadPrivate = (file) => uploadFile(file, true);

async function uploadFile(file, isPrivate) {
  const { getCsrfToken } = await import('@shared/api');
  const fd = new FormData();
  fd.append('file', file, file.name);
  fd.append('is_private', isPrivate ? '1' : '0');
  fd.append('folder', 'Home');
  const res = await fetch('/api/method/upload_file', {
    method: 'POST', body: fd, credentials: 'same-origin',
    headers: { 'X-Frappe-CSRF-Token': getCsrfToken(), Accept: 'application/json' },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok || !body.message?.file_url) {
    let msg = 'Upload failed';
    try { msg = JSON.parse(JSON.parse(body._server_messages)[0]).message || msg; } catch { /* default */ }
    throw new Error(msg);
  }
  return body.message.file_url;
}

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    window.prompt('Copy this link', text);
    return false;
  }
}
