# CRM Catalogue setup — editable box types, lengths, bunching and pack rates

Date: 2026-11-26 · Branch: `feature/catalogue-flat-sheet` (builds on 6f208f5)

## Why

Marginpar's review sheet ("Marginpar CRM.xlsx", tab *proposed catalogue*) asks for the
catalogue editor's columns to be dropdowns instead of free text, and for Packrate to
fill itself in "from the database" ("packrates are saved in the system"). Live
Marginpar has no stored pack rates: Items only have a `stem` UOM, so the only pack
rates that exist are the ones typed into catalogue lines. The user wants these
values **owned by the client in Settings**, not hard-coded, so Marginpar (or another
client) changes its boxes, lengths and pack rates without a developer.

## Goals

- Settings → **Catalogue setup**: four editable tables, one Save.
  - **Box types** — names only. Seed: Standard Box, 1/8th Box, Upright Box, Cargolite Box.
    **No sizes** (user's decision after review, 2026-11-26): the editor's Box size / Vol.
    weight columns are gone and an import ignores a sheet's Box dimension column and never
    adds box types. (The dimension fields stay on the child doctype, unused.)
  - **Lengths** — ordered list. Seed: 35, 40, 45, 50, 55, 56, 60, 70, 80cm.
  - **Bunching** — ordered list. Seed: 1–30.
  - **Pack rates** — crop (Item) + length + box type → stems per box.
    Seeded from the lines already saved in catalogues.
- Catalogue editor: Box Type, Length and Bunching are **strict dropdowns** of those
  lists (user's choice). Choosing item + length + box fills Packrate from the
  pack-rate table.
- Old catalogue lines are migrated onto the new names (user's choice):
  `Standard`→`Standard Box`, `1/8 box`→`1/8th Box`, `60`/`60 cm`→`60cm`, `x25`→`25`.

## Non-goals / anti-goals

- Columns themselves are **not** configurable (option B, rejected): the column set and
  order stay Marginpar's flat-sheet order from 6f208f5.
- No change to Items, Price Lists or the buyer page beyond the new box names.
- Must not lose or rewrite prices, and must not break the two Live Marginpar
  catalogues or their public links.

## Approaches considered

1. **One Single doctype "CRM Catalogue Setup" with child tables** — chosen. Matches the
   "like Settings" feel, one atomic save, one record to export/copy to another client.
   Trade-off: values are rows, not linkable records (fine: catalogue lines keep box /
   length as text).
2. Separate doctypes per table (keep CRM Box Type, add Length, Pack Rate) — rejected:
   three save paths and a row-by-row Settings page for what are lookup lists.
3. Hard-coded lists in code — rejected by the user ("completely customizable").

## Design

- **Doctype** `CRM Catalogue Setup` (Single, module Upande CRM) with child tables
  `CRM Catalogue Box Type` (box_name, length_cm, width_cm, height_cm, volumetric_weight),
  `CRM Catalogue Length` (length), `CRM Catalogue Bunching` (bunch),
  `CRM Catalogue Pack Rate` (item Link Item, length, box_type, pack_qty).
  Validate: unique names in each list; pack-rate length/box must exist in the lists;
  one row per (item, length, box); volumetric computed server-side.
- **Replaces** the branch's `CRM Box Type` doctype (never deployed). `parse_dims` /
  `volumetric` helpers move to the setup module; `ensure_box_types` in the sheet import
  writes into the setup's box table (same rule: only fills an unsized box).
- **API**: `crm_catalogue_setup_get` (anyone who can edit catalogues) and
  `crm_catalogue_setup_save` (CRM manager). Editor's `boxTypesApi` reads from it.
- **Settings UI**: new Settings tab "Catalogue setup" — panels for Box types (table
  rows), Lengths and Bunching (the existing Lists-style ordered list editor), Pack rates
  (table with item picker by item_name, length and box dropdowns, number). One SaveBar.
- **Editor**: Box / Length / Bunching become `<select>`s. Packrate auto-fills when the
  line's item + length + box match a pack-rate row; it stays editable (an override is
  kept and not overwritten unless item/length/box change). A line whose saved value is
  not in the list shows it as an extra "(not in setup)" option so nothing silently blanks.
- **Server check** on catalogue save: box/length/bunch must be in the setup lists
  (strict), with a clear message naming the line.
- **Patch** (`patches.txt`, post_model_sync): create the setup with seeds if empty;
  migrate line values as listed above; copy any remaining distinct values found on lines
  into the lists (so strict validation never blocks an old catalogue); seed pack rates
  from distinct (item, length, box, pack_qty) on existing lines — most recent wins.
  Also add the seed via `after_install`/`after_migrate` for fresh sites (install skips
  patches).

## My calls (check these)

- Packrate is auto-filled **but still editable** per line.
- Values not in the list on old lines are added to the lists by the patch, not dropped.
- Upright / Cargolite dimensions start blank — Marginpar fills them in Settings.
- Weight per line stays typed (not in the pack-rate table) — say if it should auto-fill too.

## Left to the builder

Exact component split, tests (Python for validate/patch/import; editor behaviour by
hand on webstore.localhost CAT-2026-0006), and the frontend rebuild.
