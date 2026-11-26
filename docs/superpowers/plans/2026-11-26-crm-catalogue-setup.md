# CRM Catalogue Setup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Client-editable box types, lengths, bunching and pack rates in Settings → Catalogue setup; the catalogue editor uses them as strict dropdowns and auto-fills Packrate.

**Architecture:** One Single doctype `CRM Catalogue Setup` with four child tables replaces the unreleased `CRM Box Type` doctype. A small Python module `upande_crm/catalogue_setup.py` owns seeds, value normalisation and lookups; the import, the buyer-page display, the save API and a patch all go through it. The React editor loads the setup once.

**Tech Stack:** Frappe v16 (Python, doctype JSON), React + Vite SPA in `frontend/`, tests with `FrappeTestCase`.

**Spec:** `docs/superpowers/specs/2026-11-26-crm-catalogue-setup-design.md`

## Global Constraints

- Branch `feature/catalogue-flat-sheet`; commits authored and committed by `ghost-mann <iamaob8@protonmail.com>`, **no Claude co-author line**.
- Seeds, exactly: boxes `Standard Box` (100 × 33 × 20), `1/8th Box`, `Upright Box`, `Cargolite Box`; lengths `35cm 40cm 45cm 50cm 55cm 56cm 60cm 70cm 80cm`; bunching `1`…`30`.
- Volumetric weight = L × W × H ÷ 6000, rounded to 2 dp.
- Migration names: `Standard`→`Standard Box`, `1/8 box`→`1/8th Box`, `60`/`60 cm`→`60cm`, `x25`→`25`.
- Column set and order unchanged (flat-sheet order from 6f208f5). Prices never rewritten.
- Tests: `bench --site webstore.localhost run-tests --app upande_crm --module <module>` (allow_tests is on). Never edit a starter template or the live-data catalogues in e2e.
- `after_install`/`after_migrate` must seed the setup too (install-app skips patches).

## Review Focus

1. Importing a sheet whose length or box isn't in setup (e.g. `57cm`) → the import still returns the lines with normalised values; saving names the bad line and says to add the value in Catalogue setup. (Test in Task 4.)
2. A pack-rate override on a line survives a save/reload and is only replaced when item, length or box changes. (Task 6 manual check.)
3. Old line value not in the lists shows as an extra "(not in setup)" option instead of blanking. (Task 6 manual check.)
4. Removing a box/length from setup that a pack-rate row still uses → setup save refuses with the row named. (Test in Task 1.)
5. Running the patch twice changes nothing the second time. (Test in Task 3.)

---

### Task 1: CRM Catalogue Setup doctype + helpers

**Files:**
- Create: `upande_crm/upande_crm/doctype/crm_catalogue_setup/{__init__.py,crm_catalogue_setup.json,crm_catalogue_setup.py}` (Single, issingle=1, module Upande CRM, System Manager + CRM Manager read/write)
- Create child doctypes (istable=1) under `upande_crm/upande_crm/doctype/`: `crm_catalogue_box_type` (box_name Data reqd, length_cm/width_cm/height_cm Float, volumetric_weight Float read_only), `crm_catalogue_length` (length Data reqd), `crm_catalogue_bunching` (bunch Data reqd), `crm_catalogue_pack_rate` (item Link Item reqd, item_name Data fetch_from item.item_name, length Data reqd, box_type Data reqd, pack_qty Float reqd)
- Create: `upande_crm/catalogue_setup.py`
- Delete: `upande_crm/upande_crm/doctype/crm_box_type/`
- Test: `upande_crm/tests/test_catalogue_setup.py`

