# Rombak Total Desain UI Otomasi Podes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (Native execution chosen — tightly coupled SPA DOM IDs, CSS tokens, and JS interactions across 6 static files). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Completely redesign the Otomasi Podes desktop/web UI into a calm, tactile Tessera/Pouch-inspired unified-sidebar studio with offline-bundled DM Sans, custom solid lunicons-style SVG icons, WCAG 2.2 AA + APCA contrast parity in Light & Dark modes, Emil Kowalski motion laws, zero layout shift, and zero functional regression.

**Architecture:** Replace the stacked topbar + double-sidebar layout with a single `256px` floating left sidebar (`#F8F8F6` light / `#181816` dark, `20px` radius) containing the P1 brand mark, edition chip, quick search, recessed Tessera-style segmented mode switcher (`Beranda`, `Data`, `Desain`, `Susun`), contextual body (workflow list / Data table tree / Desain menu), and pinned 31-tick table progress meter + theme/guide footer. All UI glyphs route through a self-contained `podes/static/js/ikon.js` module; all colors, radii, motion curves, and z-indices route through 3-layer CSS custom properties in `podes/static/css/podes.css`.

**Tech Stack:** Vanilla HTML5, CSS3 (custom properties, grid, `:focus-visible`, `@media (hover: hover)`, `prefers-reduced-motion`), Vanilla JS (`ikon.js`, `podes.js`, `naskah.js`), Flask static serving, PyWebView (`desktop.py`), local `.woff2` DM Sans + IBM Plex Mono, Python `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-27-rombak-total-desain-ui-design.md`

## Global Constraints

- **Offline parity:** Zero CDN URLs for fonts, icons, or scripts; everything bundled under `podes/static/` for PyInstaller packaging.
- **3-layer tokens & contrast:** All colors/fonts flow through `:root` tokens; Light & Dark pairs meet WCAG 2.2 AA (`>=4.5:1` text/meta, `>=3:1` `--garis-input`/icons/focus); zero neutral gray text on `--aksen-lembut`.
- **Two surface levels max:** Never nest bordered white cards inside bordered white cards; concentric radii (`20px -> 12px`, `14px -> 10px`, `16px -> 10px/8px`).
- **Typography & Voice Card:** Bundled variable `DM Sans` (`400/500/600`, dark body `370`), `IBM Plex Mono` strictly for `#HEX`/`{tahun}`/keycaps, `Segoe UI` preserved exclusively inside `.kartu-butir-pt textarea` (`174.2pt`/`152.3pt` × `--pt-skala`); sentence case everywhere; zero eyebrows above headings, zero `!`, zero middle-dot chains (`A · B · C`), real ellipsis `…` (`U+2026`).
- **Motion & CLS:** `0ms` for `Ctrl+K` and keyboard actions; custom `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`; zero `transition: all`, zero `translateX` nav hover, zero `font-weight`/`border-width` changes on hover/active/selected; `overflow-x: clip`, `scrollbar-gutter: stable`.
- **Zero backend regression:** Preserve 100% of `/podes/api/*` endpoints, autosave, Excel paste, undo/redo, drag-drop, live B5 preview, Focus Mode, Practice Mode, and `tests/`.

## Review Focus

1. **Medium desktop `1160px–1259px` & `1280×800` in `#layar-desain` (`Naskah → Penjelasan Teknis`):** Two-column PDF-exact textarea (`174.2pt × 2`) must not clip or trigger horizontal scroll (`overflow-x`), scaling proportionally via `--pt-skala: 0.88` at `1160–1259px` and stacking preview cleanly below `< 1160px`.
2. **Dark mode FOUC & button contrast:** Fresh load on Windows Dark Mode or saved `podes-tema="dark"` must paint `#121210` immediately before stylesheet load, use dark ink (`#161614`) on `--aksen` (`#EC6B2F`) primary buttons (`5.79:1`), and disable drop shadows in favor of lightness steps + top hairlines.
3. **15-slot reorder without drag (WCAG 2.2 AA `dragging-alternative`):** Keyboard/single-pointer users must be able to swap adjacent design slots (`Sampul & Pembatas`) via inline move buttons without dragging.
4. **Sticky header/column focus occlusion (WCAG 2.2 `focus-not-obscured`) & modal focus restoration:** Tabbing/arrowing through Data spreadsheet cells must scroll focused cells clear of sticky `thead` and sticky `Kecamatan` column; closing any modal (`Esc` or button) restores focus to its opener and clears background `inert`.
5. **Zero-data empty states & buried checklist actions:** Opening Data with 0 tables filled renders an actionable empty prompt; opening Susun Buku with incomplete checks exposes direct jump buttons (`Buka Data` / `Buka Desain`) right on the checklist row.

