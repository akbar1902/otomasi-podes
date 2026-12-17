/* Otomasi Podes — Antarmuka Desktop & Web SPA (tanpa dependensi eksternal) */
(function () {
  "use strict";

  const $ = (s, root = document) => root.querySelector(s);
  const $$ = (s, root = document) => Array.from(root.querySelectorAll(s));

  const state = {
    layar: "beranda",
    keadaan: null,
    katalog: null,
    tabelAktif: null,
    dataTabel: null,
    modeTabel: "isian", // "isian" | "hasil"
    tampilAcuan: false,
    modeDataKanan: "tabel", // "tabel" | "infografis"
    infografis: null,
    desain: null,
    ringkasan: null,
    warnaInfo: null,
    warnaEdit: null,
    slotAktif: "sampul_depan",
    tabDesainAktif: "halaman",
    halKuesionerAktif: 1,
    sedangTukar: false,
    babTerbuka: new Set([1]),
    undoStack: [],
    redoStack: [],
    sebelumEdit: null,
    timerSimpan: null,
    spreadHal: 1, // 1-based page index
    zoomHal: 1,
    tema: localStorage.getItem("podes-tema") || "sistem",
  };

  // ------------------------------------------------------------------ UTILITAS
  function sibuk(on) {
    document.body.classList.toggle("sibuk", !!on);
  }

  let toastTimer = null;
  function toast(pesan, galat = false) {
    const el = $("#toast");
    el.textContent = pesan;
    el.className = "toast" + (galat ? " galat" : "");
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      el.hidden = true;
    }, galat ? 4500 : 2800);
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, opts);
    const ct = res.headers.get("content-type") || "";
    const body = ct.includes("application/json") ? await res.json() : null;
    if (!res.ok) {
      throw new Error((body && body.galat) || `Permintaan gagal (${res.status})`);
    }
    return body;
  }

  function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function subTahun(teks, edisi, offset = 0) {
    return String(teks || "").replace(/\{tahun\}/g, String(edisi + (offset || 0)));
  }

  // ------------------------------------------------------------------ TEMA (SISTEM / TERANG / GELAP)
  const IKON_TEMA = {
    sistem: '<svg viewBox="0 0 24 24"><rect x="3.5" y="4.5" width="17" height="12" rx="2"/><path d="M8.5 20h7M12 16.5V20"/></svg>',
    light: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4.5"/><path d="M12 2.5v2.2M12 19.3v2.2M4.8 4.8l1.6 1.6M17.6 17.6l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.8 19.2l1.6-1.6M17.6 6.4l1.6-1.6"/></svg>',
    dark: '<svg viewBox="0 0 24 24"><path d="M19.5 14.5A7.5 7.5 0 0 1 9.5 4.5a7.5 7.5 0 1 0 10 10Z"/></svg>',
  };

  function terapkanTema(mode, simpan = false) {
    state.tema = mode;
    if (mode === "sistem") {
      document.documentElement.removeAttribute("data-tema");
    } else {
      document.documentElement.setAttribute("data-tema", mode);
    }
    const gelap = mode === "dark" || (mode === "sistem" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    const btn = $("#tombolTema");
    if (btn) {
      btn.innerHTML = IKON_TEMA[mode] || IKON_TEMA.sistem;
      btn.title = `Tema: ${mode === "sistem" ? "ikuti sistem" : mode === "dark" ? "gelap" : "terang"}`;
    }
    if (simpan) {
      try { localStorage.setItem("podes-tema", mode); } catch (e) {}
      fetch("/podes/api/tema", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tema: mode, gelap }),
      }).catch(() => {});
    }
  }

  // ------------------------------------------------------------------ NAVIGASI LAYAR
  function keLayar(nama) {
    state.layar = nama;
    $$(".layar").forEach((el) => { el.hidden = el.id !== `layar-${nama}`; });
    $$("#tahap button").forEach((b) => b.classList.toggle("aktif", b.dataset.layar === nama));
    if (nama === "data") {
      if (!state.tabelAktif && state.modeDataKanan === "tabel" && state.katalog && state.katalog.tabel.length) {
        muatTabel(state.katalog.tabel[0].id);
      } else if (state.modeDataKanan === "infografis") {
        muatInfografis();
      }
    } else if (nama === "desain") {
      muatSemuaDesain();
    } else if (nama === "susun") {
      muatPeriksaDanHasil();
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // ------------------------------------------------------------------ MUAT KEADAAN & KATALOG
  async function muatAwal() {
    sibuk(true);
    try {
      const [keadaan, katalog, versi] = await Promise.all([
        api("/podes/api/keadaan"),
        api("/podes/api/katalog"),
        api("/podes/api/versi"),
      ]);
      state.keadaan = keadaan;
      state.katalog = katalog;
      $("#statBerandaVersi").textContent = `v${versi.versi}`;
      perbaruiHeaderKeadaan();
      gambarPohonBab();
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  function perbaruiHeaderKeadaan() {
    const k = state.keadaan;
    if (!k) return;
    const ed = k.edisi;
    $("#navEdisi").textContent = String(ed);
    $("#berandaEdisi").textContent = String(ed);
    $("#berandaWilayah").textContent = `BPS ${(k.wilayah.nama_kab_lengkap || "KABUPATEN BELITUNG").toUpperCase()}`;
    $("#judulData").textContent = `Data Podes ${ed}`;
    $("#judulDesain").textContent = `Desain Publikasi ${ed}`;
    $("#judulSusun").textContent = `Susun Publikasi ${ed}`;
    $("#katEdisiLabel").textContent = String(ed);

    const nKec = (k.wilayah.kecamatan || []).length;
    $("#metaData").textContent = `62 tabel utama + Lampiran 1 · ${nKec} kecamatan (${k.wilayah.nama_kab || "Belitung"})`;
    $("#specTerisi").textContent = `${k.progres.tabel_lengkap}/62 tabel (${k.progres.persen}%)`;
    $("#statBerandaProgres").textContent = `${k.progres.tabel_lengkap} / 62 tabel lengkap`;

    // Pita mode latihan
    $("#pitaLatihan").hidden = !k.latihan;
    if (!k.latihan) $("#panelLatihan").hidden = true;

    // Banner impor terakhir
    const imp = k.progres.impor_terakhir;
    const banner = $("#bannerImpor");
    if (imp) {
      const labelJenis = imp.jenis === "mentah"
        ? `Data Mentah (${imp.format}, skema ${imp.skema}, ${imp.jumlah_desa} desa/kelurahan)`
        : imp.jenis === "latihan"
        ? "Data Contoh Ruang Latihan (aman untuk uji coba)"
        : `Excel Olahan SPSS (${imp.mode}, ${imp.tabel_terbaca} tabel terbaca)`;
      banner.innerHTML = `<span><b>Sumber aktif edisi ${ed}:</b> ${esc(labelJenis)}</span><span class="mono">${esc((imp.berkas || []).join(", "))}</span>`;
      banner.hidden = false;
    } else {
      banner.hidden = true;
    }

    // Refresh sampul beranda
    $("#gambarSampulBeranda").src = `/podes/api/desain/pratinjau/sampul_depan?lebar=480&t=${Date.now()}`;
  }

  // ------------------------------------------------------------------ 01 DATA: POHON BAB & EDITOR TABEL
  function gambarPohonBab() {
    const kat = state.katalog;
    const prog = state.keadaan && state.keadaan.progres;
    if (!kat || !prog) return;
    const q = ($("#cariTabel").value || "").trim().toLowerCase();
    const wadah = $("#pohonBab");
    wadah.innerHTML = "";

    const semuaGrup = [
      ...kat.bab.map((b) => ({
        nomor: b.nomor,
        judul: `Bab ${b.nomor}. ${b.judul_id}`,
        tabel: kat.tabel.filter((t) => t.bab === b.nomor),
      })),
      {
        nomor: 0,
        judul: "Lampiran 1 — Cakupan",
        tabel: kat.tabel.filter((t) => t.bab === 0),
      },
    ];

    semuaGrup.forEach((g) => {
      const cocok = g.tabel.filter((t) => {
        if (!q) return true;
        return t.id.toLowerCase().includes(q) || t.judul_id.toLowerCase().includes(q) || g.judul.toLowerCase().includes(q);
      });
      if (!cocok.length) return;

      const pb = prog.per_bab[String(g.nomor)] || { tabel_lengkap: 0, jumlah_tabel: g.tabel.length };
      const terbuka = !!q || state.babTerbuka.has(g.nomor);
      const wrap = document.createElement("div");
      wrap.className = "grup-bab";

      const head = document.createElement("button");
      head.type = "button";
      head.className = "kepala-bab";
      head.innerHTML = `<span>${esc(g.judul)}</span><span class="prog-bab ${pb.tabel_lengkap === pb.jumlah_tabel && pb.jumlah_tabel > 0 ? "penuh" : ""}">${pb.tabel_lengkap}/${pb.jumlah_tabel}</span>`;
      head.onclick = () => {
        if (state.babTerbuka.has(g.nomor)) state.babTerbuka.delete(g.nomor);
        else state.babTerbuka.add(g.nomor);
        gambarPohonBab();
      };
      wrap.appendChild(head);

      if (terbuka) {
        const list = document.createElement("div");
        list.className = "daftar-tabel-bab";
        cocok.forEach((t) => {
          const st = prog.per_tabel[t.id] || { terisi: 0, total: 1, lengkap: false };
          const clsSt = st.lengkap ? "penuh" : st.terisi > 0 ? "sebagian" : "";
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "item-tabel" + (state.modeDataKanan === "tabel" && state.tabelAktif === t.id ? " aktif" : "");
          btn.innerHTML = `<span class="no-t">${esc(t.id === "lampiran_1" ? "L.1" : t.id)}</span><span>${esc(subTahun(t.judul_id, state.keadaan.edisi, t.tahun_offset))}</span><i class="titik-st ${clsSt}"></i>`;
          btn.onclick = () => {
            state.modeDataKanan = "tabel";
            $("#pilihInfografis").classList.remove("aktif");
            muatTabel(t.id);
          };
          list.appendChild(btn);
        });
        wrap.appendChild(list);
      }
      wadah.appendChild(wrap);
    });
  }

  async function muatTabel(tabelId) {
    state.tabelAktif = tabelId;
    state.modeDataKanan = "tabel";
    state.undoStack = [];
    state.redoStack = [];
    perbaruiTombolUndo();
    $("#viewTabel").hidden = false;
    $("#viewInfografis").hidden = true;
    $("#pilihInfografis").classList.remove("aktif");

    const tMeta = state.katalog.tabel.find((x) => x.id === tabelId);
    if (tMeta) state.babTerbuka.add(tMeta.bab);
    gambarPohonBab();

    try {
      const data = await api(`/podes/api/tabel/${encodeURIComponent(tabelId)}`);
      state.dataTabel = data;
      renderGridTabel();
    } catch (e) {
      toast(e.message, true);
    }
  }

  function renderGridTabel() {
    const d = state.dataTabel;
    if (!d) return;
    const m = d.meta;
    const ed = d.edisi;
    const babObj = state.katalog.bab.find((b) => b.nomor === m.bab);
    $("#edBab").textContent = babObj ? `BAB ${babObj.nomor} · TABEL ${m.id}` : "LAMPIRAN 1";
    $("#edJudul").textContent = subTahun(m.judul_id, ed, m.tahun_offset);
    $("#edJudulEn").textContent = subTahun(m.judul_en, ed, m.tahun_offset);
    $("#infoTabelKaki").textContent = `${d.terisi} / ${d.total_sel} sel terisi · sumber: ${d.sumber || "belum diisi"}`;
    $("#catatanTabelKaki").textContent = m.catatan_id || "";

    const cols = m.kolom;
    const adaGrup = cols.some((c) => c.grup_id);
    const isHasil = state.modeTabel === "hasil";
    let html = '<table class="grid-tabel"><thead>';

    if (adaGrup) {
      html += "<tr><th rowspan='2'>Kecamatan</th>";
      let i = 0;
      while (i < cols.length) {
        if (!cols[i].grup_id) {
          html += `<th rowspan="2">${esc(cols[i].label_id)}<br><small>(${cols[i].nomor})</small></th>`;
          i++;
        } else {
          let j = i + 1;
          while (j < cols.length && cols[j].grup_id === cols[i].grup_id) j++;
          html += `<th colspan="${j - i}">${esc(cols[i].grup_id)}</th>`;
          i = j;
        }
      }
      html += "</tr><tr>";
      cols.forEach((c) => {
        if (c.grup_id) html += `<th>${esc(c.label_id)}<br><small>(${c.nomor})</small></th>`;
      });
      html += "</tr>";
    } else {
      html += "<tr><th>Kecamatan</th>";
      cols.forEach((c) => {
        html += `<th>${esc(c.label_id)}<br><small>(${c.nomor})</small></th>`;
      });
      html += "</tr>";
    }
    html += "</thead><tbody>";

    d.kecamatan.forEach((kec, rIdx) => {
      html += `<tr><td class="kol-kec">${esc(kec.nama)}</td>`;
      cols.forEach((c, cIdx) => {
        const val = d.nilai[kec.kode] ? d.nilai[kec.kode][c.kunci] : null;
        const fmt = d.terformat.kecamatan[kec.kode] ? d.terformat.kecamatan[kec.kode][c.kunci] : "";
        const acVal = d.acuan && d.acuan.terformat.kecamatan[kec.kode] ? d.acuan.terformat.kecamatan[kec.kode][c.kunci] : "";
        const acHtml = state.tampilAcuan && acVal ? `<span class="acuan-kecil">${d.acuan.tahun}: ${esc(acVal)}</span>` : "";

        if (isHasil) {
          html += `<td class="sel-bps">${esc(fmt || "–")}${acHtml}</td>`;
        } else if (c.hitung) {
          html += `<td class="sel-hitung" data-calc="${kec.kode}:${c.kunci}">${esc(fmt || "–")}${acHtml}</td>`;
        } else {
          const isiStr = val === null || val === undefined ? "" : String(val);
          html += `<td class="sel-input"><input type="text" inputmode="decimal" data-r="${rIdx}" data-c="${cIdx}" data-kec="${kec.kode}" data-kol="${c.kunci}" value="${esc(isiStr)}" placeholder="–">${acHtml}</td>`;
        }
      });
      html += "</tr>";
    });

    // Baris Total Kabupaten
    html += `<tr class="baris-total"><td>${esc(d.wilayah.nama_kab || "Belitung")}</td>`;
    cols.forEach((c) => {
      const tf = d.terformat.total ? d.terformat.total[c.kunci] : "";
      html += `<td data-total="${c.kunci}">${esc(tf || "–")}</td>`;
    });
    html += "</tr></tbody></table>";

    const wadah = $("#wadahGrid");
    wadah.innerHTML = html;

    // Pasang handler fokus (snapshot pra-ubah untuk Undo), input & paste blok Excel (Ctrl+V)
    if (!isHasil) {
      $$("input[data-kec]", wadah).forEach((inp) => {
        inp.addEventListener("focus", () => { state.sebelumEdit = snapshotIsian(); });
        inp.addEventListener("input", () => jadwalkanSimpanSel(inp));
        inp.addEventListener("paste", (ev) => tanganiTempelExcel(ev, inp));
        inp.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter") {
            ev.preventDefault();
            const next = wadah.querySelector(`input[data-r="${Number(inp.dataset.r) + 1}"][data-c="${inp.dataset.c}"]`);
            if (next) next.focus();
          }
        });
      });
    }
  }

  function snapshotIsian() {
    const out = {};
    $$("#wadahGrid input[data-kec]").forEach((inp) => {
      out[`${inp.dataset.kec}|${inp.dataset.kol}`] = inp.value;
    });
    return out;
  }

  function terapkanSnapshot(snap) {
    $$("#wadahGrid input[data-kec]").forEach((inp) => {
      const k = `${inp.dataset.kec}|${inp.dataset.kol}`;
      if (k in snap) inp.value = snap[k];
    });
    state.sebelumEdit = snapshotIsian();
    simpanTabelSekarang();
  }

  function perbaruiTombolUndo() {
    $("#btnUndo").disabled = state.undoStack.length === 0;
    $("#btnRedo").disabled = state.redoStack.length === 0;
  }

  function jadwalkanSimpanSel(inp) {
    if (state.sebelumEdit) {
      state.undoStack.push(state.sebelumEdit);
      if (state.undoStack.length > 40) state.undoStack.shift();
      state.sebelumEdit = null;
      state.redoStack = [];
      perbaruiTombolUndo();
    }
    setStatusSimpan("menyimpan", "Menyimpan...");
    clearTimeout(state.timerSimpan);
    state.timerSimpan = setTimeout(simpanTabelSekarang, 420);
  }

  function perbaruiGridDiTempat() {
    const d = state.dataTabel;
    if (!d) return;
    $("#infoTabelKaki").textContent = `${d.terisi} / ${d.total_sel} sel terisi · sumber: ${d.sumber || "belum diisi"}`;
    const wadah = $("#wadahGrid");
    $$("td[data-calc]", wadah).forEach((td) => {
      const [kc, kk] = td.dataset.calc.split(":");
      const fmt = d.terformat && d.terformat.kecamatan[kc] ? d.terformat.kecamatan[kc][kk] : "";
      const acEl = td.querySelector(".acuan-kecil");
      td.textContent = fmt || "–";
      if (acEl) td.appendChild(acEl);
    });
    $$("tr.baris-total td[data-total]", wadah).forEach((td) => {
      const kk = td.dataset.total;
      const tf = d.terformat && d.terformat.total ? d.terformat.total[kk] : "";
      td.textContent = tf || "–";
    });
  }

  function tanganiTempelExcel(ev, inpAwal) {
    const teks = (ev.clipboardData || window.clipboardData).getData("text");
    if (!teks || (!teks.includes("\t") && !teks.includes("\n"))) return;
    ev.preventDefault();
    state.undoStack.push(snapshotIsian());
    state.redoStack = [];
    perbaruiTombolUndo();

    const barisList = teks.replace(/\r/g, "").split("\n").filter((r, idx, arr) => r !== "" || idx < arr.length - 1);
    const r0 = Number(inpAwal.dataset.r);
    const editableCols = state.dataTabel.meta.kolom.map((c, idx) => ({ idx, hitung: !!c.hitung })).filter((x) => !x.hitung);
    const posMulai = editableCols.findIndex((x) => x.idx === Number(inpAwal.dataset.c));
    if (posMulai < 0) return;

    barisList.forEach((br, dr) => {
      const selList = br.split("\t");
      selList.forEach((val, dc) => {
        const targetCol = editableCols[posMulai + dc];
        if (!targetCol) return;
        const el = $(`#wadahGrid input[data-r="${r0 + dr}"][data-c="${targetCol.idx}"]`);
        if (el) el.value = val.trim();
      });
    });
    simpanTabelSekarang();
  }

  function setStatusSimpan(cls, teks) {
    const el = $("#statusSimpan");
    el.className = "status-simpan mono" + (cls ? ` ${cls}` : "");
    el.lastElementChild.textContent = teks;
  }

  async function simpanTabelSekarang() {
    if (!state.tabelAktif) return;
    const baris = {};
    $$("#wadahGrid input[data-kec]").forEach((inp) => {
      const kc = inp.dataset.kec;
      const kk = inp.dataset.kol;
      baris[kc] = baris[kc] || {};
      baris[kc][kk] = inp.value.trim();
    });
    try {
      const res = await api(`/podes/api/tabel/${encodeURIComponent(state.tabelAktif)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ baris }),
      });
      state.dataTabel.nilai = res.tabel.nilai;
      state.dataTabel.total = res.tabel.total;
      state.dataTabel.terformat = res.tabel.terformat;
      state.dataTabel.terisi = res.tabel.terisi;
      state.dataTabel.kosong = res.tabel.kosong;
      state.dataTabel.sumber = res.tabel.sumber;
      state.keadaan.progres = res.progres;
      perbaruiHeaderKeadaan();
      gambarPohonBab();
      if (state.modeTabel === "hasil") renderGridTabel();
      else perbaruiGridDiTempat();
      state.sebelumEdit = snapshotIsian();
      setStatusSimpan("", "Tersimpan");
    } catch (e) {
      setStatusSimpan("gagal", "Gagal simpan");
      toast(e.message, true);
    }
  }

  // ------------------------------------------------------------------ INFOGRAFIS CANVA BAB 1-11
  async function muatInfografis() {
    state.modeDataKanan = "infografis";
    $("#viewTabel").hidden = true;
    $("#viewInfografis").hidden = false;
    $("#pilihInfografis").classList.add("aktif");
    gambarPohonBab();
    try {
      const data = await api("/podes/api/infografis");
      state.infografis = data;
      const sumberTxt = data.sumber === "mentah"
        ? "100% indikator terhitung lengkap dari data mikro mentah Podes. Klik 'Salin Bab' untuk menempel ke Canva."
        : "Indikator utama terhitung otomatis dari 62 tabel. Unggah data mentah (.xlsx/.dbf) untuk melengkapi indikator bertanda khusus.";
      $("#ketSumberInfografis").textContent = sumberTxt;
      $("#subInfografis").textContent = data.sumber === "mentah" ? "Lengkap 100% (data mentah)" : "Dari 62 tabel";

      const grid = $("#gridInfografis");
      grid.innerHTML = "";
      data.bab.forEach((b) => {
        const card = document.createElement("div");
        card.className = "kartu-info";
        const daftarItem = b.item || b.metrik || [];
        const judulBab = b.judul || b.judul_id || "";
        const itemsHtml = daftarItem
          .map((m) => {
            const valHtml = m.butuh_mentah
              ? '<span class="m-mentah">Perlu data mentah</span>'
              : `<span class="m-val">${esc(m.nilai_teks)}${m.persen ? ` (${esc(m.persen)})` : ""}</span>`;
            return `<li><span>${esc(m.label)}</span>${valHtml}</li>`;
          })
          .join("");
        card.innerHTML = `
          <div class="kartu-info-head">
            <b>Bab ${b.nomor}. ${esc(judulBab)}</b>
            <button type="button" class="pil kecil-pil">Salin Bab</button>
          </div>
          <ul class="daftar-metrik">${itemsHtml}</ul>
        `;
        card.querySelector("button").onclick = async () => {
          try {
            await navigator.clipboard.writeText(b.teks_salin);
            toast(`Angka Infografis Bab ${b.nomor} disalin ke papan klip.`);
          } catch (e) {
            toast("Gagal menyalin ke papan klip.", true);
          }
        };
        grid.appendChild(card);
      });
    } catch (e) {
      toast(e.message, true);
    }
  }

  // ------------------------------------------------------------------ UNGGAH DATA (MENTAH / SPSS)
  async function unggahBerkasData(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    sibuk(true);
    try {
      const res = await api("/podes/api/unggah-data", { method: "POST", body: fd });
      const r = res.ringkasan_impor;
      toast(
        res.jenis === "mentah"
          ? `Data mentah berhasil diolah (${r.jumlah_desa} desa/kelurahan → ${r.tabel_terbaca} tabel + Infografis 100%).`
          : `Excel SPSS berhasil dibaca (${r.tabel_terbaca} tabel, mode ${r.mode}).`
      );
      await muatAwal();
      if (state.layar !== "data") keLayar("data");
      if (state.modeDataKanan === "infografis") muatInfografis();
      else muatTabel(state.tabelAktif || "1.1");
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  // ------------------------------------------------------------------ 02 DESAIN
  async function muatSemuaDesain() {
    sibuk(true);
    try {
      const [desain, ringkasan, warnaInfo] = await Promise.all([
        api("/podes/api/desain"),
        api("/podes/api/ringkasan"),
        api("/podes/api/warna"),
      ]);
      state.desain = desain;
      state.ringkasan = ringkasan;
      state.warnaInfo = warnaInfo;
      state.warnaEdit = { ...warnaInfo.palet };
      renderTabHalaman();
      renderTabKuesioner();
      renderTabRingkasan();
      renderTabPengantar();
      renderTabTimKatalog();
      renderTabWarna();
      renderTabIdml();
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  function setPratinjauDesain(slot, label, halaman = 1) {
    $("#labelPratinjauDesain").textContent = `PRATINJAU ${label.toUpperCase()}`;
    const qHal = halaman > 1 ? `&halaman=${encodeURIComponent(halaman)}` : "";
    $("#imgPratinjauDesain").src = `/podes/api/desain/pratinjau/${encodeURIComponent(slot)}?lebar=480${qHal}&t=${Date.now()}`;
  }

  function renderTabHalaman() {
    const d = state.desain;
    if (!d) return;
    const grid = $("#gridSlot");
    grid.innerHTML = "";
    const ts = Date.now();

    d.daftar_slot.forEach((s) => {
      const info = d.halaman[s.kode];
      const card = document.createElement("div");
      card.className = "kartu-slot" + (state.slotAktif === s.kode ? " aktif" : "");
      card.dataset.slot = s.kode;
      card.draggable = true;
      card.title = "Klik untuk pratinjau · Seret ke kartu lain untuk menukar posisi";
      card.innerHTML = `
        <div class="slot-kertas" data-tujuan="Tukar posisi">
          <img src="/podes/api/desain/pratinjau/${s.kode}?lebar=260&t=${ts}" alt="${esc(s.label)}" draggable="false">
        </div>
        <b>${esc(s.label)}</b>
        <div class="slot-aksi">
          <label class="tautan">Ganti<input type="file" accept=".png,.jpg,.jpeg,.pdf" hidden></label>
          ${info && info.kustom ? '<button type="button" class="tautan hapus-slot">Reset</button>' : '<span class="mono" style="color:var(--halus)">bawaan</span>'}
        </div>
      `;
      card.addEventListener("click", (ev) => {
        if (ev.target.closest("label") || ev.target.closest("button") || ev.target.tagName === "INPUT") return;
        state.slotAktif = s.kode;
        $$(".kartu-slot.aktif", grid).forEach((el) => el.classList.remove("aktif"));
        card.classList.add("aktif");
        setPratinjauDesain(s.kode, s.label);
      });

      card.querySelector('input[type="file"]').onchange = (ev) => {
        const f = ev.target.files[0];
        if (f) unggahSlot(s.kode, f);
      };
      const btnHapus = card.querySelector(".hapus-slot");
      if (btnHapus) btnHapus.onclick = () => hapusSlot(s.kode);
      grid.appendChild(card);
    });
  }

  function renderTabKuesioner() {
    const d = state.desain;
    if (!d) return;
    const ku = d.kuesioner || {};
    const statusLabel = ku.kustom ? "kustom" : "bawaan";
    $("#ketKuesioner").textContent = ku.ada
      ? `Aktif (${statusLabel}): ${ku.nama} — ${ku.jumlah_halaman} halaman. Seluruh ${ku.jumlah_halaman} halaman disisipkan otomatis ke buku PDF${ku.jumlah_halaman > 11 ? " (IDML menautkan hal. 1–11)." : " dan IDML."}`
      : "Belum ada PDF Kuesioner. Unggah berkas PDF kuesioner di bawah ini.";
    $("#hapusKuesioner").hidden = !ku.kustom;

    const grid = $("#gridKuesioner");
    if (!grid) return;
    grid.innerHTML = "";
    const n = ku.jumlah_halaman || 0;
    if (!ku.ada || n <= 0) return;
    if (state.halKuesionerAktif > n) state.halKuesionerAktif = 1;
    const ts = Date.now();
    for (let i = 1; i <= n; i++) {
      const card = document.createElement("div");
      card.className = "kartu-kues" + (state.halKuesionerAktif === i ? " aktif" : "");
      card.innerHTML = `
        <img src="/podes/api/desain/pratinjau/kuesioner?lebar=220&halaman=${i}&t=${ts}" alt="Kuesioner Hal ${i}" loading="lazy">
        <span class="mono">Halaman ${i}</span>
      `;
      card.addEventListener("click", () => {
        state.halKuesionerAktif = i;
        $$(".kartu-kues.aktif", grid).forEach((el) => el.classList.remove("aktif"));
        card.classList.add("aktif");
        setPratinjauDesain("kuesioner", `Kuesioner — Halaman ${i} / ${n}`, i);
      });
      grid.appendChild(card);
    }
  }

  async function unggahSlot(slot, file) {
    const fd = new FormData();
    fd.append("file", file);
    sibuk(true);
    try {
      const res = await api(`/podes/api/desain/slot/${encodeURIComponent(slot)}`, { method: "POST", body: fd });
      state.desain = { ...state.desain, ...res.desain };
      if (slot === "kuesioner") state.halKuesionerAktif = 1;
      renderTabHalaman();
      renderTabKuesioner();
      renderTabPengantar();
      renderTabIdml();
      if (slot === "kuesioner") {
        const n = (state.desain.kuesioner && state.desain.kuesioner.jumlah_halaman) || 1;
        setPratinjauDesain("kuesioner", `Kuesioner — Halaman 1 / ${n}`, 1);
        toast(`PDF Kuesioner diperbarui (${n} halaman).`);
      } else {
        if (slot !== "idml_kustom") setPratinjauDesain(slot, slot.replace(/_/g, " "));
        toast("Aset desain diperbarui.");
      }
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  async function hapusSlot(slot) {
    sibuk(true);
    try {
      const res = await api(`/podes/api/desain/slot/${encodeURIComponent(slot)}`, { method: "DELETE" });
      state.desain = { ...state.desain, ...res.desain };
      if (slot === "kuesioner") state.halKuesionerAktif = 1;
      renderTabHalaman();
      renderTabKuesioner();
      renderTabPengantar();
      renderTabIdml();
      if (slot === "kuesioner") {
        const n = (state.desain.kuesioner && state.desain.kuesioner.jumlah_halaman) || 1;
        setPratinjauDesain("kuesioner", `Kuesioner — Halaman 1 / ${n}`, 1);
      }
      toast("Aset dikembalikan ke bawaan.");
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  async function tukarSlot(a, b) {
    if (!a || !b || a === b || state.sedangTukar) return;
    const grid = $("#gridSlot");
    const elA = $(`.kartu-slot[data-slot="${a}"]`, grid);
    const elB = $(`.kartu-slot[data-slot="${b}"]`, grid);
    const imgA = elA ? $("img", elA) : null;
    const imgB = elB ? $("img", elB) : null;
    const srcA = imgA ? imgA.getAttribute("src") : "";
    const srcB = imgB ? imgB.getAttribute("src") : "";
    if (imgA && imgB && srcA && srcB) {
      imgA.src = srcB;
      imgB.src = srcA;
    }
    state.sedangTukar = true;
    sibuk(true);
    try {
      const res = await api("/podes/api/desain/tukar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ slot_a: a, slot_b: b }),
      });
      state.desain = { ...state.desain, ...res.desain };
      state.slotAktif = b;
      renderTabHalaman();
      const infoB = (state.desain.daftar_slot || []).find((x) => x.kode === b);
      setPratinjauDesain(b, infoB ? infoB.label : b.replace(/_/g, " "));
      toast("Posisi dua slot berhasil ditukar.");
    } catch (e) {
      if (imgA && srcA) imgA.src = srcA;
      if (imgB && srcB) imgB.src = srcB;
      toast(e.message, true);
    } finally {
      state.sedangTukar = false;
      sibuk(false);
    }
  }

  function renderTabRingkasan() {
    const r = state.ringkasan;
    if (!r) return;
    $("#ringPeriodeId").value = r.periode_id || "";
    $("#ringPeriodeEn").value = r.periode_en || "";
    $("#ringTeksId").value = r.id || "";
    $("#ringTeksEn").value = r.en || "";
    $("#statusRingkasan").textContent = r.disunting
      ? "Sedang memakai naskah hasil suntingan manual. Klik 'Kembalikan ke otomatis' untuk menyusun ulang dari 62 tabel."
      : "Tersusun otomatis dari angka 62 tabel aktif.";
  }

  function renderTabPengantar() {
    const d = state.desain;
    if (!d) return;
    const p = d.pengantar || {};
    $("#pengNama").value = p.nama_kepala || "";
    $("#pengTempat").value = p.tempat || "";
    $("#pengBulanId").value = p.bulan_id || "";
    $("#pengBulanEn").value = p.bulan_en || "";
    $("#pengJabId").value = p.jabatan_id || "";
    $("#pengJabEn").value = p.jabatan_en || "";
    $("#pengTeksId").value = p.teks_id || "";
    $("#pengTeksEn").value = p.teks_en || "";

    const ts = Date.now();
    $("#prevFotoKepala").innerHTML = d.foto_kepala.ada
      ? `<img src="/podes/api/desain/pratinjau/foto_kepala?lebar=180&t=${ts}" alt="Foto Kepala">`
      : "<span>Belum ada foto</span>";
    $("#hapusFotoKepala").hidden = !d.foto_kepala.kustom;

    $("#prevTtd").innerHTML = d.ttd.ada
      ? `<img src="/podes/api/desain/pratinjau/ttd?lebar=180&t=${ts}" alt="TTD">`
      : "<span>Belum ada TTD</span>";
    $("#hapusTtd").hidden = !d.ttd.ada;
  }

  function renderTabTimKatalog() {
    const d = state.desain;
    if (!d) return;
    const t = d.tim || {};
    $("#timPengarah").value = t.pengarah || "";
    $("#timPj").value = t.penanggung_jawab || "";
    $("#timPenyunting").value = t.penyunting || "";
    $("#timPengolah").value = t.pengolah || "";
    $("#timPenata").value = t.penata_letak || "";

    const k = d.katalog || {};
    $("#katVolume").value = k.volume || "";
    $("#katNomor").value = k.nomor_publikasi || "";
    $("#katKode").value = k.kode_katalog || "";
    $("#katIssn").value = k.issn || "";
    $("#katUkuran").value = k.ukuran_buku || "";
    $("#katIlustrasi").value = k.sumber_ilustrasi || "";
    $("#katPenyusunId").value = k.penyusun_id || "";
    $("#katPenyusunEn").value = k.penyusun_en || "";
  }

  function renderTabWarna() {
    const wi = state.warnaInfo;
    if (!wi || !state.warnaEdit) return;
    const gp = $("#gridPresetWarna");
    gp.innerHTML = "";
    wi.preset.forEach((pr) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tombol-preset";
      btn.innerHTML = `<i class="bulat-warna" style="background:${esc(pr.utama)}"></i><span>${esc(pr.nama)}</span>`;
      btn.onclick = async () => {
        const res = await api("/podes/api/warna", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ utama: pr.utama }),
        });
        state.warnaInfo.palet = res.palet;
        state.warnaEdit = { ...res.palet };
        renderTabWarna();
        toast(`Preset warna "${pr.nama}" diterapkan.`);
      };
      gp.appendChild(btn);
    });

    const dp = $("#daftarPeranWarna");
    dp.innerHTML = "";
    wi.peran.forEach((p) => {
      const hex = state.warnaEdit[p.kunci] || "#F89039";
      const row = document.createElement("div");
      row.className = "baris-peran-warna";
      row.innerHTML = `
        <div><b>${esc(p.judul)}</b><br><small style="color:var(--redup)">${esc(p.ket)}</small></div>
        <div class="aksi-baris">
          <input type="color" value="${esc(hex)}" data-peran="${p.kunci}">
          <input type="text" class="hex-input" value="${esc(hex)}" data-hex="${p.kunci}" maxlength="7">
        </div>
      `;
      const cInp = row.querySelector('input[type="color"]');
      const tInp = row.querySelector('input[type="text"]');
      cInp.oninput = () => {
        state.warnaEdit[p.kunci] = cInp.value.toUpperCase();
        tInp.value = state.warnaEdit[p.kunci];
        renderMiniPalet();
      };
      tInp.onchange = () => {
        if (/^#?[0-9a-fA-F]{6}$/.test(tInp.value.trim())) {
          const h = "#" + tInp.value.trim().replace("#", "").toUpperCase();
          state.warnaEdit[p.kunci] = h;
          cInp.value = h;
          tInp.value = h;
          renderMiniPalet();
        }
      };
      dp.appendChild(row);
    });
    renderMiniPalet();
  }

  function renderMiniPalet() {
    const p = state.warnaEdit || {};
    $("#pratinjauPaletMini").innerHTML = ["aksen", "header", "sub_total", "belang1", "belang2"]
      .map((k) => `<i title="${k}: ${esc(p[k] || "")}" style="background:${esc(p[k] || "#ccc")}"></i>`)
      .join("");
  }

  function renderTabIdml() {
    const d = state.desain;
    if (!d) return;
    $("#namaTemplateIdml").textContent = d.idml.nama || "Publikasi Podes 2026 - Kabko.idml";
    $("#statusTemplateIdml").textContent = d.idml.kustom ? "Template kustom yang diunggah pengguna" : "Template resmi BPS bawaan aplikasi";
    $("#hapusIdmlKustom").hidden = !d.idml.kustom;
  }

  // ------------------------------------------------------------------ 03 SUSUN & PRATINJAU BUKU
  async function muatPeriksaDanHasil() {
    try {
      const [cek, keadaan] = await Promise.all([api("/podes/api/periksa"), api("/podes/api/keadaan")]);
      state.keadaan = keadaan;
      perbaruiHeaderKeadaan();

      const ul = $("#daftarPeriksa");
      ul.innerHTML = cek.daftar
        .map(
          (c) =>
            `<li class="st-${esc(c.status)}"><span class="ikon-st"></span><div><b>${esc(c.judul)}</b><small>${esc(c.ket)}</small></div></li>`
        )
        .join("");

      $("#btnEksporInDesign").hidden = !cek.indesign;
      renderHasilSusun(keadaan.hasil);
    } catch (e) {
      toast(e.message, true);
    }
  }

  function renderHasilSusun(hasil) {
    if (!hasil) return;
    const unduh = $("#daftarUnduh");
    const tautan = [];
    if (hasil.pdf.ada) {
      tautan.push(`<a class="pil kecil-pil hitam" href="/podes/api/unduh/pdf">Unduh PDF B5 (${hasil.pdf.ukuran_kb} KB)</a>`);
    }
    if (hasil.idml.zip_ada) {
      tautan.push(`<a class="pil kecil-pil" href="/podes/api/unduh/idml_zip">Unduh Paket IDML + Links (.zip, ${hasil.idml.zip_kb} KB)</a>`);
    }
    if (hasil.idml.ada) {
      tautan.push(`<a class="pil kecil-pil" href="/podes/api/unduh/idml">Unduh .idml saja</a>`);
    }
    if (hasil.indesign && hasil.indesign.pdf_ada) {
      tautan.push(`<a class="pil kecil-pil hitam" href="/podes/api/unduh/indesign_pdf">Unduh PDF InDesign</a>`);
    }
    $("#kotakUnduh").hidden = tautan.length === 0;
    unduh.innerHTML = tautan.join("");

    const per = $("#peringatanSusun");
    if (hasil.idml.peringatan && hasil.idml.peringatan.length) {
      per.innerHTML = hasil.idml.peringatan.map((w) => `<div>&#9888; ${esc(w)}</div>`).join("");
      per.hidden = false;
    } else {
      per.hidden = true;
    }

    // Pratinjau Buku PDF
    if (hasil.pdf.ada && hasil.pdf.jumlah_halaman > 0) {
      $("#judulBukuPratinjau").textContent = `${hasil.pdf.nama} (${hasil.pdf.romawi_akhir}+${hasil.pdf.arab_akhir} hal.)`;
      $("#infoBukuHal").textContent = `TOTAL ${hasil.pdf.jumlah_halaman} HALAMAN B5`;
      $("#kontrolBuku").hidden = false;

      // Isi dropdown lompat bagian/bab
      const sel = $("#lompatBab");
      const peta = hasil.pdf.peta_halaman || [];
      const opsi = peta.filter((p) => ["sampul", "katalog", "pengantar", "ringkasan", "daftar_isi", "daftar_tabel", "pembatas_bab", "pembatas_lampiran"].includes(p.jenis));
      sel.innerHTML = opsi.map((p) => `<option value="${p.halaman}">Hal. ${p.halaman} — ${esc(p.judul)}</option>`).join("");
      state.spreadHal = Math.min(state.spreadHal || 1, hasil.pdf.jumlah_halaman);
      tampilkanSpread(state.spreadHal);
    } else {
      $("#kontrolBuku").hidden = true;
      $("#judulBukuPratinjau").textContent = "Belum ada PDF disusun";
      $("#panggungSpread").innerHTML = '<div class="kosong-tengah">Klik <b>Susun PDF + IDML Sekaligus</b> atau <b>Susun PDF B5 Saja</b> untuk melihat pratinjau buku.</div>';
    }
  }

  function tampilkanSpread(hal) {
    const pdf = state.keadaan && state.keadaan.hasil && state.keadaan.hasil.pdf;
    if (!pdf || !pdf.jumlah_halaman) return;
    const total = pdf.jumlah_halaman;
    const h = Math.max(1, Math.min(total, hal));
    state.spreadHal = h;

    // Halaman 1 (sampul depan) dan halaman terakhir (sampul belakang) tampil tunggal; lainnya berhadapan [genap, ganjil]
    let pasangan;
    if (h === 1) {
      pasangan = [1];
    } else if (h === total) {
      pasangan = [total];
    } else {
      const kiri = h % 2 === 0 ? h : h - 1;
      pasangan = kiri + 1 <= total ? [kiri, kiri + 1] : [kiri];
    }

    $("#nomorSpread").textContent = pasangan.length === 2 ? `${pasangan[0]}–${pasangan[1]} / ${total}` : `${pasangan[0]} / ${total}`;
    const ts = Math.round(pdf.waktu || Date.now());
    const panggung = $("#panggungSpread");
    panggung.innerHTML = pasangan
      .map(
        (n) =>
          `<div class="halaman-spread" data-hal="${n}" title="Klik untuk memperbesar halaman ${n}"><img src="/podes/api/pratinjau-pdf/${n}?dpi=110&t=${ts}" alt="Halaman ${n}"></div>`
      )
      .join("");
    $$(".halaman-spread", panggung).forEach((el) => {
      el.onclick = () => bukaZoom(Number(el.dataset.hal));
    });
  }

  function bukaZoom(hal) {
    const pdf = state.keadaan && state.keadaan.hasil && state.keadaan.hasil.pdf;
    if (!pdf || !pdf.jumlah_halaman) return;
    state.zoomHal = Math.max(1, Math.min(pdf.jumlah_halaman, hal));
    const ts = Math.round(pdf.waktu || Date.now());
    $("#labelZoom").textContent = `Halaman ${state.zoomHal} dari ${pdf.jumlah_halaman}`;
    $("#imgZoom").src = `/podes/api/pratinjau-pdf/${state.zoomHal}?dpi=180&t=${ts}`;
    $("#modalZoom").hidden = false;
  }

  async function jalankanSusun(mode) {
    const st = $("#statusSusun");
    st.textContent = mode === "pdf" ? "Menyusun buku PDF B5..." : mode === "idml" ? "Menyusun paket Adobe InDesign (.idml + Links)..." : "Menyusun buku PDF B5 sekaligus paket IDML...";
    st.hidden = false;
    sibuk(true);
    ["#btnSusunKeduanya", "#btnSusunPdf", "#btnSusunIdml", "#btnEksporInDesign"].forEach((s) => ($(s).disabled = true));
    try {
      const res = await api("/podes/api/susun", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode, tandai_kosong: $("#cekTandaiKosong").checked }),
      });
      state.keadaan.hasil = res;
      renderHasilSusun(res);
      st.textContent = `Selesai disusun ke folder: ${res.folder}`;
      toast("Publikasi berhasil disusun.");
    } catch (e) {
      st.textContent = `Gagal: ${e.message}`;
      toast(e.message, true);
    } finally {
      sibuk(false);
      ["#btnSusunKeduanya", "#btnSusunPdf", "#btnSusunIdml", "#btnEksporInDesign"].forEach((s) => ($(s).disabled = false));
    }
  }

  // ------------------------------------------------------------------ CARI CEPAT (CTRL+K) & EDISI
  function bukaCariGlobal() {
    $("#modalCari").hidden = false;
    const inp = $("#inputCariGlobal");
    inp.value = "";
    inp.focus();
    renderHasilCariGlobal("");
  }

  function renderHasilCariGlobal(q) {
    const low = q.trim().toLowerCase();
    const hasil = [];
    if (!low || "infografis canva pembatas bab".includes(low)) {
      hasil.push({ label: "Angka Infografis Bab 1–11 (Canva)", sub: "01 Data", aksi: () => { keLayar("data"); muatInfografis(); } });
    }
    if (state.katalog) {
      state.katalog.tabel.forEach((t) => {
        const jud = subTahun(t.judul_id, state.keadaan ? state.keadaan.edisi : 2026, t.tahun_offset);
        if (!low || t.id.toLowerCase().includes(low) || jud.toLowerCase().includes(low)) {
          hasil.push({
            label: `${t.id === "lampiran_1" ? "Lampiran 1" : "Tabel " + t.id} — ${jud}`,
            sub: t.bab ? `Bab ${t.bab}` : "Lampiran",
            aksi: () => { keLayar("data"); muatTabel(t.id); },
          });
        }
      });
    }
    const box = $("#hasilCariGlobal");
    box.innerHTML = "";
    hasil.slice(0, 20).forEach((item) => {
      const b = document.createElement("button");
      b.type = "button";
      b.innerHTML = `<span>${esc(item.label)}</span><span class="mono" style="color:var(--halus)">${esc(item.sub)}</span>`;
      b.onclick = () => { $("#modalCari").hidden = true; item.aksi(); };
      box.appendChild(b);
    });
  }

  function bukaModalEdisi() {
    const d = state.keadaan;
    if (!d) return;
    const box = $("#daftarEdisiModal");
    box.innerHTML = d.daftar_edisi
      .map((th) => `<button type="button" class="pil kecil-pil ${th === d.edisi ? "hitam" : ""}" data-th="${th}">${th}</button>`)
      .join("");
    $$("button", box).forEach((b) => {
      b.onclick = () => gantiEdisi(Number(b.dataset.th));
    });
    $("#inputTahunBaru").value = "";
    $("#modalEdisi").hidden = false;
  }

  async function gantiEdisi(tahun) {
    if (!tahun || tahun < 2020 || tahun > 2099) {
      toast("Masukkan tahun yang valid (2020–2099).", true);
      return;
    }
    $("#modalEdisi").hidden = true;
    sibuk(true);
    try {
      await api("/podes/api/edisi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ edisi: tahun }),
      });
      await muatAwal();
      if (state.layar === "data" && state.tabelAktif) muatTabel(state.tabelAktif);
      if (state.layar === "desain") muatSemuaDesain();
      if (state.layar === "susun") muatPeriksaDanHasil();
      toast(`Beralih ke edisi Podes ${tahun}.`);
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  // ------------------------------------------------------------------ EVENT BINDING AWAL
  function pasangEvent() {
    $("#merek").onclick = () => keLayar("beranda");
    $$("#tahap button, #tombolPanduan").forEach((b) => { b.onclick = () => keLayar(b.dataset.layar); });
    $$("[data-ke]").forEach((b) => { b.onclick = () => keLayar(b.dataset.ke); });

    // Tema
    terapkanTema(state.tema, false);
    $("#tombolTema").onclick = () => {
      const urutan = ["sistem", "light", "dark"];
      const berikut = urutan[(urutan.indexOf(state.tema) + 1) % urutan.length];
      terapkanTema(berikut, true);
    };

    // Mode Latihan
    $("#tombolLatihan").onclick = () => {
      const p = $("#panelLatihan");
      p.hidden = !p.hidden;
    };
    async function segarkanLayarAktif() {
      if (state.layar === "data") {
        if (state.modeDataKanan === "infografis") await muatInfografis();
        else if (state.tabelAktif) await muatTabel(state.tabelAktif);
      } else if (state.layar === "desain") {
        await muatSemuaDesain();
      } else if (state.layar === "susun") {
        await muatPeriksaDanHasil();
      }
    }

    $("#cobaLatihan").onclick = async () => {
      try {
        await api("/podes/api/latihan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ aktif: true }) });
        await muatAwal();
        keLayar("data");
        toast("Masuk ke ruang latihan dengan data contoh.");
      } catch (e) { toast(e.message, true); }
    };
    $("#ulangLatihan").onclick = async () => {
      try {
        await api("/podes/api/latihan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ aktif: true, reset: true }) });
        $("#panelLatihan").hidden = true;
        await muatAwal();
        await segarkanLayarAktif();
        toast("Data contoh latihan dikembalikan ke awal.");
      } catch (e) { toast(e.message, true); }
    };
    $("#keluarLatihan").onclick = async () => {
      try {
        await api("/podes/api/latihan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ aktif: false }) });
        $("#panelLatihan").hidden = true;
        await muatAwal();
        await segarkanLayarAktif();
        toast("Kembali ke ruang data asli.");
      } catch (e) { toast(e.message, true); }
    };

    // Edisi & Cari Global
    $("#navEdisi").onclick = bukaModalEdisi;
    $("#gantiEdisiBtn").onclick = bukaModalEdisi;
    $("#tutupModalEdisi").onclick = () => { $("#modalEdisi").hidden = true; };
    $("#btnTambahEdisi").onclick = () => gantiEdisi(Number($("#inputTahunBaru").value));

    $("#tombolCariGlobal").onclick = bukaCariGlobal;
    $("#inputCariGlobal").oninput = (ev) => renderHasilCariGlobal(ev.target.value);
    $("#modalCari").onclick = (ev) => { if (ev.target.id === "modalCari") $("#modalCari").hidden = true; };
    $("#modalEdisi").onclick = (ev) => { if (ev.target.id === "modalEdisi") $("#modalEdisi").hidden = true; };
    $("#modalZoom").onclick = (ev) => { if (ev.target.id === "modalZoom") $("#modalZoom").hidden = true; };

    // 01 Data
    $("#cariTabel").oninput = gambarPohonBab;
    $("#pilihInfografis").onclick = muatInfografis;
    $("#fileData").onchange = (ev) => { unggahBerkasData(ev.target.files); ev.target.value = ""; };
    $("#tombolEksporExcel").onclick = () => { window.location.href = "/podes/api/ekspor-excel"; };
    $("#cekAcuan").onchange = (ev) => { state.tampilAcuan = ev.target.checked; renderGridTabel(); };
    $$("#segModeTabel button").forEach((b) => {
      b.onclick = () => {
        state.modeTabel = b.dataset.mode;
        $$("#segModeTabel button").forEach((x) => x.classList.toggle("aktif", x === b));
        renderGridTabel();
      };
    });

    $("#btnUndo").onclick = () => {
      if (!state.undoStack.length) return;
      state.redoStack.push(snapshotIsian());
      terapkanSnapshot(state.undoStack.pop());
      perbaruiTombolUndo();
    };
    $("#btnRedo").onclick = () => {
      if (!state.redoStack.length) return;
      state.undoStack.push(snapshotIsian());
      terapkanSnapshot(state.redoStack.pop());
      perbaruiTombolUndo();
    };

    const pindahTabel = (delta) => {
      if (!state.katalog || !state.tabelAktif) return;
      const list = state.katalog.tabel;
      const idx = list.findIndex((t) => t.id === state.tabelAktif);
      const baru = list[(idx + delta + list.length) % list.length];
      if (baru) muatTabel(baru.id);
    };
    $("#btnTabelPrev").onclick = () => pindahTabel(-1);
    $("#btnTabelNext").onclick = () => pindahTabel(1);

    $("#salinSemuaInfografis").onclick = async () => {
      if (!state.infografis) return;
      const teks = state.infografis.bab.map((b) => b.teks_salin).join("\n\n");
      try {
        await navigator.clipboard.writeText(teks);
        toast("Seluruh angka Infografis Bab 1–11 disalin.");
      } catch (e) {
        toast("Gagal menyalin.", true);
      }
    };

    // 02 Desain sub-tabs
    $$("#subtabDesain button").forEach((b) => {
      b.onclick = () => {
        state.tabDesainAktif = b.dataset.tab;
        $$("#subtabDesain button").forEach((x) => x.classList.toggle("aktif", x === b));
        $$(".tab-desain").forEach((sec) => { sec.hidden = sec.dataset.tab !== b.dataset.tab; });
        if (b.dataset.tab === "kuesioner" && state.desain && state.desain.kuesioner && state.desain.kuesioner.ada) {
          const n = state.desain.kuesioner.jumlah_halaman || 1;
          const h = Math.min(state.halKuesionerAktif || 1, n);
          setPratinjauDesain("kuesioner", `Kuesioner — Halaman ${h} / ${n}`, h);
        }
      };
    });

    $("#inputBanyakHalaman").onchange = async (ev) => {
      const files = Array.from(ev.target.files || []);
      ev.target.value = "";
      if (!files.length) return;
      const fd = new FormData();
      files.forEach((f) => fd.append("files", f));
      sibuk(true);
      try {
        const res = await api("/podes/api/desain/halaman-banyak", { method: "POST", body: fd });
        state.desain = { ...state.desain, ...res.desain };
        renderTabHalaman();
        toast(`${res.terpasang.length} halaman desain terpasang.`);
      } catch (e) {
        toast(e.message, true);
      } finally {
        sibuk(false);
      }
    };
    $("#inputKuesioner").onchange = (ev) => { if (ev.target.files[0]) unggahSlot("kuesioner", ev.target.files[0]); ev.target.value = ""; };
    $("#hapusKuesioner").onclick = () => hapusSlot("kuesioner");
    const dropKues = $("#dropKuesioner");
    if (dropKues) {
      dropKues.onclick = () => $("#inputKuesioner").click();
      dropKues.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); $("#inputKuesioner").click(); } };
      dropKues.addEventListener("dragover", (ev) => { ev.preventDefault(); ev.stopPropagation(); dropKues.classList.add("seret-masuk"); });
      dropKues.addEventListener("dragleave", () => dropKues.classList.remove("seret-masuk"));
      dropKues.addEventListener("drop", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        seretCounter = 0;
        $("#tiraiSeret").hidden = true;
        dropKues.classList.remove("seret-masuk");
        const f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
        if (!f) return;
        if (!f.name.toLowerCase().endsWith(".pdf")) {
          toast("Kuesioner harus berupa berkas PDF (.pdf).", true);
          return;
        }
        unggahSlot("kuesioner", f);
      });
    }
    $("#inputFotoKepala").onchange = (ev) => { if (ev.target.files[0]) unggahSlot("foto_kepala", ev.target.files[0]); ev.target.value = ""; };
    $("#hapusFotoKepala").onclick = () => hapusSlot("foto_kepala");
    $("#inputTtd").onchange = (ev) => { if (ev.target.files[0]) unggahSlot("ttd", ev.target.files[0]); ev.target.value = ""; };
    $("#hapusTtd").onclick = () => hapusSlot("ttd");
    $("#inputIdmlKustom").onchange = (ev) => { if (ev.target.files[0]) unggahSlot("idml_kustom", ev.target.files[0]); ev.target.value = ""; };
    $("#hapusIdmlKustom").onclick = () => hapusSlot("idml_kustom");

    $("#btnSimpanRingkasan").onclick = async () => {
      try {
        const res = await api("/podes/api/ringkasan", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id: $("#ringTeksId").value,
            en: $("#ringTeksEn").value,
            periode_id: $("#ringPeriodeId").value,
            periode_en: $("#ringPeriodeEn").value,
          }),
        });
        state.ringkasan = res.ringkasan;
        renderTabRingkasan();
        toast("Ringkasan Eksekutif disimpan.");
      } catch (e) { toast(e.message, true); }
    };
    $("#btnResetRingkasan").onclick = async () => {
      try {
        const res = await api("/podes/api/ringkasan/kembalikan", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        state.ringkasan = res.ringkasan;
        renderTabRingkasan();
        toast("Ringkasan Eksekutif disusun ulang otomatis dari 62 tabel.");
      } catch (e) { toast(e.message, true); }
    };

    $("#btnSimpanPengantar").onclick = async () => {
      try {
        const res = await api("/podes/api/desain/teks/pengantar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            nama_kepala: $("#pengNama").value,
            tempat: $("#pengTempat").value,
            bulan_id: $("#pengBulanId").value,
            bulan_en: $("#pengBulanEn").value,
            jabatan_id: $("#pengJabId").value,
            jabatan_en: $("#pengJabEn").value,
            teks_id: $("#pengTeksId").value,
            teks_en: $("#pengTeksEn").value,
          }),
        });
        state.desain = { ...state.desain, ...res.desain };
        toast("Kata Pengantar disimpan.");
      } catch (e) { toast(e.message, true); }
    };

    $("#btnSimpanTim").onclick = async () => {
      try {
        const res = await api("/podes/api/desain/teks/tim", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            pengarah: $("#timPengarah").value,
            penanggung_jawab: $("#timPj").value,
            penyunting: $("#timPenyunting").value,
            pengolah: $("#timPengolah").value,
            penata_letak: $("#timPenata").value,
          }),
        });
        state.desain = { ...state.desain, ...res.desain };
        toast("Tim Penyusun disimpan.");
      } catch (e) { toast(e.message, true); }
    };

    $("#btnSimpanKatalog").onclick = async () => {
      try {
        const res = await api("/podes/api/desain/teks/katalog", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            volume: $("#katVolume").value,
            nomor_publikasi: $("#katNomor").value,
            kode_katalog: $("#katKode").value,
            issn: $("#katIssn").value,
            ukuran_buku: $("#katUkuran").value,
            sumber_ilustrasi: $("#katIlustrasi").value,
            penyusun_id: $("#katPenyusunId").value,
            penyusun_en: $("#katPenyusunEn").value,
          }),
        });
        state.desain = { ...state.desain, ...res.desain };
        toast("Katalog edisi disimpan.");
      } catch (e) { toast(e.message, true); }
    };

    $("#btnSimpanWarna").onclick = async () => {
      try {
        const res = await api("/podes/api/warna", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ palet: state.warnaEdit }),
        });
        state.warnaInfo.palet = res.palet;
        state.warnaEdit = { ...res.palet };
        toast("Warna tema diterapkan untuk PDF & IDML.");
      } catch (e) { toast(e.message, true); }
    };
    $("#btnResetWarna").onclick = async () => {
      try {
        const res = await api("/podes/api/warna/kembalikan", { method: "POST" });
        state.warnaInfo.palet = res.palet;
        state.warnaEdit = { ...res.palet };
        renderTabWarna();
        toast("Warna tema dikembalikan ke Oranye Podes.");
      } catch (e) { toast(e.message, true); }
    };

    // 03 Susun
    $("#btnSusunKeduanya").onclick = () => jalankanSusun("keduanya");
    $("#btnSusunPdf").onclick = () => jalankanSusun("pdf");
    $("#btnSusunIdml").onclick = () => jalankanSusun("idml");
    $("#btnEksporInDesign").onclick = async () => {
      const st = $("#statusSusun");
      st.textContent = "Membuka Adobe InDesign dan mengekspor PDF (harap tunggu)...";
      st.hidden = false;
      sibuk(true);
      ["#btnSusunKeduanya", "#btnSusunPdf", "#btnSusunIdml", "#btnEksporInDesign"].forEach((s) => ($(s).disabled = true));
      try {
        const res = await api("/podes/api/ekspor-indesign", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        state.keadaan.hasil = res.hasil;
        renderHasilSusun(res.hasil);
        st.textContent = res.pesan;
        toast(res.pesan);
      } catch (e) {
        st.textContent = e.message;
        toast(e.message, true);
      } finally {
        sibuk(false);
        ["#btnSusunKeduanya", "#btnSusunPdf", "#btnSusunIdml", "#btnEksporInDesign"].forEach((s) => ($(s).disabled = false));
      }
    };
    $("#btnBukaFolder").onclick = async () => {
      try {
        await api("/podes/api/buka-folder", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      } catch (e) { toast(e.message, true); }
    };

    $("#lompatBab").onchange = (ev) => tampilkanSpread(Number(ev.target.value));
    $("#halPrev").onclick = () => tampilkanSpread(state.spreadHal <= 2 ? 1 : state.spreadHal - 2);
    $("#halNext").onclick = () => tampilkanSpread(state.spreadHal === 1 ? 2 : state.spreadHal + 2);
    $("#btnPerbesar").onclick = () => bukaZoom(state.spreadHal);
    $("#zoomPrev").onclick = () => bukaZoom(state.zoomHal - 1);
    $("#zoomNext").onclick = () => bukaZoom(state.zoomHal + 1);
    $("#tutupZoom").onclick = () => { $("#modalZoom").hidden = true; };

    // Pintasan keyboard global
    document.addEventListener("keydown", (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
        ev.preventDefault();
        bukaCariGlobal();
      } else if ((ev.ctrlKey || ev.metaKey) && state.layar === "data" && state.modeDataKanan === "tabel" && state.modeTabel === "isian") {
        const k = ev.key.toLowerCase();
        if (k === "z" && !ev.shiftKey && state.undoStack.length) {
          ev.preventDefault();
          $("#btnUndo").click();
        } else if ((k === "y" || (k === "z" && ev.shiftKey)) && state.redoStack.length) {
          ev.preventDefault();
          $("#btnRedo").click();
        }
      } else if (ev.key === "Escape") {
        $("#modalCari").hidden = true;
        $("#modalEdisi").hidden = true;
        $("#modalZoom").hidden = true;
        $("#panelLatihan").hidden = true;
      } else if (!$("#modalZoom").hidden && ev.key === "ArrowLeft") {
        bukaZoom(state.zoomHal - 1);
      } else if (!$("#modalZoom").hidden && ev.key === "ArrowRight") {
        bukaZoom(state.zoomHal + 1);
      }
    });

    // Drag & Drop tukar posisi slot desain (seperti Otomasi KDA)
    const gridSlot = $("#gridSlot");
    let slotDiseret = null;
    const bersihkanSeretSlot = () => {
      slotDiseret = null;
      gridSlot.classList.remove("mode-seret-slot");
      $$(".kartu-slot.sedang-seret, .kartu-slot.tujuan-tukar, .kartu-slot.seret-masuk", gridSlot).forEach((el) => {
        el.classList.remove("sedang-seret", "tujuan-tukar", "seret-masuk");
      });
    };
    gridSlot.addEventListener("dragstart", (ev) => {
      const card = ev.target.closest('.kartu-slot[draggable="true"]');
      if (!card || ev.target.closest(".slot-aksi")) {
        ev.preventDefault();
        return;
      }
      slotDiseret = card.dataset.slot;
      ev.dataTransfer.effectAllowed = "move";
      try { ev.dataTransfer.setData("text/podes-slot", slotDiseret); } catch (_) {}
      gridSlot.classList.add("mode-seret-slot");
      requestAnimationFrame(() => card.classList.add("sedang-seret"));
    });
    gridSlot.addEventListener("dragend", bersihkanSeretSlot);
    gridSlot.addEventListener("dragover", (ev) => {
      const card = ev.target.closest(".kartu-slot");
      if (!card) return;
      ev.preventDefault();
      ev.stopPropagation();
      if (slotDiseret) {
        ev.dataTransfer.dropEffect = "move";
        $$(".kartu-slot.tujuan-tukar", gridSlot).forEach((x) => { if (x !== card) x.classList.remove("tujuan-tukar"); });
        if (card.dataset.slot !== slotDiseret) card.classList.add("tujuan-tukar");
      } else {
        card.classList.add("seret-masuk");
      }
    });
    gridSlot.addEventListener("dragleave", (ev) => {
      const card = ev.target.closest(".kartu-slot");
      if (card && !card.contains(ev.relatedTarget)) card.classList.remove("seret-masuk", "tujuan-tukar");
    });
    gridSlot.addEventListener("drop", (ev) => {
      const card = ev.target.closest(".kartu-slot");
      if (!card) return;
      ev.preventDefault();
      ev.stopPropagation();
      seretCounter = 0;
      $("#tiraiSeret").hidden = true;
      if (slotDiseret) {
        const dari = slotDiseret;
        const ke = card.dataset.slot;
        bersihkanSeretSlot();
        if (dari && ke && dari !== ke) tukarSlot(dari, ke);
        return;
      }
      card.classList.remove("seret-masuk");
      if (ev.dataTransfer.files && ev.dataTransfer.files[0]) {
        unggahSlot(card.dataset.slot, ev.dataTransfer.files[0]);
      }
    });

    // Drag & Drop berkas global
    let seretCounter = 0;
    window.addEventListener("dragenter", (ev) => {
      if (!ev.dataTransfer || !Array.from(ev.dataTransfer.types || []).includes("Files")) return;
      ev.preventDefault();
      seretCounter++;
      $("#tiraiSeret").hidden = false;
    });
    window.addEventListener("dragover", (ev) => {
      if (!ev.dataTransfer || !Array.from(ev.dataTransfer.types || []).includes("Files")) return;
      ev.preventDefault();
    });
    window.addEventListener("dragleave", () => {
      seretCounter = Math.max(0, seretCounter - 1);
      if (seretCounter === 0) $("#tiraiSeret").hidden = true;
    });
    window.addEventListener("drop", (ev) => {
      ev.preventDefault();
      seretCounter = 0;
      $("#tiraiSeret").hidden = true;
      const files = Array.from(ev.dataTransfer.files || []);
      if (!files.length) return;
      const exts = files.map((f) => f.name.toLowerCase().split(".").pop());
      if (exts.every((e) => ["xlsx", "xlsm", "dbf"].includes(e))) {
        unggahBerkasData(files);
      } else if (exts.length === 1 && exts[0] === "idml") {
        unggahSlot("idml_kustom", files[0]);
      } else if (state.layar === "desain" && state.tabDesainAktif === "kuesioner" && files.length === 1 && exts[0] === "pdf") {
        unggahSlot("kuesioner", files[0]);
      } else if (state.layar === "desain") {
        const fd = new FormData();
        files.forEach((f) => fd.append("files", f));
        api("/podes/api/desain/halaman-banyak", { method: "POST", body: fd })
          .then((res) => { state.desain = { ...state.desain, ...res.desain }; renderTabHalaman(); toast(`${res.terpasang.length} halaman desain terpasang.`); })
          .catch((e) => toast(e.message, true));
      } else {
        toast("Seret berkas Excel (.xlsx) / DBF (.dbf) untuk data, atau buka tahap 02 Desain untuk gambar/PDF sampul.", true);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    pasangEvent();
    muatAwal();
  });
})();