**Interfaces — Produces (in `upande_crm/catalogue_setup.py`):**
- `SEED_BOXES: list[dict]`, `SEED_LENGTHS: list[str]`, `SEED_BUNCHING: list[str]` (values above)
- `parse_dims(text) -> tuple[float, float, float] | None` and `volumetric(l, w, h, divisor=6000) -> float` (moved from crm_box_type.py unchanged)
- `ensure_setup() -> None` — fills empty tables with seeds; never touches a table that has rows
- `get_setup() -> dict` — `{"boxes": [{name, length_cm, width_cm, height_cm, volumetric_weight}], "lengths": [str], "bunching": [str], "pack_rates": [{item, item_name, length, box_type, pack_qty}]}`
- `normalise_box(v) -> str`, `normalise_length(v) -> str`, `normalise_bunch(v) -> str` — mapping rules from Global Constraints; case/space-insensitive match to an existing list entry first; unknown values returned trimmed
- `pack_rate(item, length, box_type) -> float | None`
- Controller `validate`: unique box names / lengths / bunches / (item, length, box); pack-rate length and box must be in the lists (message names the row's item); computes volumetric_weight per box.

- [ ] **Step 1: Write failing tests** in `test_catalogue_setup.py` (`tearDown` → `frappe.db.rollback()`):
  - `test_seeds_on_empty`: clear tables, `ensure_setup()` → lengths == SEED_LENGTHS, bunching == `[str(i) for i in range(1, 31)]`, Standard Box volumetric == 11.0.
  - `test_ensure_setup_keeps_edits`: set lengths to `["60cm"]`, `ensure_setup()` → still `["60cm"]`.
  - `test_normalise`: `normalise_box("Standard") == "Standard Box"`, `normalise_box("1/8 box") == "1/8th Box"`, `normalise_length("60") == normalise_length("60 cm") == "60cm"`, `normalise_bunch("x25") == "25"`, `normalise_length("57 cm") == "57cm"`.
  - `test_pack_rate_lookup`: add row (item, "60cm", "Standard Box", 700) → `pack_rate(item, "60cm", "Standard Box") == 700`, other box → `None`.
  - `test_duplicate_pack_rate_rejected` and `test_pack_rate_unknown_length_rejected` → `frappe.ValidationError`.
- [ ] **Step 2: Run, expect FAIL** (module not found).
- [ ] **Step 3: Implement** the doctypes and module; `bench --site webstore.localhost migrate`.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `feat(catalogues): CRM Catalogue Setup — box types, lengths, bunching, pack rates`.

### Task 2: Switch consumers off CRM Box Type

**Files:**
- Modify: `upande_crm/api/catalogue_import.py` (import `parse_dims` from `upande_crm.catalogue_setup`; `ensure_box_types` writes into the setup's box table with the same rule — only size an unsized box, never overwrite a sized one; line `box_type`/`grade`/`bunch` passed through `normalise_*`; `STANDARD` = `"Standard Box"`, `EIGHTH` = `"1/8th Box"`)
- Modify: `upande_crm/api/catalogue_display.py:176-178` — `boxes` from `get_setup()["boxes"]` keyed by name
- Modify: `upande_crm/hooks.py:75` — add `upande_crm.catalogue_setup.ensure_setup` to `after_migrate`; call it from `upande_crm.setup.setup`
- Test: `upande_crm/tests/test_catalogue_import.py`, `test_catalogue_display.py`

**Interfaces — Consumes:** Task 1 helpers.

- [ ] **Step 1: Update tests**: expected names become `"Standard Box"` / `"1/8th Box"`, grades `"60cm"`; `test_box_types_created_once_never_overwritten` asserts against `get_setup()["boxes"]`; display test asserts chargeable weight uses the setup box's volumetric.
- [ ] **Step 2: Run both modules, expect FAIL.**
- [ ] **Step 3: Implement.** `grep -rn "CRM Box Type" upande_crm frontend/src` must return nothing.
- [ ] **Step 4: Run, expect PASS** (plus `test_catalogues`, `test_catalogue_public`, `test_catalogue_model` still green).
- [ ] **Step 5: Commit** `refactor(catalogues): box sizes come from Catalogue setup`.

### Task 3: Migration patch

**Files:**
- Create: `upande_crm/patches/catalogue_setup.py` with `execute()`
- Modify: `upande_crm/patches.txt` (post_model_sync, after `round_catalogue_prices`)
- Test: `upande_crm/tests/test_catalogue_setup.py`

**Behaviour:** `ensure_setup()`; for every `CRM Catalogue Line` run `normalise_*` on box_type/grade/bunch (direct `frappe.db.set_value`, no doc save, so prices/modified untouched — `update_modified=False`); add any normalised value still missing from a list to the end of that list; seed pack rates from distinct (item, grade, box_type) with pack_qty, most recent `modified` catalogue wins, skipping combos already in the table. Also rewrite `box_type`/`grade` inside `CRM Catalogue Mix.items` JSON and `CRM Catalogue Interest Item` rows the same way so mixes and interests still match lines.

- [ ] **Step 1: Failing tests**: `test_patch_migrates_lines` (line `Standard`/`60 cm`/`x25` → `Standard Box`/`60cm`/`25`, prices JSON byte-identical); `test_patch_adds_unknown_values` (`57 cm` → `57cm` appended to lengths); `test_patch_seeds_pack_rates`; `test_patch_idempotent` (second run: no changes to table row counts or line values).
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `feat(catalogues): patch moves old lines onto Catalogue setup values`.

### Task 4: Setup API + strict save check

**Files:**
- Modify: `upande_crm/api/catalogues.py` — add `crm_catalogue_setup_get()` (GET, `_guard()`, returns `get_setup()`) and `crm_catalogue_setup_save(setup)` (POST, manager only via `is_manager()`, replaces the four tables, returns `get_setup()`); in `crm_catalogue_save`, after building rows, check each line's box_type / grade / bunch is in the setup lists (blank allowed) and throw `_("Line {0} ({1}): {2} \"{3}\" is not in Catalogue setup — add it in Settings → Catalogue setup or pick another.")` with idx, item_name, field label, value.
- Test: `upande_crm/tests/test_catalogues.py`

The strict check lives in the API, not the doctype, so the import, patch and existing fixtures (`"60 cm"`, `"x10"`) keep working.

- [ ] **Step 1: Failing tests**: `test_save_rejects_unknown_length` (message contains `57cm` and `Catalogue setup`); `test_save_accepts_setup_values`; `test_setup_save_manager_only` (CRM sales user → `frappe.PermissionError`); `test_setup_get_shape` (keys boxes/lengths/bunching/pack_rates).
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** `feat(catalogues): catalogue setup API; lines must use setup values`.

### Task 5: Settings → Catalogue setup page

**Files:**
- Create: `frontend/src/sections/Settings/CatalogueSetup.jsx`
- Modify: `frontend/src/sections/Settings/index.jsx` (tab key `catalogue-setup`), `frontend/src/nav.js:123` (entry `{ table: 'catalogue-setup', label: 'Catalogue setup' }` between Catalogues and Catalogue templates), `frontend/src/lib/catalogues.js` (`catalogueSetupApi()`, `catalogueSetupSaveApi(setup)`; remove `boxTypesApi`)
- Reuse: `ListEditor` from `Settings/Lists.jsx` (export it) for Lengths and Bunching; `Panel`, `SaveBar` from `parts.jsx`

Panels: Box types (rows: name, L, W, H, read-only volumetric shown live with the same ÷6000 rule), Lengths, Bunching, Pack rates (rows: `LinkSearch doctype="Item" titleFromDescription`, length `<select>`, box `<select>`, number; filter box by crop name). One SaveBar; server error text shown as-is. Non-managers see it read-only.

- [ ] **Step 1:** Build: `cd frontend && npm run build` — expect success.
- [ ] **Step 2:** Manual on webstore.localhost (port 8003) as crm.sales@webstore.test and as Administrator: seeds visible; add `57cm`, save, reload, still there; delete a length a pack rate uses → error names the item.
- [ ] **Step 3: Commit** (source + rebuilt `upande_crm/public/frontend`) `feat(crm): Settings → Catalogue setup`.

### Task 6: Editor dropdowns + pack-rate auto-fill

**Files:**
- Modify: `frontend/src/sections/Catalogues/CatalogueEditor.jsx` (lines 83-85 setup load; 130 `addLine` default `box_type: setup.boxes[0]?.name`; 307/309/319 inputs → `<select>`; 344 datalist removed)

Rules: options = setup list; if the line's current value isn't in it, add `<option>{value} (not in setup)</option>` first. On a change to item/length/box, `setLine` also sets `pack_qty = packRate(item, length, box)` when a rate exists (otherwise leave as is); typing in Packrate is kept. `packRate` is a lookup over `setup.pack_rates`.

- [ ] **Step 1:** `npm run build` — success.
- [ ] **Step 2:** Manual on webstore.localhost CAT-2026-0006: dropdowns show seeds; Aster 60cm + Standard Box fills 700 (after adding that rate); override to 650, save, reload → 650; switch box → auto value replaces it; an old `55 cm` line shows "(not in setup)"; buyer page `/catalogue/c3336180fff140022e47af43` shows box size and chargeable weight.
- [ ] **Step 3:** Full catalogue suite: `run-tests --module` for each `test_catalogue*` and `test_catalogues` — all PASS.
- [ ] **Step 4: Commit** `feat(catalogues): box, length and bunching dropdowns; packrate fills from setup`.