---

### Task 1: Automated UI Guard & Contrast Regression Test Suite

**Files:**
- Create: `tests/test_ui_desain.py`

**Interfaces:**
- Produces: Executable unit tests verifying static asset delivery (`/podes/static/js/ikon.js`, DM Sans `.woff2`), WCAG AA contrast ratios of declared CSS tokens, absence of hard-banned CSS/HTML patterns (`transition: all`, raw HTML entity icon buttons, CDN links, eyebrows), presence of `desktop.py` matched canvas colors, and all core DOM IDs required by `podes.js` & `naskah.js`.

- [ ] **Step 1: Write `tests/test_ui_desain.py` covering static routes, token contrast math, anti-slop CSS/HTML guards, and core DOM contract.**
- [ ] **Step 2: Run `python -m unittest tests/test_ui_desain.py -v` and confirm the new redesign assertions fail against the old UI.**

---

### Task 2: Offline Variable DM Sans Fonts & Custom Solid `lunicons`-Style SVG Icon Library

**Files:**
- Modify: `podes/static/fonts/fonts.css`
- Create: `podes/static/fonts/DMSans-latin.woff2`, `podes/static/fonts/DMSans-latin-ext.woff2`
- Remove unused fonts: `podes/static/fonts/Inter-*.woff2`, `podes/static/fonts/Urbanist-*.woff2`, `podes/static/fonts/BricolageGrotesque-*.woff2`
- Create: `podes/static/js/ikon.js`

**Interfaces:**
- Produces: `window.PodesIkon(nama, ukuran = 18, opsi = {})` returning clean monochrome `24×24` solid SVG strings with `>=1.8px` negative-space cutouts (`fill-rule="evenodd"`), `aria-hidden="true"` by default (or `role="img"` + `aria-label` when standalone), plus `window.PodesIkonDaftar` enumerating all ~28 glyph names for proof-sheet rendering.

- [ ] **Step 1: Download official OFL Google Fonts variable `DM Sans` (`opsz,wght` 300..700, `latin` & `latin-ext` `.woff2`) directly into `podes/static/fonts/`, update `fonts.css` (keeping `IBM Plex Mono`), and remove unused legacy `.woff2` files.**
- [ ] **Step 2: Craft `podes/static/js/ikon.js` with all ~28 bespoke solid rounded `lunicons`-style icons (`beranda`, `data`, `desain`, `susun`, `panduan`, `infografis`, `sampul`, `dekorasi`, `warna`, `kuesioner`, `ringkasan`, `pengantar`, `naskah`, `tim`, `idml`, `cari`, `unggah`, `unduh`, `folder`, `tema-terang`, `tema-gelap`, `tema-sistem`, `latihan`, `undo`, `redo`, `kiri`, `kanan`, `chevron`, `perbesar`, `fokus`, `tutup-fokus`, `edit`, `tutup`, `tambah`, `peringatan`, `cek`, `tukar`, `menu`).**
- [ ] **Step 3: Verify `podes/static/fonts/fonts.css` references only existing local `.woff2` files and `ikon.js` parses cleanly with Node/Python syntax check.**

---

### Task 3: Rebuild `podes/static/index.html` & `podes/static/css/podes.css`

**Files:**
- Modify: `podes/static/index.html`
- Modify: `podes/static/css/podes.css`

**Interfaces:**
- Consumes: `fonts.css`, `ikon.js`, all existing `/podes/api/*` endpoints.
- Produces: Unified floating-sidebar SPA shell (`#sidebarApp`, `#segMode`, `#sidebarBeranda`, `#sidebarData`, `#sidebarDesain`, `#tickBarProgres`, `#btnToggleDrawer`), ultra-clean copy across all 5 screens (`#layar-beranda`, `#layar-data`, `#layar-desain`, `#layar-susun`, `#layar-panduan`), and complete 3-layer CSS token system with Light/Dark parity, concentric radii, 8-state control rules, Emil Kowalski motion tokens, `scroll-margin` sticky protection, and responsive breakpoints (`1259px`, `1159px`, `959px`).

