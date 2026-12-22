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
    dekorAktif: "dekor_header",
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
    if (nama !== "desain" && window.PodesNaskah && window.PodesNaskah.keluarFokus) {
      window.PodesNaskah.keluarFokus();
    }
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
    $("#berandaWilayah").textContent = `BPS ${k.wilayah.nama_kab_lengkap || "Kabupaten Belitung"}`;
    $("#judulData").textContent = `Data Podes ${ed}`;
    $("#judulDesain").textContent = `Desain & Teks ${ed}`;
    $("#judulSusun").textContent = `Susun Buku ${ed}`;
    $("#katEdisiLabel").textContent = String(ed);

    const nKec = (k.wilayah.kecamatan || []).length;
    $("#metaData").textContent = `62 tabel utama + Lampiran 1 · ${nKec} kecamatan`;
    $("#specTerisi").textContent = `${k.progres.tabel_lengkap}/62 lengkap`;
    const statBer = $("#statBerandaProgres");
    if (statBer) statBer.textContent = `${k.progres.tabel_lengkap} / 62 tabel lengkap`;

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
      banner.innerHTML = `<span><i class="titik-impor"></i><b>Sumber edisi ${ed}:</b> ${esc(labelJenis)}</span><span class="mono">${esc((imp.berkas || []).join(", "))}</span>`;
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
      head.className = "kepala-bab" + (terbuka ? " terbuka" : "");
      head.title = g.judul;
      const judulPendek = g.nomor === 0 ? "Lampiran 1 · Cakupan" : `Bab ${g.nomor} · ${g.judul.replace(/^Bab \d+\.\s*/, "")}`;
      head.innerHTML = `<svg class="panah-bab" viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></svg><span class="judul-bab-pendek">${esc(judulPendek)}</span><span class="prog-bab ${pb.tabel_lengkap === pb.jumlah_tabel && pb.jumlah_tabel > 0 ? "penuh" : ""}">${pb.tabel_lengkap}/${pb.jumlah_tabel}</span>`;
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
          const judulT = subTahun(t.judul_id, state.keadaan.edisi, t.tahun_offset);
          btn.title = `${t.id === "lampiran_1" ? "Lampiran 1" : "Tabel " + t.id} — ${judulT}`;
          btn.innerHTML = `<span class="no-t">${esc(t.id === "lampiran_1" ? "L.1" : t.id)}</span><span>${esc(judulT)}</span><i class="titik-st ${clsSt}"></i>`;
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
    $("#edBab").textContent = babObj ? `Bab ${babObj.nomor} · Tabel ${m.id}` : "Lampiran 1";
    $("#edJudul").textContent = subTahun(m.judul_id, ed, m.tahun_offset);
    const judulEn = subTahun(m.judul_en, ed, m.tahun_offset);
    $("#edJudulEn").textContent = judulEn;
    $("#edJudulEn").title = judulEn;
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
            <button type="button" class="tombol kecil">Salin Bab</button>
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
      renderTabDekorasi();
      renderTabKuesioner();
      renderTabRingkasan();
      renderTabPengantar();
      renderTabTimKatalog();
      renderTabWarna();
      renderTabIdml();
      pasangAutoTinggi();
      if (window.PodesNaskah && typeof window.PodesNaskah.muat === "function") {
        await window.PodesNaskah.muat();
      }
      tampilPratinjauTabDesain(state.tabDesainAktif || "halaman");
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  function queryPaletWarna(palet) {
    const p = palet || state.warnaEdit || (state.warnaInfo && state.warnaInfo.palet) || {};
    const qs = [];
    ["aksen", "header", "sub_total", "belang1", "belang2"].forEach((k) => {
      if (p[k]) qs.push(`${k}=${encodeURIComponent(p[k])}`);
    });
    return qs.length ? `&${qs.join("&")}` : "";
  }

  function warnaKontrasHex(hex) {
    const h = String(hex || "").replace("#", "");
    if (!/^[0-9a-fA-F]{6}$/.test(h)) return "#231F20";
    const r = parseInt(h.slice(0, 2), 16) / 255;
    const g = parseInt(h.slice(2, 4), 16) / 255;
    const b = parseInt(h.slice(4, 6), 16) / 255;
    return 0.2126 * r + 0.7152 * g + 0.0722 * b >= 0.50 ? "#231F20" : "#FFFFFF";
  }

  // ------------------------------------------------------------------ PRATINJAU LANGSUNG B5 & AUTO-GROW
  const prevState = {
    mode: "slot", // "slot" | "tema" | "naskah"
    bagian: "penjelasan",
    sub: "umum",
    halaman: 1,
    totalHal: 1,
    drafFn: null,
    labelJudul: "Pratinjau",
    pilOpsi: [],
    blobUrl: null,
    timer: null,
    seq: 0,
    zoomMode: "buku", // "buku" | "mini"
  };

  function autoTinggi(el) {
    if (!el || el.offsetParent === null) return;
    el.style.height = "auto";
    el.style.height = Math.max(34, el.scrollHeight + 2) + "px";
  }

  function pasangAutoTinggi(root = document) {
    $$("textarea.auto-tinggi, .kartu-butir-pt textarea, .kartu-dp textarea", root).forEach((ta) => {
      autoTinggi(ta);
      if (!ta.dataset.agBound) {
        ta.dataset.agBound = "1";
        ta.addEventListener("input", () => autoTinggi(ta));
      }
    });
  }

  function bersihkanKontrolPrev() {
    const pal = $("#pratinjauPaletMini");
    if (pal) pal.hidden = state.tabDesainAktif !== "warna";
    const pil = $("#pilPratinjauMini");
    if (pil) { pil.hidden = true; pil.innerHTML = ""; }
    const ktr = $("#kontrolPratinjauMini");
    if (ktr) ktr.hidden = true;
  }

  function renderPilPratinjau() {
    const pil = $("#pilPratinjauMini");
    if (!pil) return;
    if (!prevState.pilOpsi || !prevState.pilOpsi.length) {
      pil.hidden = true;
      pil.innerHTML = "";
      return;
    }
    pil.hidden = false;
    pil.innerHTML = "";
    prevState.pilOpsi.forEach((op) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = op.label;
      if (op.aktif) b.className = "aktif";
      b.onclick = () => op.klik();
      pil.appendChild(b);
    });
  }

  function renderKontrolHalPrev() {
    const ktr = $("#kontrolPratinjauMini");
    if (!ktr) return;
    if (prevState.mode !== "naskah") {
      ktr.hidden = true;
      return;
    }
    ktr.hidden = false;
    $("#infoPratinjauHal").textContent = `${prevState.halaman} / ${prevState.totalHal}`;
    $("#prevHalPrev").disabled = prevState.halaman <= 1;
    $("#prevHalNext").disabled = prevState.halaman >= prevState.totalHal;
  }

  function setPratinjauDesain(slot, label, halaman = 1) {
    prevState.mode = "slot";
    prevState.labelJudul = label;
    prevState.pilOpsi = [];
    bersihkanKontrolPrev();
    $("#labelPratinjauDesain").textContent = `Pratinjau · ${label}`;
    const qHal = halaman > 1 ? `&halaman=${encodeURIComponent(halaman)}` : "";
    const isDekor = slot.startsWith("dekor_");
    const bingkai = $("#bingkaiPratinjauMini");
    if (bingkai) bingkai.classList.toggle("mode-dekor", isDekor);
    const qPal = isDekor ? queryPaletWarna() : "";
    $("#imgPratinjauDesain").src = `/podes/api/desain/pratinjau/${encodeURIComponent(slot)}?lebar=520${qHal}${qPal}&t=${Date.now()}`;
  }

  const SLOT_DEKOR_KE_JENIS = {
    dekor_header: "tabel",
    dekor_footer: "tabel",
    dekor_katalog: "katalog",
    dekor_tim: "tim",
    dekor_pengantar: "pengantar",
  };

  function setPratinjauTemaDekor(temaId, palet, jenis) {
    prevState.mode = "tema";
    const d = state.desain || {};
    const info = (d.daftar_tema_dekor || []).find((x) => x.id === temaId);
    const nama = info ? info.nama : temaId;
    const jns = jenis || state.jenisPratinjauDekor || "tabel";
    state.jenisPratinjauDekor = jns;
    const daftarJenis = [
      { id: "tabel", label: "Tabel" },
      { id: "katalog", label: "Katalog" },
      { id: "tim", label: "Tim" },
      { id: "pengantar", label: "Pengantar" },
    ];
    prevState.labelJudul = `${nama} — ${daftarJenis.find((x) => x.id === jns)?.label || "Tabel"}`;
    bersihkanKontrolPrev();
    prevState.pilOpsi = daftarJenis.map((item) => ({
      label: item.label,
      aktif: item.id === jns,
      klik: () => setPratinjauTemaDekor(temaId, palet, item.id),
    }));
    renderPilPratinjau();
    $("#labelPratinjauDesain").textContent = `Pratinjau · ${prevState.labelJudul}`;
    const bingkai = $("#bingkaiPratinjauMini");
    if (bingkai) bingkai.classList.remove("mode-dekor");
    $("#imgPratinjauDesain").src =
      `/podes/api/desain/pratinjau-tema/${encodeURIComponent(temaId)}?lebar=520&jenis=${encodeURIComponent(jns)}&kustom=1${queryPaletWarna(palet)}&t=${Date.now()}`;
  }

  async function muatPratinjauNaskah(opsi = {}) {
    if ("bagian" in opsi) prevState.bagian = opsi.bagian;
    if ("sub" in opsi) prevState.sub = opsi.sub || "";
    if ("halaman" in opsi) prevState.halaman = Math.max(1, opsi.halaman);
    if ("drafFn" in opsi) prevState.drafFn = opsi.drafFn;
    if ("judul" in opsi) prevState.labelJudul = opsi.judul;
    if ("pilOpsi" in opsi) prevState.pilOpsi = opsi.pilOpsi || [];
    prevState.mode = "naskah";

    const pal = $("#pratinjauPaletMini");
    if (pal) pal.hidden = true;
    const bingkai = $("#bingkaiPratinjauMini");
    if (bingkai) {
      bingkai.classList.remove("mode-dekor");
      bingkai.classList.add("memuat");
    }
    $("#labelPratinjauDesain").textContent = prevState.labelJudul || "Pratinjau halaman";
    $("#statusMuatPrev").hidden = false;
    renderPilPratinjau();

    const mySeq = ++prevState.seq;
    const draf = typeof prevState.drafFn === "function" ? prevState.drafFn() : null;
    try {
      const res = await fetch("/podes/api/desain/pratinjau-naskah", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          bagian: prevState.bagian,
          sub: prevState.sub,
          halaman: prevState.halaman,
          lebar: 540,
          draf,
        }),
      });
      if (!res.ok || mySeq !== prevState.seq) return;
      const total = Number(res.headers.get("X-Total-Halaman") || "1");
      const aktif = Number(res.headers.get("X-Halaman-Aktif") || "1");
      const blob = await res.blob();
      if (mySeq !== prevState.seq) return;
      if (prevState.blobUrl) URL.revokeObjectURL(prevState.blobUrl);
      prevState.blobUrl = URL.createObjectURL(blob);
      prevState.totalHal = Math.max(1, total);
      prevState.halaman = Math.max(1, Math.min(prevState.totalHal, aktif));
      $("#imgPratinjauDesain").src = prevState.blobUrl;
      renderKontrolHalPrev();
    } catch (_) {
      // Abaikan kegagalan pratinjau sementara saat mengetik cepat
    } finally {
      if (mySeq === prevState.seq) {
        if (bingkai) bingkai.classList.remove("memuat");
        $("#statusMuatPrev").hidden = true;
      }
    }
  }

  function jadwalkanPratinjauNaskah(tundaMs = 450) {
    if (prevState.mode !== "naskah") return;
    clearTimeout(prevState.timer);
    prevState.timer = setTimeout(() => muatPratinjauNaskah(), tundaMs);
  }

  function ambilDrafRingkasan() {
    return { id: $("#ringTeksId").value, en: $("#ringTeksEn").value };
  }
  function ambilDrafPengantar() {
    return {
      nama_kepala: $("#pengNama").value,
      tempat: $("#pengTempat").value,
      bulan_id: $("#pengBulanId").value,
      bulan_en: $("#pengBulanEn").value,
      jabatan_id: $("#pengJabId").value,
      jabatan_en: $("#pengJabEn").value,
      teks_id: $("#pengTeksId").value,
      teks_en: $("#pengTeksEn").value,
    };
  }
  function ambilDrafKatalog() {
    return {
      volume: $("#katVolume").value,
      nomor_publikasi: $("#katNomor").value,
      kode_katalog: $("#katKode").value,
      issn: $("#katIssn").value,
      isbn: $("#katIsbn").value,
      ukuran_buku: $("#katUkuran").value,
      tanggal_terbit_id: $("#katTglId").value,
      tanggal_terbit_en: $("#katTglEn").value,
      sumber_ilustrasi: $("#katIlustrasi").value,
      penyusun_id: $("#katPenyusunId").value,
      penyusun_en: $("#katPenyusunEn").value,
      penyusun_naskah_id: $("#katPenyusunId").value,
      penyusun_naskah_en: $("#katPenyusunEn").value,
      penyunting_id: $("#katPenyuntingId").value,
      penyunting_en: $("#katPenyuntingEn").value,
      pembuat_kover_id: $("#katKoverId").value,
      pembuat_kover_en: $("#katKoverEn").value,
      penerbit_id: $("#katPenerbitId").value,
      penerbit_en: $("#katPenerbitEn").value,
    };
  }

  function tampilPratinjauTabDesain(tab) {
    if (tab === "kuesioner" && state.desain && state.desain.kuesioner && state.desain.kuesioner.ada) {
      const n = state.desain.kuesioner.jumlah_halaman || 1;
      const h = Math.min(state.halKuesionerAktif || 1, n);
      setPratinjauDesain("kuesioner", `Kuesioner hal. ${h}/${n}`, h);
    } else if (tab === "dekorasi" && state.desain) {
      setPratinjauTemaDekor(state.desain.tema_dekorasi || "bps_2026");
    } else if (tab === "warna" && state.desain) {
      renderPratinjauTabelWarna(true);
    } else if (tab === "ringkasan") {
      const pilih = (hal) => muatPratinjauNaskah({
        bagian: "ringkasan",
        halaman: hal,
        drafFn: ambilDrafRingkasan,
        judul: "Ringkasan Eksekutif",
        pilOpsi: [
          { label: "Indonesia", aktif: hal === 1, klik: () => pilih(1) },
          { label: "English", aktif: hal === 2, klik: () => pilih(2) },
        ],
      });
      pilih(1);
    } else if (tab === "pengantar") {
      const pilih = (hal) => muatPratinjauNaskah({
        bagian: "pengantar",
        halaman: hal,
        drafFn: ambilDrafPengantar,
        judul: "Kata Pengantar",
        pilOpsi: [
          { label: "ID (hal. v)", aktif: hal === 1, klik: () => pilih(1) },
          { label: "EN (hal. vi)", aktif: hal === 2, klik: () => pilih(2) },
        ],
      });
      pilih(1);
    } else if (tab === "tim") {
      tampilPratinjauTimAtauKatalog("tim");
    } else if (tab === "naskah" && window.PodesNaskah) {
      window.PodesNaskah.pratinjauAktif();
    } else if (state.desain) {
      const kode = state.slotAktif || "sampul_depan";
      setPratinjauDesain(kode, labelSlot(kode));
    }
  }

  function tampilPratinjauTimAtauKatalog(subTab) {
    const isKat = subTab === "katalog";
    muatPratinjauNaskah({
      bagian: isKat ? "katalog" : "tim",
      halaman: 1,
      drafFn: isKat ? ambilDrafKatalog : () => ({ peran_kustom: peranTimEdit }),
      judul: isKat ? "Halaman Katalog (hal. ii)" : "Tim Penyusun (hal. iii)",
      pilOpsi: [
        { label: "Tim", aktif: !isKat, klik: () => tampilPratinjauTimAtauKatalog("tim") },
        { label: "Katalog", aktif: isKat, klik: () => tampilPratinjauTimAtauKatalog("katalog") },
      ],
    });
  }

  const LANGKAH_ZOOM = [1, 1.25, 1.5, 1.75, 2, 2.5, 3];
  let zoomSkala = 1;

  function terapkanZoom(skalaBaru) {
    const s = Math.max(1, Math.min(3, Number(skalaBaru) || 1));
    zoomSkala = s;
    const img = $("#imgZoom");
    const isi = img ? img.parentElement : null;
    if (img && isi) {
      if (s <= 1) {
        img.style.width = "";
        img.style.height = "";
        img.style.maxWidth = "";
        img.style.maxHeight = "";
        img.style.margin = "auto";
        isi.classList.remove("bisa-geser", "menggeser");
      } else {
        const dasarH = Math.max(240, isi.clientHeight - 28);
        img.style.maxWidth = "none";
        img.style.maxHeight = "none";
        img.style.height = `${Math.round(dasarH * s)}px`;
        img.style.width = "auto";
        img.style.margin = "0 auto";
        isi.classList.add("bisa-geser");
      }
    }
    const lbl = $("#zoomReset");
    if (lbl) lbl.textContent = `${Math.round(s * 100)}%`;
    const btnMin = $("#zoomKurang");
    const btnPlus = $("#zoomTambah");
    if (btnMin) btnMin.disabled = s <= 1;
    if (btnPlus) btnPlus.disabled = s >= 3;
  }

  function geserZoom(arah) {
    const idx = LANGKAH_ZOOM.findIndex((x) => Math.abs(x - zoomSkala) < 0.01);
    const cur = idx === -1 ? 0 : idx;
    const next = Math.max(0, Math.min(LANGKAH_ZOOM.length - 1, cur + arah));
    terapkanZoom(LANGKAH_ZOOM[next]);
  }

  async function bukaZoomPratinjauMini(halOverride) {
    prevState.zoomMode = "mini";
    const modal = $("#modalZoom");
    terapkanZoom(1);
    if (prevState.mode === "naskah") {
      const h = halOverride || prevState.halaman || 1;
      $("#labelZoom").textContent = `${prevState.labelJudul} — Hal. ${h} / ${prevState.totalHal}`;
      $("#zoomPrev").hidden = prevState.totalHal <= 1;
      $("#zoomNext").hidden = prevState.totalHal <= 1;
      const draf = typeof prevState.drafFn === "function" ? prevState.drafFn() : null;
      const res = await fetch("/podes/api/desain/pratinjau-naskah", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bagian: prevState.bagian, sub: prevState.sub, halaman: h, lebar: 860, draf }),
      });
      if (res.ok) {
        const blob = await res.blob();
        $("#imgZoom").src = URL.createObjectURL(blob);
        prevState.halaman = Number(res.headers.get("X-Halaman-Aktif") || h);
        prevState.totalHal = Number(res.headers.get("X-Total-Halaman") || prevState.totalHal);
        $("#labelZoom").textContent = `${prevState.labelJudul} — Hal. ${prevState.halaman} / ${prevState.totalHal}`;
        modal.hidden = false;
      }
    } else {
      $("#labelZoom").textContent = prevState.labelJudul || "Pratinjau";
      $("#zoomPrev").hidden = true;
      $("#zoomNext").hidden = true;
      $("#imgZoom").src = $("#imgPratinjauDesain").src.replace(/lebar=\d+/, "lebar=860");
      modal.hidden = false;
    }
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
          ${info && info.kustom ? '<button type="button" class="tautan hapus-slot">Reset</button>' : '<span class="mono" style="color:var(--redup)">bawaan</span>'}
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

  function labelSlot(slot) {
    const d = state.desain || {};
    const hitSlot = (d.daftar_slot || []).find((x) => x.kode === slot);
    if (hitSlot) return hitSlot.label;
    const hitDek = (d.daftar_dekor || []).find((x) => x.kode === slot);
    if (hitDek) return hitDek.label;
    return slot.replace(/_/g, " ");
  }

  async function pilihTemaDekorasi(temaId) {
    sibuk(true);
    try {
      const res = await api("/podes/api/desain/tema-dekorasi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tema: temaId }),
      });
      state.desain = { ...state.desain, ...res.desain };
      renderTabDekorasi();
      renderPratinjauTabelWarna(true);
      setPratinjauTemaDekor(temaId);
      const info = (state.desain.daftar_tema_dekor || []).find((x) => x.id === temaId);
      toast(`Template dekorasi "${info ? info.nama : temaId}" diterapkan.`);
    } catch (e) {
      toast(e.message, true);
    } finally {
      sibuk(false);
    }
  }

  function renderTabDekorasi() {
    const d = state.desain;
    const grid = $("#gridDekor");
    const gridTema = $("#gridTemaDekor");
    if (!d || !grid) return;
    const ts = Date.now();
    const temaAktif = d.tema_dekorasi || "bps_2026";
    const qPal = queryPaletWarna();

    if (gridTema) {
      gridTema.innerHTML = "";
      const infoAktif = (d.daftar_tema_dekor || []).find((x) => x.id === temaAktif);
      const chip = $("#chipTemaDekor");
      if (chip && infoAktif) chip.textContent = `Aktif: ${infoAktif.nama}`;

      (d.daftar_tema_dekor || []).forEach((t) => {
        const aktif = t.id === temaAktif;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "kartu-tema-dekor" + (aktif ? " aktif" : "");
        btn.dataset.tema = t.id;
        btn.innerHTML = `
          <div class="bungkus-mini-b5">
            <img src="/podes/api/desain/pratinjau-tema/${encodeURIComponent(t.id)}?lebar=220${qPal}&t=${ts}" alt="${esc(t.nama)}" loading="lazy">
            ${aktif ? '<span class="badge-terpilih">Aktif</span>' : ""}
          </div>
          <span class="tag-tema mono">${esc(t.kategori || "")}</span>
          <b>${esc(t.nama)}</b>
          <small>${esc(t.sub || "")}</small>
        `;
        btn.onclick = () => pilihTemaDekorasi(t.id);
        gridTema.appendChild(btn);
      });
    }

    grid.innerHTML = "";
    (d.daftar_dekor || []).forEach((s) => {
      const info = (d.dekorasi || {})[s.kode];
      const card = document.createElement("div");
      card.className = "kartu-dekor" + (state.dekorAktif === s.kode ? " aktif" : "");
      card.dataset.slot = s.kode;
      card.title = "Klik untuk pratinjau bagian ini · Seret PNG/JPG/PDF ke sini untuk mengganti";
      card.innerHTML = `
        <div class="dekor-kanvas">
          <img src="/podes/api/desain/pratinjau/${s.kode}?lebar=380${qPal}&t=${ts}" alt="${esc(s.label)}" draggable="false">
        </div>
        <b>${esc(s.label)}</b>
        <small class="dekor-ket">${esc(s.ket || "")}</small>
        <div class="slot-aksi">
          <label class="tautan">Ganti<input type="file" accept=".png,.jpg,.jpeg,.pdf" hidden></label>
          ${info && info.kustom ? '<button type="button" class="tautan hapus-slot">Reset ke template</button>' : '<span class="mono" style="color:var(--redup)">ikut template</span>'}
        </div>
      `;
      card.addEventListener("click", (ev) => {
        if (ev.target.closest("label") || ev.target.closest("button") || ev.target.tagName === "INPUT") return;
        state.dekorAktif = s.kode;
        $$(".kartu-dekor.aktif", grid).forEach((el) => el.classList.remove("aktif"));
        card.classList.add("aktif");
        setPratinjauTemaDekor(temaAktif, null, SLOT_DEKOR_KE_JENIS[s.kode] || "tabel");
      });
      card.querySelector('input[type="file"]').onchange = (ev) => {
        const f = ev.target.files[0];
        if (f) {
          state.dekorAktif = s.kode;
          unggahSlot(s.kode, f);
        }
        ev.target.value = "";
      };
      const btnHapus = card.querySelector(".hapus-slot");
      if (btnHapus) btnHapus.onclick = () => {
        state.dekorAktif = s.kode;
        hapusSlot(s.kode);
      };
      card.addEventListener("dragover", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        card.classList.add("seret-masuk");
      });
      card.addEventListener("dragleave", (ev) => {
        if (!card.contains(ev.relatedTarget)) card.classList.remove("seret-masuk");
      });
      card.addEventListener("drop", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        $("#tiraiSeret").hidden = true;
        card.classList.remove("seret-masuk");
        const f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
        if (!f) return;
        state.dekorAktif = s.kode;
        unggahSlot(s.kode, f);
      });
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
      renderTabDekorasi();
      renderTabKuesioner();
      renderTabPengantar();
      renderTabIdml();
      if (slot === "kuesioner") {
        const n = (state.desain.kuesioner && state.desain.kuesioner.jumlah_halaman) || 1;
        setPratinjauDesain("kuesioner", `Kuesioner — Halaman 1 / ${n}`, 1);
        toast(`PDF Kuesioner diperbarui (${n} halaman).`);
      } else if (SLOT_DEKOR_KE_JENIS[slot]) {
        setPratinjauTemaDekor((state.desain && state.desain.tema_dekorasi) || "bps_2026", null, SLOT_DEKOR_KE_JENIS[slot]);
        toast("Dekorasi pinggir diperbarui — lihat hasil di pratinjau halaman.");
      } else {
        if (slot !== "idml_kustom") setPratinjauDesain(slot, labelSlot(slot));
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
      renderTabDekorasi();
      renderTabKuesioner();
      renderTabPengantar();
      renderTabIdml();
      if (slot === "kuesioner") {
        const n = (state.desain.kuesioner && state.desain.kuesioner.jumlah_halaman) || 1;
        setPratinjauDesain("kuesioner", `Kuesioner — Halaman 1 / ${n}`, 1);
      } else if (SLOT_DEKOR_KE_JENIS[slot]) {
        setPratinjauTemaDekor((state.desain && state.desain.tema_dekorasi) || "bps_2026", null, SLOT_DEKOR_KE_JENIS[slot]);
      } else if (slot !== "idml_kustom" && slot !== "ttd") {
        setPratinjauDesain(slot, labelSlot(slot));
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
      ? "Sedang memakai naskah hasil suntingan manual."
      : "Tersusun otomatis dari angka 62 tabel aktif.";
    pasangAutoTinggi();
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
    const btnRp = $("#btnResetPengantar");
    if (btnRp) btnRp.hidden = !d.pengantar_disunting;
  }

  let peranTimEdit = [];

  function renderDaftarPeranTim() {
    const wadah = $("#daftarPeranTim");
    if (!wadah) return;
    wadah.innerHTML = "";
    peranTimEdit.forEach((pr, idx) => {
      const card = document.createElement("div");
      card.className = "baris-peran-tim";
      card.innerHTML = `
        <div class="bar-butir-pt">
          <span class="mono kecil">PERAN #${idx + 1}</span>
          <div class="aksi-butir">
            <button type="button" class="btn-mini" data-aksi="naik" title="Geser naik" ${idx === 0 ? "disabled" : ""}>&#8593;</button>
            <button type="button" class="btn-mini" data-aksi="turun" title="Geser turun" ${idx === peranTimEdit.length - 1 ? "disabled" : ""}>&#8595;</button>
            <button type="button" class="btn-mini bahaya" data-aksi="hapus" title="Hapus peran">Hapus</button>
          </div>
        </div>
        <div class="grid-peran-tim">
          <label><span class="mono">Peran (ID)</span><input type="text" data-f="judul_id" value="${esc(pr.judul_id || "")}" placeholder="Mis. Kontributor"></label>
          <label><span class="mono">Role (EN)</span><input type="text" data-f="judul_en" value="${esc(pr.judul_en || "")}" placeholder="e.g. Contributors"></label>
          <label class="penuh"><span class="mono">Nama (pisahkan dengan ; )</span><input type="text" data-f="nama" value="${esc(pr.nama || "")}" placeholder="Nama 1; Nama 2"></label>
        </div>
      `;
      $$("input[data-f]", card).forEach((inp) => {
        inp.oninput = () => {
          peranTimEdit[idx][inp.dataset.f] = inp.value;
          if (state.tabDesainAktif === "tim" && prevState.bagian === "tim") jadwalkanPratinjauNaskah();
        };
      });
      card.querySelector('[data-aksi="naik"]').onclick = () => {
        if (idx <= 0) return;
        const tmp = peranTimEdit[idx - 1];
        peranTimEdit[idx - 1] = peranTimEdit[idx];
        peranTimEdit[idx] = tmp;
        renderDaftarPeranTim();
        if (state.tabDesainAktif === "tim") tampilPratinjauTimAtauKatalog("tim");
      };
      card.querySelector('[data-aksi="turun"]').onclick = () => {
        if (idx >= peranTimEdit.length - 1) return;
        const tmp = peranTimEdit[idx + 1];
        peranTimEdit[idx + 1] = peranTimEdit[idx];
        peranTimEdit[idx] = tmp;
        renderDaftarPeranTim();
        if (state.tabDesainAktif === "tim") tampilPratinjauTimAtauKatalog("tim");
      };
      card.querySelector('[data-aksi="hapus"]').onclick = () => {
        peranTimEdit.splice(idx, 1);
        renderDaftarPeranTim();
        if (state.tabDesainAktif === "tim") tampilPratinjauTimAtauKatalog("tim");
      };
      wadah.appendChild(card);
    });
    if (!peranTimEdit.length) {
      wadah.innerHTML = '<div class="kosong-tengah" style="padding:20px">Belum ada peran. Klik <b>+ Tambah Peran</b> atau <b>Kembalikan bawaan</b>.</div>';
    }
  }

  function renderTabTimKatalog() {
    const d = state.desain;
    if (!d) return;
    const t = d.tim || {};
    const sumberPeran = Array.isArray(t.peran_aktif) && t.peran_aktif.length
      ? t.peran_aktif
      : [
          { judul_id: "Pengarah", judul_en: "Director", nama: t.pengarah || "" },
          { judul_id: "Penanggung Jawab", judul_en: "Person in Charge", nama: t.penanggung_jawab || "" },
          { judul_id: "Penyunting", judul_en: "Editors", nama: t.penyunting || "" },
          { judul_id: "Pengolah Data, Penulis Naskah, dan Penerjemah", judul_en: "Data Processors, Writers, and Translators", nama: t.pengolah || "" },
          { judul_id: "Penata Letak", judul_en: "Layouters", nama: t.penata_letak || "" },
        ];
    peranTimEdit = sumberPeran.map((p) => ({
      judul_id: p.judul_id || "",
      judul_en: p.judul_en || "",
      nama: p.nama || "",
    }));
    renderDaftarPeranTim();
    const btnRt = $("#btnResetTim");
    if (btnRt) btnRt.hidden = !d.tim_disunting;

    const k = d.katalog || {};
    $("#katVolume").value = k.volume || "";
    $("#katNomor").value = k.nomor_publikasi || "";
    $("#katKode").value = k.kode_katalog || "";
    $("#katIssn").value = k.issn || "";
    $("#katIsbn").value = k.isbn || "";
    $("#katUkuran").value = k.ukuran_buku || "";
    $("#katTglId").value = k.tanggal_terbit_id || "";
    $("#katTglEn").value = k.tanggal_terbit_en || "";
    $("#katIlustrasi").value = k.sumber_ilustrasi || "";
    $("#katPenyusunId").value = k.penyusun_naskah_id || k.penyusun_id || "";
    $("#katPenyusunEn").value = k.penyusun_naskah_en || k.penyusun_en || "";
    $("#katPenyuntingId").value = k.penyunting_id || k.penyusun_id || "";
    $("#katPenyuntingEn").value = k.penyunting_en || k.penyusun_en || "";
    $("#katKoverId").value = k.pembuat_kover_id || k.penyusun_id || "";
    $("#katKoverEn").value = k.pembuat_kover_en || k.penyusun_en || "";
    $("#katPenerbitId").value = k.penerbit_id || "";
    $("#katPenerbitEn").value = k.penerbit_en || "";
    const btnRk = $("#btnResetKatalog");
    if (btnRk) btnRk.hidden = !d.katalog_disunting;
  }

  let timerPratinjauWarna = null;

  function renderPratinjauTabelWarna(segera = false) {
    const p = state.warnaEdit || {};
    const kertas = $("#kertasPratinjauTabel");
    if (!kertas) return;
    const aks = p.aksen || "#F89039";
    const hdr = p.header || "#FBAF25";
    const sub = p.sub_total || "#FECD64";
    const b1 = p.belang1 || "#FFEFBC";
    const b2 = p.belang2 || "#FFFBEF";

    kertas.style.setProperty("--w-aksen", aks);
    kertas.style.setProperty("--w-header", hdr);
    kertas.style.setProperty("--w-header-teks", warnaKontrasHex(hdr));
    kertas.style.setProperty("--w-subtotal", sub);
    kertas.style.setProperty("--w-subtotal-teks", warnaKontrasHex(sub));
    kertas.style.setProperty("--w-belang1", b1);
    kertas.style.setProperty("--w-belang2", b2);

    const d = state.desain || {};
    const temaId = d.tema_dekorasi || "bps_2026";
    const infoTema = (d.daftar_tema_dekor || []).find((x) => x.id === temaId);
    const lblTema = $("#labelTemaDiWarna");
    if (lblTema) lblTema.textContent = `Template: ${infoTema ? infoTema.nama : "Resmi BPS 2026"}`;

    const lencana = $("#prevLencanaHal");
    if (lencana) {
      const gaya = (infoTema && infoTema.gaya_nomor) || "lingkaran";
      lencana.className = `lencana-hal-prev gaya-${gaya}`;
    }

    const leg = $("#legendaPeranPrev");
    if (leg) {
      const itemLeg = [
        ["Aksen & dekorasi", aks],
        ["Kepala tabel", hdr],
        ["Nomor & total", sub],
        ["Belang 1", b1],
        ["Belang 2", b2],
      ];
      leg.innerHTML = itemLeg
        .map(([lbl, hx]) => `<span><i style="background:${esc(hx)}"></i>${esc(lbl)} <code class="mono">${esc(hx)}</code></span>`)
        .join("");
    }

    const muatGambarDekor = () => {
      const ts = Date.now();
      const qPal = queryPaletWarna(p);
      const imgAtas = $("#prevWarnaDekorAtas");
      const imgBawah = $("#prevWarnaDekorBawah");
      if (imgAtas) {
        imgAtas.style.objectPosition = temaId === "bps_2026" ? "center" : "top";
        imgAtas.src = `/podes/api/desain/pratinjau/dekor_header?lebar=640${qPal}&t=${ts}`;
      }
      if (imgBawah) {
        const tampilBawah = temaId !== "bps_2025";
        imgBawah.hidden = !tampilBawah;
        if (tampilBawah) imgBawah.src = `/podes/api/desain/pratinjau/dekor_footer?lebar=220${qPal}&t=${ts}`;
      }
      if (state.tabDesainAktif === "warna") {
        setPratinjauTemaDekor(temaId, p);
      }
    };
    clearTimeout(timerPratinjauWarna);
    if (segera) muatGambarDekor();
    else timerPratinjauWarna = setTimeout(muatGambarDekor, 180);
  }

  function renderTabWarna() {
    const wi = state.warnaInfo;
    if (!wi || !state.warnaEdit) return;
    const gp = $("#gridPresetWarna");
    gp.innerHTML = "";
    wi.preset.forEach((pr) => {
      const btn = document.createElement("button");
      btn.type = "button";
      const cocok = (state.warnaEdit.aksen || "").toUpperCase() === pr.utama.toUpperCase();
      btn.className = "tombol-preset" + (cocok ? " aktif" : "");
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
        renderTabDekorasi();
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
        renderPratinjauTabelWarna(false);
      };
      tInp.onchange = () => {
        if (/^#?[0-9a-fA-F]{6}$/.test(tInp.value.trim())) {
          const h = "#" + tInp.value.trim().replace("#", "").toUpperCase();
          state.warnaEdit[p.kunci] = h;
          cInp.value = h;
          tInp.value = h;
          renderMiniPalet();
          renderPratinjauTabelWarna(true);
        }
      };
      dp.appendChild(row);
    });
    renderMiniPalet();
    renderPratinjauTabelWarna(true);
  }

  function renderMiniPalet() {
    const p = state.warnaEdit || {};
    const el = $("#pratinjauPaletMini");
    if (!el) return;
    el.hidden = state.tabDesainAktif !== "warna";
    el.innerHTML = ["aksen", "header", "sub_total", "belang1", "belang2"]
      .map((k) => `<i title="${k}: ${esc(p[k] || "")}" style="background:${esc(p[k] || "#ccc")}"></i>`)
      .join("");
  }

  function renderTabIdml() {
    const d = state.desain;
    if (!d) return;
    $("#namaTemplateIdml").textContent = d.idml.nama || "Publikasi Podes 2026 - Kabko.idml";
    $("#statusTemplateIdml").textContent = d.idml.kustom ? "Template kustom yang diunggah pengguna" : "Template resmi BPS bawaan aplikasi";
    const ketIdml = $("#ketTemplateIdml");
    if (ketIdml) {
      ketIdml.textContent = d.idml.kustom
        ? "Saat ini memakai berkas kustom Anda. Anda bisa menggantinya atau kembali ke template resmi bawaan."
        : "Template resmi sudah terpasang. Unggah berkas baru hanya bila BPS Pusat merilis pembaruan.";
    }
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
      tautan.push(`<a class="tombol kecil utama" href="/podes/api/unduh/pdf">Unduh PDF B5 (${hasil.pdf.ukuran_kb} KB)</a>`);
    }
    if (hasil.idml.zip_ada) {
      tautan.push(`<a class="tombol kecil" href="/podes/api/unduh/idml_zip">Paket IDML (.zip, ${hasil.idml.zip_kb} KB)</a>`);
    }
    if (hasil.idml.ada) {
      tautan.push(`<a class="tombol kecil" href="/podes/api/unduh/idml">File .idml</a>`);
    }
    if (hasil.indesign && hasil.indesign.pdf_ada) {
      tautan.push(`<a class="tombol kecil utama" href="/podes/api/unduh/indesign_pdf">PDF InDesign</a>`);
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
    terapkanZoom(1);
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
      b.innerHTML = `<span>${esc(item.label)}</span><span class="mono" style="color:var(--redup)">${esc(item.sub)}</span>`;
      b.onclick = () => { $("#modalCari").hidden = true; item.aksi(); };
      box.appendChild(b);
    });
  }

  function bukaModalEdisi() {
    const d = state.keadaan;
    if (!d) return;
    const box = $("#daftarEdisiModal");
    box.innerHTML = d.daftar_edisi
      .map((th) => `<button type="button" class="tombol kecil ${th === d.edisi ? "utama" : ""}" data-th="${th}">${th}</button>`)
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
        if (b.dataset.tab !== "naskah" && window.PodesNaskah && window.PodesNaskah.keluarFokus) {
          window.PodesNaskah.keluarFokus();
        }
        state.tabDesainAktif = b.dataset.tab;
        $$("#subtabDesain button").forEach((x) => x.classList.toggle("aktif", x === b));
        $$(".tab-desain").forEach((sec) => { sec.hidden = sec.dataset.tab !== b.dataset.tab; });
        pasangAutoTinggi();
        requestAnimationFrame(() => pasangAutoTinggi());
        tampilPratinjauTabDesain(b.dataset.tab);
      };
    });

    let resizeTimer = null;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => pasangAutoTinggi(), 120);
    });

    // Live preview controls & zoom
    $("#prevHalPrev").onclick = () => { if (prevState.halaman > 1) muatPratinjauNaskah({ halaman: prevState.halaman - 1 }); };
    $("#prevHalNext").onclick = () => { if (prevState.halaman < prevState.totalHal) muatPratinjauNaskah({ halaman: prevState.halaman + 1 }); };
    $("#btnZoomPratinjauMini").onclick = () => bukaZoomPratinjauMini();
    $("#bingkaiPratinjauMini").onclick = () => bukaZoomPratinjauMini();

    // Debounced live updates while typing in Ringkasan / Pengantar / Katalog
    ["#ringTeksId", "#ringTeksEn", "#ringPeriodeId", "#ringPeriodeEn"].forEach((sel) => {
      const el = $(sel);
      if (el) el.addEventListener("input", () => { if (state.tabDesainAktif === "ringkasan") jadwalkanPratinjauNaskah(); });
    });
    ["#pengNama", "#pengTempat", "#pengBulanId", "#pengBulanEn", "#pengJabId", "#pengJabEn", "#pengTeksId", "#pengTeksEn"].forEach((sel) => {
      const el = $(sel);
      if (el) el.addEventListener("input", () => { if (state.tabDesainAktif === "pengantar") jadwalkanPratinjauNaskah(); });
    });
    ["#katVolume", "#katNomor", "#katKode", "#katIssn", "#katIsbn", "#katUkuran", "#katTglId", "#katTglEn", "#katIlustrasi", "#katPenyusunId", "#katPenyusunEn", "#katPenyuntingId", "#katPenyuntingEn", "#katKoverId", "#katKoverEn", "#katPenerbitId", "#katPenerbitEn"].forEach((sel) => {
      const el = $(sel);
      if (el) {
        el.addEventListener("focus", () => { if (state.tabDesainAktif === "tim" && prevState.bagian !== "katalog") tampilPratinjauTimAtauKatalog("katalog"); });
        el.addEventListener("input", () => {
          if (state.tabDesainAktif === "tim") {
            if (prevState.bagian !== "katalog") tampilPratinjauTimAtauKatalog("katalog");
            else jadwalkanPratinjauNaskah();
          }
        });
      }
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
        renderTabPengantar();
        toast("Kata Pengantar disimpan.");
      } catch (e) { toast(e.message, true); }
    };
    $("#btnResetPengantar").onclick = async () => {
      try {
        const res = await api("/podes/api/desain/teks/pengantar/kembalikan", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        state.desain = { ...state.desain, ...res.desain };
        renderTabPengantar();
        toast("Kata Pengantar dikembalikan ke bawaan.");
      } catch (e) { toast(e.message, true); }
    };

    $("#btnTambahPeranTim").onclick = () => {
      peranTimEdit.push({ judul_id: "", judul_en: "", nama: "" });
      renderDaftarPeranTim();
    };
    $("#btnSimpanTim").onclick = async () => {
      try {
        const bersih = peranTimEdit.filter((p) => (p.judul_id || p.judul_en || p.nama).trim());
        const res = await api("/podes/api/desain/teks/tim", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ peran_kustom: bersih }),
        });
        state.desain = { ...state.desain, ...res.desain };
        renderTabTimKatalog();
        toast("Tim Penyusun disimpan.");
      } catch (e) { toast(e.message, true); }
    };
    $("#btnResetTim").onclick = async () => {
      try {
        const res = await api("/podes/api/desain/teks/tim/kembalikan", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        state.desain = { ...state.desain, ...res.desain };
        renderTabTimKatalog();
        toast("Tim Penyusun dikembalikan ke 5 peran bawaan.");
      } catch (e) { toast(e.message, true); }
    };

    $("#btnSamakanPeranKat").onclick = () => {
      $("#katPenyuntingId").value = $("#katPenyusunId").value;
      $("#katPenyuntingEn").value = $("#katPenyusunEn").value;
      $("#katKoverId").value = $("#katPenyusunId").value;
      $("#katKoverEn").value = $("#katPenyusunEn").value;
      if (state.tabDesainAktif === "tim") tampilPratinjauTimAtauKatalog("katalog");
      toast("Penyunting & Pembuat Kover disamakan dengan Penyusun Naskah.");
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
            isbn: $("#katIsbn").value,
            ukuran_buku: $("#katUkuran").value,
            tanggal_terbit_id: $("#katTglId").value,
            tanggal_terbit_en: $("#katTglEn").value,
            sumber_ilustrasi: $("#katIlustrasi").value,
            penyusun_id: $("#katPenyusunId").value,
            penyusun_en: $("#katPenyusunEn").value,
            penyusun_naskah_id: $("#katPenyusunId").value,
            penyusun_naskah_en: $("#katPenyusunEn").value,
            penyunting_id: $("#katPenyuntingId").value,
            penyunting_en: $("#katPenyuntingEn").value,
            pembuat_kover_id: $("#katKoverId").value,
            pembuat_kover_en: $("#katKoverEn").value,
            penerbit_id: $("#katPenerbitId").value,
            penerbit_en: $("#katPenerbitEn").value,
          }),
        });
        state.desain = { ...state.desain, ...res.desain };
        renderTabTimKatalog();
        toast("Katalog edisi disimpan.");
      } catch (e) { toast(e.message, true); }
    };
    $("#btnResetKatalog").onclick = async () => {
      try {
        const res = await api("/podes/api/desain/teks/katalog/kembalikan", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        state.desain = { ...state.desain, ...res.desain };
        renderTabTimKatalog();
        toast("Katalog edisi dikembalikan ke bawaan.");
      } catch (e) { toast(e.message, true); }
    };

    const btnEditT = $("#btnEditTeksTabel");
    if (btnEditT) {
      btnEditT.onclick = () => {
        if (state.tabelAktif && window.PodesNaskah) {
          window.PodesNaskah.bukaEditTabel(state.tabelAktif);
        }
      };
    }

    $("#btnSimpanWarna").onclick = async () => {
      try {
        const res = await api("/podes/api/warna", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ palet: state.warnaEdit }),
        });
        state.warnaInfo.palet = res.palet;
        state.warnaEdit = { ...res.palet };
        renderTabWarna();
        renderTabDekorasi();
        toast("Warna tema diterapkan untuk PDF, dekorasi & IDML.");
      } catch (e) { toast(e.message, true); }
    };
    $("#btnResetWarna").onclick = async () => {
      try {
        const res = await api("/podes/api/warna/kembalikan", { method: "POST" });
        state.warnaInfo.palet = res.palet;
        state.warnaEdit = { ...res.palet };
        renderTabWarna();
        renderTabDekorasi();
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
    $("#btnPerbesar").onclick = () => { prevState.zoomMode = "buku"; $("#zoomPrev").hidden = false; $("#zoomNext").hidden = false; bukaZoom(state.spreadHal); };
    $("#zoomPrev").onclick = () => {
      if (prevState.zoomMode === "mini" && prevState.mode === "naskah") {
        if (prevState.halaman > 1) bukaZoomPratinjauMini(prevState.halaman - 1);
      } else bukaZoom(state.zoomHal - 1);
    };
    $("#zoomNext").onclick = () => {
      if (prevState.zoomMode === "mini" && prevState.mode === "naskah") {
        if (prevState.halaman < prevState.totalHal) bukaZoomPratinjauMini(prevState.halaman + 1);
      } else bukaZoom(state.zoomHal + 1);
    };
    $("#zoomKurang").onclick = () => geserZoom(-1);
    $("#zoomTambah").onclick = () => geserZoom(1);
    $("#zoomReset").onclick = () => terapkanZoom(1);
    $("#tutupZoom").onclick = () => { $("#modalZoom").hidden = true; };

    // Interaksi pratinjau seperti Otomasi BRS: gulir untuk zoom, klik 2x, seret untuk menggeser
    const areaZoom = $("#modalZoom .isi-zoom");
    if (areaZoom) {
      areaZoom.addEventListener("wheel", (ev) => {
        if ($("#modalZoom").hidden) return;
        ev.preventDefault();
        geserZoom(ev.deltaY < 0 ? 1 : -1);
      }, { passive: false });
      areaZoom.addEventListener("dblclick", () => {
        terapkanZoom(zoomSkala > 1 ? 1 : 1.75);
      });
      let seretZoom = null;
      areaZoom.addEventListener("mousedown", (ev) => {
        if (zoomSkala <= 1 || ev.button !== 0) return;
        seretZoom = { x: ev.clientX, y: ev.clientY, sl: areaZoom.scrollLeft, st: areaZoom.scrollTop };
        areaZoom.classList.add("menggeser");
      });
      window.addEventListener("mousemove", (ev) => {
        if (!seretZoom) return;
        areaZoom.scrollLeft = seretZoom.sl - (ev.clientX - seretZoom.x);
        areaZoom.scrollTop = seretZoom.st - (ev.clientY - seretZoom.y);
      });
      window.addEventListener("mouseup", () => {
        if (!seretZoom) return;
        seretZoom = null;
        areaZoom.classList.remove("menggeser");
      });
    }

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
        $("#zoomPrev").click();
      } else if (!$("#modalZoom").hidden && ev.key === "ArrowRight") {
        $("#zoomNext").click();
      } else if (!$("#modalZoom").hidden && (ev.key === "+" || ev.key === "=")) {
        ev.preventDefault();
        geserZoom(1);
      } else if (!$("#modalZoom").hidden && ev.key === "-") {
        ev.preventDefault();
        geserZoom(-1);
      } else if (!$("#modalZoom").hidden && ev.key === "0") {
        ev.preventDefault();
        terapkanZoom(1);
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
      } else if (state.layar === "desain" && state.tabDesainAktif === "dekorasi") {
        toast("Lepaskan berkas langsung di atas kartu dekorasi yang ingin diganti.", true);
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

  window.PodesApp = {
    state,
    api,
    esc,
    toast,
    sibuk,
    subTahun,
    autoTinggi,
    muatPratinjauNaskah,
    jadwalkanPratinjauNaskah,
    muatKatalogUlang: async () => {
      state.katalog = await api("/podes/api/katalog");
      gambarPohonBab();
      if (state.tabelAktif && state.modeDataKanan === "tabel") {
        await muatTabel(state.tabelAktif);
      }
    },
    muatDesainUlang: async () => {
      const [desain, ringkasan] = await Promise.all([api("/podes/api/desain"), api("/podes/api/ringkasan")]);
      state.desain = desain;
      state.ringkasan = ringkasan;
      renderTabRingkasan();
      renderTabPengantar();
      renderTabTimKatalog();
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    pasangEvent();
    muatAwal();
  });
})();
