import { useEffect, useMemo, useState } from 'react';
import { useStore } from '../../store';
import Icon from '../../components/Icon';
import LinkSearch from '../../components/LinkSearch';
import { catalogueSetupApi, catalogueSetupSaveApi } from '../../lib/catalogues';
import { ListEditor } from './Lists';
import { Panel, Row, SaveBar, SELECT } from './parts';

// The client's own catalogue vocabulary (docs/superpowers/specs/
// 2026-11-26-crm-catalogue-setup-design.md): box types (no sizes), the
// lengths and bunching the editor offers as dropdowns, and the pack rate for
// each crop + length + box, which fills a line's Packrate. One Save.
const INPUT = 'h-8 rounded-md border border-input bg-transparent px-2 text-[12.5px] outline-none focus:ring-1 focus:ring-ring';
const NUM = `${INPUT} w-[72px] text-right tabular-nums`;
const num = (v) => (v === '' || v == null ? null : Number(v));
const lines = (arr) => (arr || []).join('\n');
const unlines = (text) => String(text || '').split('\n').map((s) => s.trim()).filter(Boolean);

function useSetupForm() {
  const canEdit = useStore((s) => s.orgMeta.can_edit);
  const [saved, setSaved] = useState(null);
  const [draft, setDraft] = useState(null);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');
  useEffect(() => {
    catalogueSetupApi().then((s) => { setSaved(s); setDraft(s); }).catch((e) => setErr(e.message || 'Could not load'));
  }, []);
  async function save() {
    setSaving(true); setErr(''); setOk('');
    try {
      const s = await catalogueSetupSaveApi(draft);
      setSaved(s); setDraft(s); setOk('Saved');
    } catch (e) {
      setErr(e.message || 'Could not save Catalogue setup.'); // keep the draft on screen
    } finally {
      setSaving(false);
    }
  }
  return {
    draft, saved,
    set: (patch) => { setDraft((d) => ({ ...d, ...patch })); setOk(''); setErr(''); },
    reset: () => { setDraft(saved); setErr(''); setOk(''); },
    dirty: JSON.stringify(draft) !== JSON.stringify(saved),
    saving, err, ok, save, canEdit, installed: true, disabled: !canEdit,
  };
}

export default function CatalogueSetup() {
  const form = useSetupForm();
  const d = form.draft;
  const boxNames = useMemo(() => (d?.boxes || []).map((b) => b.name).filter(Boolean), [d?.boxes]);
  const [filter, setFilter] = useState('');
  if (!d) return <div className="crm-empty">{form.err || 'Loading…'}</div>;
  const dis = form.disabled;

  const setRate = (i, patch) => form.set({ pack_rates: d.pack_rates.map((p, n) => (n === i ? { ...p, ...patch } : p)) });
  const addRate = (item, row) => {
    if (!item) return;
    form.set({ pack_rates: [...d.pack_rates, { item, item_name: row?.title || row?.label || item,
      length: d.lengths[0] || '', box_type: boxNames[0] || '', pack_qty: null }] });
  };
  const f = filter.trim().toLowerCase();
  const shown = d.pack_rates.map((p, i) => [p, i]).filter(([p]) => !f || `${p.item_name} ${p.item}`.toLowerCase().includes(f));

  return (
    <div>
      <Panel title="Box types" sub="The boxes a catalogue line can ship in, in the order the editor's Box dropdown lists them">
        <Row label="Box types" help="e.g. Standard Box, 1/8th Box.">
          <ListEditor value={lines(boxNames)} disabled={dis} placeholder="Add a box type…"
            onChange={(v) => form.set({ boxes: unlines(v).map((name) => d.boxes.find((b) => b.name === name) || { name }) })} />
        </Row>
      </Panel>

      <Panel title="Lengths and bunching" sub="The choices in the catalogue editor's Length and Bunching dropdowns, in this order">
        <Row label="Lengths" help="Stem lengths, e.g. 60cm.">
          <ListEditor value={lines(d.lengths)} disabled={dis} placeholder="Add a length, e.g. 65cm…"
            onChange={(v) => form.set({ lengths: unlines(v) })} />
        </Row>
        <Row label="Bunching" help="Stems per bunch.">
          <ListEditor value={lines(d.bunching)} disabled={dis} placeholder="Add a bunching…"
            onChange={(v) => form.set({ bunching: unlines(v) })} />
        </Row>
      </Panel>

      <Panel title="Pack rates" sub="Stems per box for each crop, length and box. Picking those three on a catalogue line fills its Packrate."
        aside={<input className={`${INPUT} w-[200px]`} placeholder="Filter by crop…" value={filter} onChange={(e) => setFilter(e.target.value)} />}>
        <div className="tbl-wrap overflow-x-auto">
          <table className="tbl">
            <thead><tr><th>Crop</th><th>Length</th><th>Box type</th><th className="cell-num">Packrate</th><th /></tr></thead>
            <tbody>
              {shown.length ? shown.map(([p, i]) => (
                <tr key={i}>
                  <td className="text-[12.5px]">{p.item_name || p.item}<span className="ml-1.5 text-ink-mute text-[11px]">{p.item_name && p.item !== p.item_name ? p.item : ''}</span></td>
                  <td><select className={`${SELECT} w-[110px]`} disabled={dis} value={p.length || ''} onChange={(e) => setRate(i, { length: e.target.value })}>
                    {!d.lengths.includes(p.length) && <option value={p.length}>{p.length ? `${p.length} (not in list)` : '—'}</option>}
                    {d.lengths.map((v) => <option key={v}>{v}</option>)}
                  </select></td>
                  <td><select className={`${SELECT} w-[150px]`} disabled={dis} value={p.box_type || ''} onChange={(e) => setRate(i, { box_type: e.target.value })}>
                    {!boxNames.includes(p.box_type) && <option value={p.box_type}>{p.box_type ? `${p.box_type} (not in list)` : '—'}</option>}
                    {boxNames.map((v) => <option key={v}>{v}</option>)}
                  </select></td>
                  <td><input className={NUM} type="number" disabled={dis} value={p.pack_qty ?? ''} onChange={(e) => setRate(i, { pack_qty: num(e.target.value) })} /></td>
                  <td>{!dis && <button type="button" title="Remove pack rate" className="text-ink-3 hover:text-bad"
                    onClick={() => form.set({ pack_rates: d.pack_rates.filter((_, n) => n !== i) })}><Icon name="close" className="text-[16px]" /></button>}</td>
                </tr>
              )) : <tr><td colSpan={5}><div className="crm-empty">{f ? 'No pack rate matches' : 'No pack rates yet — add a crop'}</div></td></tr>}
            </tbody>
          </table>
        </div>
        {!dis && <div className="mt-2"><LinkSearch doctype="Item" titleFromDescription className="w-[280px]" value=""
          onChange={addRate} placeholder="Add a crop — type its name…" /></div>}
        <SaveBar form={form} />
      </Panel>
    </div>
  );
}