- [ ] **Step 1: Rewrite `podes/static/index.html` with zero-FOUC theme `<script>`, `ikon.js` include, floating sidebar shell, recessed Tessera segmented mode switcher, contextual sidebar panels, 31-tick progress footer, streamlined copy (Voice Card, zero eyebrows, zero redundant subtitles), and preserved functional IDs.**
- [ ] **Step 2: Rewrite `podes/static/css/podes.css` implementing 3-layer tokens, verified WCAG AA/APCA Light + Dark palettes, themed browser surfaces, 2-level surface discipline, floating white active pills, 31-tick progress bar, spreadsheet sticky focus margins, 2-column print-exact `Penjelasan Teknis` + Focus Mode hiding the unified sidebar, Emil Kowalski motion laws, and responsive drawer.**

---

### Task 4: Update `podes/static/js/podes.js`, `podes/static/js/naskah.js`, and `desktop.py`

**Files:**
- Modify: `podes/static/js/podes.js`
- Modify: `podes/static/js/naskah.js`
- Modify: `desktop.py`

**Interfaces:**
- Consumes: `window.PodesIkon` from `ikon.js`, new sidebar DOM IDs from `index.html`.
- Produces: Synchronized contextual sidebar switching (`Beranda/Data/Desain/Susun/Panduan`), 31-tick progress bar rendering, Beranda live status counters, middle-truncated import banner filenames, actionable checklist jump buttons on `Susun Buku`, keyboard/single-pointer adjacent swap buttons on 15 design slots (WCAG 2.2 `dragging-alternative`), modal focus trap & opener focus restoration + `inert` handling, `0ms` instant `Ctrl+K` with `↑`/`↓` roving focus, `>=300ms` delayed busy indicator, responsive mobile drawer toggle, and updated `desktop.py` startup canvas colors (`#EFEFED` / `#121210`).

- [ ] **Step 1: Update `podes/static/js/podes.js` for contextual sidebar panels, `PodesIkon` hydration, 31-tick meter, actionable checklist links, non-drag slot swap controls, modal focus restoration & keyboard roving in `Ctrl+K`, delayed spinner, and streamlined Indonesian microcopy.**
- [ ] **Step 2: Update `podes/static/js/naskah.js` to hydrate `PodesIkon` icons, enforce Voice Card sentence-case labels (removing `TABEL`/`LAMPIRAN 1`/`PERAN #1` ALL-CAPS), and toggle `.fokus-naskah` on `.bingkai-app` so Focus Mode hides the unified sidebar cleanly.**
- [ ] **Step 3: Update `desktop.py` initial `background_color` to `"#121210" if gelap else "#EFEFED"`.**

---

### Task 5: Automated Tests, Browser Visual Inspection (`dpr 2` Light & Dark) & Dual Assessment Polish

**Files:**
- Modify (if polish/revisions needed): `podes/static/css/podes.css`, `podes/static/index.html`, `podes/static/js/podes.js`, `podes/static/js/naskah.js`, `podes/static/js/ikon.js`

**Interfaces:**
- Verifies all unit tests + real rendered browser views across desktop & responsive breakpoints.

- [ ] **Step 1: Run `python -m unittest discover -s tests -v` — verify 100% PASS including `tests/test_ui_desain.py`.**
- [ ] **Step 2: Launch local server (`python desktop.py --server 5196`) and inspect all screens via browser subagent / Playwright at `dpr 2` in both Light and Dark modes (`1440×900`, `1280×800`, `1160×800`, `940×800`), including the `16/20/24px` icon proof sheet and interactive checks (Alex, Jordan, Sam, Riley).**
- [ ] **Step 3: Run Impeccable Dual Assessment (Director Critique → Deterministic Scan) and apply any subtractive REVISE fixes until Verdict = PASS.**
- [ ] **Step 4: Re-run full `python -m unittest discover -s tests` after final polish and confirm clean git status / diff.**
