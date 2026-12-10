export const escapeHtml = (value: unknown): string =>
  String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

/**
 * Opens a clean, printable page. All interpolated values must already be escaped with escapeHtml.
 * Returns false if the browser blocked the pop-up.
 */
export const printHtml = (
  title: string,
  bodyHtml: string,
  opts: { lang?: string; printLabel?: string } = {}
): boolean => {
  const win = window.open('', '_blank', 'width=820,height=900');
  if (!win) return false;
  win.document.write(`<!doctype html><html lang="${escapeHtml(opts.lang || 'en')}"><head><meta charset="utf-8"><title>${escapeHtml(title)}</title>
<style>
  body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans Tamil","Noto Sans Devanagari",sans-serif;color:#0f172a;margin:32px;line-height:1.45}
  h1{font-size:20px;margin:0 0 4px} h2{font-size:14px;margin:18px 0 6px;text-transform:uppercase;letter-spacing:.04em;color:#0369a1}
  .muted{color:#64748b;font-size:12px} table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{border:1px solid #cbd5e1;padding:6px 8px;text-align:left;vertical-align:top} th{background:#f1f5f9}
  .card{border:2px solid #0f172a;border-radius:12px;padding:16px;max-width:520px}
  .big{font-size:22px;font-weight:700} .warn{color:#be123c;font-weight:600}
  .brand{display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid #0369a1;padding-bottom:8px;margin-bottom:12px}
  @media print{body{margin:12mm}.noprint{display:none}}
</style></head><body>${bodyHtml}
<p class="noprint" style="margin-top:24px"><button onclick="window.print()">${escapeHtml(opts.printLabel || 'Print')}</button></p>
</body></html>`);
  win.document.close();
  win.focus();
  setTimeout(() => win.print(), 300);
  return true;
};
