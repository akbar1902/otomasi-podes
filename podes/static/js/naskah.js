/* Otomasi Podes — Editor Naskah Fleksibel, Judul/Catatan Tabel & Cari/Ganti Global */
(function () {
  "use strict";

  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => Array.from(root.querySelectorAll(s));

  const ns = {
    ringkas: null,
    ntab: "penjelasan",
    bagianPt: "umum",
    fokusPt: false,
    ptId: [],
    ptEn: [],
    dpEntri: [],
    labelNilai: {},
    labelPrevMode: "katalog",
    tabelPrevId: "1.1",
    tabelEditId: null,
    tabelEditData: null,
    hasilCari: [],
    kataCariTerakhir: "",
  };

  function pratinjauNaskahAktif(halaman = 1) {
    const a = app();
    if (!a || !a.muatPratinjauNaskah) return;
    if (ns.ntab === "pustaka") {
      a.muatPratinjauNaskah({
        bagian: "pustaka",
        halaman,
        drafFn: () => ({ entri: ns.dpEntri }),
        judul: "Daftar Pustaka",
        pilOpsi: [],
      });
    } else if (ns.ntab === "judul") {
      a.muatPratinjauNaskah({
        bagian: "tabel",
        sub: ns.tabelPrevId || "1.1",
        halaman,
        drafFn: null,
        judul: `Tabel ${ns.tabelPrevId === "lampiran_1" ? "Lampiran 1" : ns.tabelPrevId}`,
        pilOpsi: [],
      });
    } else if (ns.ntab === "label") {
      const m = ns.labelPrevMode || "katalog";
      const bagMap = { katalog: "katalog", tabel: "tabel", lampiran_2: "lampiran_2" };
      const jMap = { katalog: "Katalog (larangan)", tabel: "Tabel 1.1 (catatan & header)", lampiran_2: "Lampiran 2 (judul)" };
      a.muatPratinjauNaskah({
        bagian: bagMap[m] || "katalog",
        sub: m === "tabel" ? "1.1" : "",
        halaman: 1,
        drafFn: () => ({ nilai: ns.labelNilai }),
        judul: jMap[m] || "Pratinjau label",
        pilOpsi: [
          { label: "Katalog", aktif: m === "katalog", klik: () => { ns.labelPrevMode = "katalog"; pratinjauNaskahAktif(1); } },
          { label: "Tabel 1.1", aktif: m === "tabel", klik: () => { ns.labelPrevMode = "tabel"; pratinjauNaskahAktif(1); } },
          { label: "Lamp. 2", aktif: m === "lampiran_2", klik: () => { ns.labelPrevMode = "lampiran_2"; pratinjauNaskahAktif(1); } },
        ],
      });
    } else {
      const bag = ns.bagianPt || "umum";
      const lbl = bag === "umum" ? "Penjelasan Umum" : `Penjelasan Bab ${bag.slice(3)}`;
      a.muatPratinjauNaskah({
        bagian: "penjelasan",
        sub: bag,
        halaman,
        drafFn: () => ({ id: ns.ptId, en: ns.ptEn }),
        judul: lbl,
        pilOpsi: [],
      });
    }
  }

  function app() {
    return window.PodesApp;
  }

  function sorotTeks(teks, kata, peka) {
    const { esc } = app();
    if (!kata) return esc(teks);
    const re = new RegExp(kata.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), peka ? "g" : "gi");
    let out = "";
    let last = 0;
    let m;
    while ((m = re.exec(teks)) !== null) {
      out += esc(teks.slice(last, m.index));
      out += `<mark class="sorot-cari">${esc(m[0])}</mark>`;
      last = m.index + m[0].length;
      if (!m[0].length) break;
    }
    out += esc(teks.slice(last));
    return out;
  }

  async function muatNaskah() {
    const { api, toast } = app();
    try {
      const data = await api("/podes/api/naskah");
      ns.ringkas = data;
      renderPilihBagianPt();
      renderDaftarPustaka(data.daftar_pustaka);
      renderBabEdit(data.bab);
      renderLabelBaku(data.label);
      renderLingkupCari(data.bagian_cari);
      renderTabelNaskah();
      $("#btnCgUrung").hidden = !data.bisa_urung_ganti;
      await muatBagianPt(ns.bagianPt);
    } catch (e) {
      toast(e.message, true);
    }
  }

  // ------------------------------------------------------------------ PENJELASAN TEKNIS
  function renderPilihBagianPt() {
    const sel = $("#pilihBagianPt");
    if (!sel || !ns.ringkas) return;
    sel.innerHTML = ns.ringkas.penjelasan
      .map((p) => {
        const tanda = p.disunting ? " *" : "";
        return `<option value="${app().esc(p.bagian)}" ${p.bagian === ns.bagianPt ? "selected" : ""}>${app().esc(p.judul)}${tanda}</option>`;
      })
      .join("");
  }

  async function muatBagianPt(bagian) {
    const { api, toast } = app();
    ns.bagianPt = bagian || "umum";
    try {
      const data = await api(`/podes/api/naskah/penjelasan/${encodeURIComponent(ns.bagianPt)}`);
      ns.ptId = (data.id || []).map((x) => ({ level: x.level || "item", teks: x.teks || "" }));
      ns.ptEn = (data.en || []).map((x) => ({ level: x.level || "item", teks: x.teks || "" }));
      $("#badgePtStatus").hidden = !data.disunting;
      $("#btnResetPtBagian").hidden = !data.disunting;
      renderPenjelasanPt();
      if (app().state.tabDesainAktif === "naskah" && ns.ntab === "penjelasan") {
        pratinjauNaskahAktif(1);
      }
    } catch (e) {
      toast(e.message, true);
    }
  }

  function hitungNomorPt(arr) {
    let nomor = 0;
    let subIdx = 0;
    return arr.map((item) => {
      if (item.level !== "sub") {
        nomor += 1;
        subIdx = 0;
        return `${nomor}.`;
      }
      const lbl = String.fromCharCode(97 + (subIdx % 26)) + ".";
      subIdx += 1;
      return lbl;
    });
  }

  function buatKartuButirPt(lang, item, idx, arr, lblNo, extraClass = "") {
    const { esc, autoTinggi, jadwalkanPratinjauNaskah } = app();
    const isSub = item.level === "sub";
    const card = document.createElement("div");
    card.className = "kartu-butir-pt" + (lang === "en" ? " lang-en" : " lang-id") + (isSub ? " sub-poin" : "") + (extraClass ? " " + extraClass : "");
    const ik = (n) => (window.PodesIkon ? window.PodesIkon(n, 13) : "");
    card.innerHTML = `
      <span class="no-butir-gutter">${lblNo}</span>
      <div class="isi-butir-wrap">
        <textarea class="auto-tinggi" rows="1" placeholder="${lang === "en" ? "Write sentence…" : "Tulis kalimat…"}">${esc(item.teks || "")}</textarea>
        <div class="aksi-butir-melayang">
          <select data-lvl aria-label="Jenis butir">
            <option value="item" ${!isSub ? "selected" : ""}>Poin utama</option>
            <option value="sub" ${isSub ? "selected" : ""}>Sub-poin</option>
          </select>
          <button type="button" class="btn-mini" data-aksi="naik" title="Naik" aria-label="Geser naik" ${idx === 0 ? "disabled" : ""}>${ik("naik")}</button>
          <button type="button" class="btn-mini" data-aksi="turun" title="Turun" aria-label="Geser turun" ${idx === arr.length - 1 ? "disabled" : ""}>${ik("turun")}</button>
          <button type="button" class="btn-mini" data-aksi="sisip" title="Sisip di bawah" aria-label="Sisip di bawah">${ik("tambah")}</button>
          <button type="button" class="btn-mini bahaya" data-aksi="hapus" title="Hapus" aria-label="Hapus butir">${ik("tutup")}</button>
        </div>
      </div>
    `;
    const ta = card.querySelector("textarea");
    card.querySelector("select[data-lvl]").onchange = (ev) => {
      arr[idx].level = ev.target.value;
      renderPenjelasanPt();
      jadwalkanPratinjauNaskah(250);
    };
    ta.oninput = () => {
      arr[idx].teks = ta.value;
      autoTinggi(ta);
      jadwalkanPratinjauNaskah(450);
    };
    card.querySelector('[data-aksi="naik"]').onclick = () => {
      if (idx <= 0) return;
      const t = arr[idx - 1];
      arr[idx - 1] = arr[idx];
      arr[idx] = t;
      renderPenjelasanPt();
      jadwalkanPratinjauNaskah(250);
    };
    card.querySelector('[data-aksi="turun"]').onclick = () => {
      if (idx >= arr.length - 1) return;
      const t = arr[idx + 1];
      arr[idx + 1] = arr[idx];
      arr[idx] = t;
      renderPenjelasanPt();
      jadwalkanPratinjauNaskah(250);
    };
    card.querySelector('[data-aksi="sisip"]').onclick = () => {
      arr.splice(idx + 1, 0, { level: isSub ? "sub" : "item", teks: "" });
      renderPenjelasanPt();
    };
    card.querySelector('[data-aksi="hapus"]').onclick = () => {
      arr.splice(idx, 1);
      renderPenjelasanPt();
      jadwalkanPratinjauNaskah(250);
    };
    return card;
  }

  function aturModeFokusPt(aktif) {
    ns.fokusPt = !!aktif;
    const bingkai = $("#bingkaiApp");
    if (bingkai) bingkai.classList.toggle("fokus-naskah", ns.fokusPt);
    const layar = $("#layar-desain");
    if (layar) layar.classList.toggle("fokus-naskah", ns.fokusPt);
    const btn = $("#btnFokusPt");
    if (btn) {
      const ik = (n) => (window.PodesIkon ? window.PodesIkon(n, 15) : "");
      btn.setAttribute("aria-pressed", ns.fokusPt ? "true" : "false");
      btn.innerHTML = ns.fokusPt
        ? `<span class="ikon-slot">${ik("tutup-fokus")}</span><span>Tutup fokus</span>`
        : `<span class="ikon-slot">${ik("fokus")}</span><span>Perluas</span>`;
      btn.title = ns.fokusPt ? "Kembali ke tampilan normal (Esc)" : "Perluas editor naskah";
    }
    const sesuaikan = () => $$("#daftarPtPasangan textarea").forEach(app().autoTinggi);
    requestAnimationFrame(() => {
      sesuaikan();
      requestAnimationFrame(sesuaikan);
    });
  }

  function renderPenjelasanPt() {
    const { autoTinggi } = app();
    const wadah = $("#daftarPtPasangan");
    if (!wadah) return;
    wadah.innerHTML = "";
    const noId = hitungNomorPt(ns.ptId);
    const noEn = hitungNomorPt(ns.ptEn);
    const total = Math.max(ns.ptId.length, ns.ptEn.length);
    if (!total) {
      wadah.innerHTML = '<div class="kosong-tengah" style="padding:18px">Belum ada butir. Klik tombol tambah di bawah.</div>';
      return;
    }
    for (let i = 0; i < total; i++) {
      const row = document.createElement("div");
      row.className = "baris-pasangan-pt";
      if (i < ns.ptId.length) {
        row.appendChild(buatKartuButirPt("id", ns.ptId[i], i, ns.ptId, noId[i]));
      } else {
        const empty = document.createElement("div");
        empty.className = "sel-pt-kosong";
        empty.innerHTML = '<button type="button" class="tautan">+ Tambah teks Indonesia</button>';
        empty.querySelector("button").onclick = () => {
          ns.ptId.push({ level: ns.ptEn[i]?.level === "sub" ? "sub" : "item", teks: "" });
          renderPenjelasanPt();
        };
        row.appendChild(empty);
      }
      if (i < ns.ptEn.length) {
        row.appendChild(buatKartuButirPt("en", ns.ptEn[i], i, ns.ptEn, noEn[i], "sel-pt-kanan"));
      } else {
        const empty = document.createElement("div");
        empty.className = "sel-pt-kosong sel-pt-kanan";
        empty.innerHTML = '<button type="button" class="tautan">+ Add English item</button>';
        empty.querySelector("button").onclick = () => {
          ns.ptEn.push({ level: ns.ptId[i]?.level === "sub" ? "sub" : "item", teks: "" });
          renderPenjelasanPt();
        };
        row.appendChild(empty);
      }
      wadah.appendChild(row);
    }
    const sesuaikan = () => $$("textarea", wadah).forEach(autoTinggi);
    sesuaikan();
    requestAnimationFrame(sesuaikan);
  }

  // ------------------------------------------------------------------ DAFTAR PUSTAKA
  function renderDaftarPustaka(info) {
    const { esc, autoTinggi, jadwalkanPratinjauNaskah } = app();
    if (info) {
      ns.dpEntri = (info.entri || []).slice();
      $("#badgeDpStatus").hidden = !info.disunting;
      $("#btnResetDp").hidden = !info.disunting;
    }
    const wadah = $("#daftarDp");
    if (!wadah) return;
    wadah.innerHTML = "";
    ns.dpEntri.forEach((teks, idx) => {
      const card = document.createElement("div");
      card.className = "kartu-dp";
      const ik = (n) => (window.PodesIkon ? window.PodesIkon(n, 13) : "");
      card.innerHTML = `
        <span class="no-butir-gutter">${idx + 1}.</span>
        <div class="isi-butir-wrap">
          <textarea class="auto-tinggi" rows="1" placeholder="Tulis entri daftar pustaka…">${esc(teks)}</textarea>
          <div class="aksi-butir-melayang">
            <button type="button" class="btn-mini" data-aksi="naik" aria-label="Geser naik" ${idx === 0 ? "disabled" : ""}>${ik("naik")}</button>
            <button type="button" class="btn-mini" data-aksi="turun" aria-label="Geser turun" ${idx === ns.dpEntri.length - 1 ? "disabled" : ""}>${ik("turun")}</button>
            <button type="button" class="btn-mini bahaya" data-aksi="hapus">Hapus</button>
          </div>
        </div>
      `;
      const ta = card.querySelector("textarea");
      ta.oninput = () => {
        ns.dpEntri[idx] = ta.value;
        autoTinggi(ta);
        jadwalkanPratinjauNaskah(450);
      };
      card.querySelector('[data-aksi="naik"]').onclick = () => {
        if (idx <= 0) return;
        const t = ns.dpEntri[idx - 1];
        ns.dpEntri[idx - 1] = ns.dpEntri[idx];
        ns.dpEntri[idx] = t;
        renderDaftarPustaka();
        jadwalkanPratinjauNaskah(250);
      };
      card.querySelector('[data-aksi="turun"]').onclick = () => {
        if (idx >= ns.dpEntri.length - 1) return;
        const t = ns.dpEntri[idx + 1];
        ns.dpEntri[idx + 1] = ns.dpEntri[idx];
        ns.dpEntri[idx] = t;
        renderDaftarPustaka();
        jadwalkanPratinjauNaskah(250);
      };
      card.querySelector('[data-aksi="hapus"]').onclick = () => {
        ns.dpEntri.splice(idx, 1);
        renderDaftarPustaka();
        jadwalkanPratinjauNaskah(250);
      };
      wadah.appendChild(card);
    });
    if (!ns.dpEntri.length) {
      wadah.innerHTML = '<div class="kosong-tengah" style="padding:18px">Belum ada entri rujukan.</div>';
    } else {
      const sesuaikan = () => $$("textarea", wadah).forEach(autoTinggi);
      sesuaikan();
      requestAnimationFrame(sesuaikan);
    }
  }

  // ------------------------------------------------------------------ JUDUL BAB & TABEL
  function renderBabEdit(babList) {
    const { api, esc, toast, muatKatalogUlang } = app();
    const wadah = $("#daftarBabEdit");
    if (!wadah || !babList) return;
    wadah.innerHTML = "";
    babList.forEach((b) => {
      const row = document.createElement("div");
      row.className = "baris-bab-edit";
      row.innerHTML = `
        <span class="angka-tabular" style="font-weight:600">Bab ${b.nomor}${b.disunting ? " *" : ""}</span>
        <input type="text" data-f="id" value="${esc(b.judul_id)}" placeholder="Judul Bab (ID)">
        <input type="text" data-f="en" value="${esc(b.judul_en)}" placeholder="Chapter Title (EN)">
        <div class="aksi-butir">
          <button type="button" class="tombol kecil" data-aksi="simpan">Simpan</button>
          ${b.disunting ? '<button type="button" class="btn-mini" data-aksi="reset" title="Kembalikan bawaan">Reset</button>' : ""}
        </div>
      `;
      row.querySelector('[data-aksi="simpan"]').onclick = async () => {
        try {
          await api(`/podes/api/naskah/bab/${b.nomor}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              judul_id: row.querySelector('input[data-f="id"]').value,
              judul_en: row.querySelector('input[data-f="en"]').value,
            }),
          });
          toast(`Judul Bab ${b.nomor} disimpan.`);
          await muatKatalogUlang();
          await muatNaskah();
        } catch (e) { toast(e.message, true); }
      };
      const btnR = row.querySelector('[data-aksi="reset"]');
      if (btnR) {
        btnR.onclick = async () => {
          try {
            await api(`/podes/api/naskah/bab/${b.nomor}/kembalikan`, { method: "POST" });
            toast(`Judul Bab ${b.nomor} dikembalikan ke bawaan.`);
            await muatKatalogUlang();
            await muatNaskah();
          } catch (e) { toast(e.message, true); }
        };
      }
      wadah.appendChild(row);
    });
  }

  function renderTabelNaskah() {
    const { state, esc, subTahun } = app();
    const wadah = $("#daftarTabelNaskah");
    if (!wadah || !state.katalog) return;
    const q = ($("#cariTabelNaskah").value || "").trim().toLowerCase();
    const ed = state.keadaan ? state.keadaan.edisi : 2026;
    const ovrSet = new Set((ns.ringkas && ns.ringkas.tabel_disunting) || []);
    const daftar = state.katalog.tabel.filter((t) => {
      if (!q) return true;
      return t.id.toLowerCase().includes(q) || t.judul_id.toLowerCase().includes(q) || (t.judul_en || "").toLowerCase().includes(q);
    });
    wadah.innerHTML = "";
    daftar.forEach((t) => {
      const diubah = ovrSet.has(t.id) || t.disunting;
      const row = document.createElement("div");
      row.className = "baris-tabel-naskah" + (ns.tabelPrevId === t.id ? " aktif" : "");
      const kode = t.id === "lampiran_1" ? "L.1" : t.id;
      row.innerHTML = `
        <div style="min-width:0">
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
            <span class="mono" style="color:var(--aksen-tinta);font-weight:600">${esc(kode)}</span>
            <b>${esc(subTahun(t.judul_id, ed, t.tahun_offset))}</b>
            ${diubah ? '<span class="badge-ubah">Diubah</span>' : ""}
          </div>
          <small>${esc(subTahun(t.judul_en, ed, t.tahun_offset))}</small>
        </div>
        <button type="button" class="tombol kecil">Edit</button>
      `;
      row.onclick = (ev) => {
        ns.tabelPrevId = t.id;
        $$(".baris-tabel-naskah.aktif", wadah).forEach((el) => el.classList.remove("aktif"));
        row.classList.add("aktif");
        if (ns.ntab === "judul") pratinjauNaskahAktif(1);
        if (ev.target.closest("button")) bukaEditTabel(t.id);
      };
      wadah.appendChild(row);
    });
  }

  // ------------------------------------------------------------------ MODAL EDIT JUDUL/CATATAN/KOLOM TABEL
  async function bukaEditTabel(tabelId) {
    const { api, esc, toast } = app();
    try {
      const data = await api(`/podes/api/naskah/tabel/${encodeURIComponent(tabelId)}`);
      ns.tabelEditId = tabelId;
      ns.tabelEditData = data;
      $("#editTabelKode").textContent = tabelId === "lampiran_1" ? "Lampiran 1" : `Tabel ${tabelId}`;
      $("#editTabelHeading").textContent = `Edit teks ${tabelId === "lampiran_1" ? "Lampiran 1" : "Tabel " + tabelId}`;
      $("#etJudulId").value = data.judul_id || "";
      $("#etJudulEn").value = data.judul_en || "";
      $("#etCatId").value = data.catatan_id || "";
      $("#etCatEn").value = data.catatan_en || "";
      $("#btnResetEditTabel").hidden = !data.disunting;

      const boxKol = $("#daftarKolomEdit");
      boxKol.innerHTML = "";
      (data.kolom || []).forEach((k) => {
        const row = document.createElement("div");
        row.className = "baris-kol-edit";
        row.dataset.kunci = k.kunci;
        row.innerHTML = `
          <span class="mono kol-no">(${k.nomor})</span>
          <input type="text" data-fk="label_id" value="${esc(k.label_id || "")}" placeholder="Label kolom (ID)">
          <input type="text" data-fk="label_en" value="${esc(k.label_en || "")}" placeholder="Column label (EN)">
          <input type="text" data-fk="grup_id" value="${esc(k.grup_id || "")}" placeholder="Grup header (ID, opsional)">
          <input type="text" data-fk="grup_en" value="${esc(k.grup_en || "")}" placeholder="Header group (EN, optional)">
        `;
        boxKol.appendChild(row);
      });
      if (app().bukaModal) app().bukaModal("#modalEditTabel", $("#etJudulId"));
      else $("#modalEditTabel").hidden = false;
    } catch (e) {
      toast(e.message, true);
    }
  }

  async function simpanEditTabel() {
    if (!ns.tabelEditId) return;
    const { api, toast, muatKatalogUlang } = app();
    const kolom = {};
    $$("#daftarKolomEdit .baris-kol-edit").forEach((row) => {
      kolom[row.dataset.kunci] = {
        label_id: row.querySelector('[data-fk="label_id"]').value,
        label_en: row.querySelector('[data-fk="label_en"]').value,
        grup_id: row.querySelector('[data-fk="grup_id"]').value,
        grup_en: row.querySelector('[data-fk="grup_en"]').value,
      };
    });
    try {
      await api(`/podes/api/naskah/tabel/${encodeURIComponent(ns.tabelEditId)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          judul_id: $("#etJudulId").value,
          judul_en: $("#etJudulEn").value,
          catatan_id: $("#etCatId").value,
          catatan_en: $("#etCatEn").value,
          kolom,
        }),
      });
      if (app().tutupModal) app().tutupModal("#modalEditTabel");
      else $("#modalEditTabel").hidden = true;
      toast(`Teks ${ns.tabelEditId === "lampiran_1" ? "Lampiran 1" : "Tabel " + ns.tabelEditId} disimpan.`);
      await muatKatalogUlang();
      if (app().state.layar === "desain") await muatNaskah();
      if (app().state.tabDesainAktif === "naskah" && ns.ntab === "judul") pratinjauNaskahAktif(1);
    } catch (e) {
      toast(e.message, true);
    }
  }

  // ------------------------------------------------------------------ LABEL BAKU
  function renderLabelBaku(info) {
    const { esc } = app();
    if (!info) return;
    ns.labelNilai = { ...(info.nilai || {}) };
    $("#btnResetLabel").hidden = !info.disunting;
    const box = $("#formLabelBaku");
    if (!box) return;
    box.innerHTML = (info.meta || [])
      .map((m) => {
        const val = ns.labelNilai[m.kunci] ?? "";
        const baris = Number(m.baris || 1);
        const ubah = info.disunting_per_kunci && info.disunting_per_kunci[m.kunci];
        const kontrol = baris > 1
          ? `<textarea rows="${baris}" data-lk="${esc(m.kunci)}">${esc(val)}</textarea>`
          : `<input type="text" data-lk="${esc(m.kunci)}" value="${esc(val)}">`;
        return `
          <label class="penuh">
            <span class="label-field">${esc(m.judul)}${ubah ? " *" : ""}</span>
            ${kontrol}
            <small style="color:var(--redup);font-size:12px">${esc(m.ket)}</small>
          </label>
        `;
      })
      .join("");
    $$("[data-lk]", box).forEach((el) => {
      el.oninput = () => {
        ns.labelNilai[el.dataset.lk] = el.value;
        app().jadwalkanPratinjauNaskah(450);
      };
    });
  }

  // ------------------------------------------------------------------ CARI & GANTI GLOBAL
  function renderLingkupCari(daftar) {
    const sel = $("#cgBagian");
    if (!sel || !daftar || sel.options.length) return;
    sel.innerHTML = daftar.map((x) => `<option value="${app().esc(x.kode)}">${app().esc(x.label)}</option>`).join("");
  }

  async function jalankanCariGlobal() {
    const { api, esc, toast } = app();
    const kata = $("#cgCari").value;
    if (!kata) {
      toast("Ketik kata atau kalimat yang ingin dicari.", true);
      return;
    }
    const peka = $("#cgPeka").checked;
    const bagian = $("#cgBagian").value || "semua";
    try {
      const res = await api("/podes/api/naskah/cari", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kata, peka_huruf: peka, bagian }),
      });
      ns.hasilCari = res.hasil || [];
      ns.kataCariTerakhir = kata;
      $("#btnCgUrung").hidden = !res.bisa_urung_ganti;
      const ring = $("#ringkasCg");
      ring.hidden = false;
      ring.textContent = res.total > 0
        ? `Ditemukan ${res.total} kecocokan pada ${res.jumlah_item} bagian naskah.`
        : `Tidak ditemukan kecocokan untuk "${kata}".`;
      $("#btnCgGanti").disabled = !ns.hasilCari.length;
      $("#btnCgPilihSemua").hidden = !ns.hasilCari.length;

      const wadah = $("#daftarHasilCg");
      wadah.innerHTML = "";
      ns.hasilCari.forEach((hit) => {
        const lbl = document.createElement("label");
        lbl.className = "baris-hasil-ganti";
        lbl.innerHTML = `
          <input type="checkbox" checked data-hit-id="${esc(hit.id)}">
          <div style="min-width:0">
            <div class="kepala-hit">
              <b>${esc(hit.lokasi)}</b>
              <span class="chip-kecil">${esc(hit.bagian_label)}</span>
              <span class="chip-kecil mono">${esc(hit.bahasa)}</span>
              <span class="chip-kecil mono">${hit.jumlah}x</span>
            </div>
            <div class="cup-hit">${sorotTeks(hit.cuplikan, kata, peka)}</div>
          </div>
        `;
        wadah.appendChild(lbl);
      });
    } catch (e) {
      toast(e.message, true);
    }
  }

  async function jalankanGantiGlobal() {
    const { api, toast, muatKatalogUlang, muatDesainUlang } = app();
    const pilih_id = $$('#daftarHasilCg input[data-hit-id]:checked').map((el) => el.dataset.hitId);
    if (!pilih_id.length) {
      toast("Pilih minimal satu bagian yang ingin diganti.", true);
      return;
    }
    try {
      const res = await api("/podes/api/naskah/ganti", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          cari: ns.kataCariTerakhir || $("#cgCari").value,
          ganti: $("#cgGanti").value,
          peka_huruf: $("#cgPeka").checked,
          bagian: $("#cgBagian").value || "semua",
          pilih_id,
        }),
      });
      toast(`Berhasil mengganti ${res.diganti} kemunculan pada ${res.item_diubah} bagian.`);
      await Promise.all([muatKatalogUlang(), muatDesainUlang(), muatNaskah()]);
      await jalankanCariGlobal();
    } catch (e) {
      toast(e.message, true);
    }
  }

  // ------------------------------------------------------------------ EVENT BINDING
  function pasangEvent() {
    // Inner subtabs inside Naskah & Teks
    $$("#subtabNaskah button").forEach((b) => {
      b.onclick = () => {
        ns.ntab = b.dataset.ntab;
        $$("#subtabNaskah button").forEach((x) => {
          const aktif = x === b;
          x.classList.toggle("aktif", aktif);
          x.setAttribute("aria-selected", aktif ? "true" : "false");
        });
        $$(".panel-naskah").forEach((p) => { p.hidden = p.dataset.ntab !== b.dataset.ntab; });
        if (b.dataset.ntab !== "penjelasan" && ns.fokusPt) aturModeFokusPt(false);
        if (b.dataset.ntab === "judul") renderTabelNaskah();
        if (b.dataset.ntab === "penjelasan") {
          renderPenjelasanPt();
        } else if (b.dataset.ntab === "pustaka") {
          renderDaftarPustaka();
        }
        requestAnimationFrame(() => $$("#layar-desain textarea").forEach(app().autoTinggi));
        pratinjauNaskahAktif(1);
      };
    });

    $("#pilihBagianPt").onchange = (ev) => muatBagianPt(ev.target.value);
    const btnFokus = $("#btnFokusPt");
    if (btnFokus) btnFokus.onclick = () => aturModeFokusPt(!ns.fokusPt);
    $("#btnTambahPtIdPair").onclick = () => { ns.ptId.push({ level: "item", teks: "" }); renderPenjelasanPt(); };
    $("#btnTambahPtEnPair").onclick = () => { ns.ptEn.push({ level: "item", teks: "" }); renderPenjelasanPt(); };
    $("#btnSimpanPt").onclick = async () => {
      try {
        await app().api(`/podes/api/naskah/penjelasan/${encodeURIComponent(ns.bagianPt)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id: ns.ptId, en: ns.ptEn }),
        });
        app().toast("Penjelasan Teknis disimpan.");
        await muatNaskah();
      } catch (e) { app().toast(e.message, true); }
    };
    $("#btnResetPtBagian").onclick = async () => {
      try {
        await app().api(`/podes/api/naskah/penjelasan/${encodeURIComponent(ns.bagianPt)}/kembalikan`, { method: "POST" });
        app().toast("Bagian Penjelasan Teknis dikembalikan ke bawaan.");
        await muatNaskah();
      } catch (e) { app().toast(e.message, true); }
    };

    // Daftar Pustaka
    $("#btnTambahDp").onclick = () => { ns.dpEntri.push(""); renderDaftarPustaka(); };
    $("#btnSimpanDp").onclick = async () => {
      try {
        const res = await app().api("/podes/api/naskah/pustaka", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ entri: ns.dpEntri }),
        });
        renderDaftarPustaka(res.daftar_pustaka);
        app().toast("Daftar Pustaka disimpan.");
      } catch (e) { app().toast(e.message, true); }
    };
    $("#btnResetDp").onclick = async () => {
      try {
        const res = await app().api("/podes/api/naskah/pustaka/kembalikan", { method: "POST" });
        renderDaftarPustaka(res.daftar_pustaka);
        app().toast("Daftar Pustaka dikembalikan ke bawaan.");
        if (app().state.tabDesainAktif === "naskah" && ns.ntab === "pustaka") pratinjauNaskahAktif(1);
      } catch (e) { app().toast(e.message, true); }
    };

    // Tabel filter + modal
    const tutupEt = () => (app().tutupModal ? app().tutupModal("#modalEditTabel") : ($("#modalEditTabel").hidden = true));
    $("#cariTabelNaskah").oninput = renderTabelNaskah;
    $("#simpanEditTabel").onclick = simpanEditTabel;
    $("#tutupEditTabel").onclick = tutupEt;
    $("#batalEditTabel").onclick = tutupEt;
    $("#modalEditTabel").onclick = (ev) => { if (ev.target.id === "modalEditTabel") tutupEt(); };
    $("#btnResetEditTabel").onclick = async () => {
      if (!ns.tabelEditId) return;
      try {
        await app().api(`/podes/api/naskah/tabel/${encodeURIComponent(ns.tabelEditId)}/kembalikan`, { method: "POST" });
        tutupEt();
        app().toast("Judul, catatan & kolom dikembalikan ke bawaan.");
        await app().muatKatalogUlang();
        if (app().state.layar === "desain") await muatNaskah();
        if (app().state.tabDesainAktif === "naskah" && ns.ntab === "judul") pratinjauNaskahAktif(1);
      } catch (e) { app().toast(e.message, true); }
    };

    // Label Baku
    $("#btnSimpanLabel").onclick = async () => {
      try {
        const res = await app().api("/podes/api/naskah/label", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ nilai: ns.labelNilai }),
        });
        renderLabelBaku(res.label);
        app().toast("Label & kalimat baku disimpan.");
        if (app().state.tabDesainAktif === "naskah" && ns.ntab === "label") pratinjauNaskahAktif(1);
      } catch (e) { app().toast(e.message, true); }
    };
    $("#btnResetLabel").onclick = async () => {
      try {
        const res = await app().api("/podes/api/naskah/label/kembalikan", { method: "POST" });
        renderLabelBaku(res.label);
        app().toast("Label & kalimat baku dikembalikan ke bawaan.");
        if (app().state.tabDesainAktif === "naskah" && ns.ntab === "label") pratinjauNaskahAktif(1);
      } catch (e) { app().toast(e.message, true); }
    };

    // Cari & Ganti Global
    $("#btnCgCari").onclick = jalankanCariGlobal;
    $("#cgCari").onkeydown = (ev) => { if (ev.key === "Enter") { ev.preventDefault(); jalankanCariGlobal(); } };
    $("#btnCgGanti").onclick = jalankanGantiGlobal;
    $("#btnCgPilihSemua").onclick = () => {
      const checks = $$('#daftarHasilCg input[data-hit-id]');
      const semuaAktif = checks.every((c) => c.checked);
      checks.forEach((c) => { c.checked = !semuaAktif; });
      $("#btnCgPilihSemua").textContent = semuaAktif ? "Pilih semua" : "Batal pilih semua";
    };
    $("#btnCgUrung").onclick = async () => {
      try {
        await app().api("/podes/api/naskah/ganti/urungkan", { method: "POST" });
        app().toast("Penggantian global terakhir berhasil diurungkan.");
        await Promise.all([app().muatKatalogUlang(), app().muatDesainUlang(), muatNaskah()]);
        if (ns.kataCariTerakhir) await jalankanCariGlobal();
      } catch (e) { app().toast(e.message, true); }
    };

    // Esc closes edit tabel modal or exits focus mode
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        const m = $("#modalEditTabel");
        if (m && !m.hidden) { tutupEt(); return; }
        if (ns.fokusPt) aturModeFokusPt(false);
      }
    });
  }

  window.PodesNaskah = {
    muat: muatNaskah,
    bukaEditTabel,
    pratinjauAktif: pratinjauNaskahAktif,
    keluarFokus: () => { if (ns.fokusPt) aturModeFokusPt(false); },
  };
  document.addEventListener("DOMContentLoaded", pasangEvent);
})();
