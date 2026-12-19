# Jejak Krisis Ekologi Kota Surabaya Awal 1900-an

Dokumenter sejarah bergaya **Vox Mixed-Media Paper Collage & 3D Museum Cutting-Mat** (16:9 · 1920×1080 · 30 fps · `05:52`), tugas UAS **Kebudayaan & Lingkungan 2026/2027** — **Benny Wira Sanjaya** (Ilmu Sejarah, Universitas Padjadjaran).

## Arsitektur Proyek

- `index.html` — Master timeline HyperFrames (`352.0s` / `10.560` frame) untuk preview di Studio.
- `compositions/` — 9 bab seimbang (`25.0s – 50.8s`/bab) sesuai jeda napas asli VO.
- `components/` — 10 modul visual & gerak deterministik (`vox-museum.css`, `vox-museum.js`).
- `audio/master_mix.m4a` — Master stereo (`-15.5 LUFS`) gabungan VO asli, skor *archival cello/felt-piano* dengan *vocal-pocket spectral carving*, serta 4 SFX Foley CC0 Freesound asli + *paper rip*.
- `assets/` — Arsip foto & peta resmi resolusi tinggi (Leiden KITLV CC BY 4.0, Wereldmuseum CC BY-SA 3.0, BnF / Wikimedia PD & CC0), B-roll banjir Modjokerto (Pasca-PD II), font OFL lokal, serta pustaka GSAP lokal.
- `.github/workflows/render-video.yml` — Workflow **9 worker Ubuntu paralel** + FFmpeg stitch & QA sheet 16 frame.
- `docs/BLUEPRINT_ANALISIS_DAN_PENGEMBANGAN.md` — Audit lengkap terhadap Blueprint PDF & audio VO, verifikasi sejarah, dan koreksi teknis.

## Koreksi Layar Wajib yang Diterapkan

1. **Ketabang (1917)**: stempel merah tegas **`1.100 RUMAH KAMPUNG DIBONGKAR`** (~5.500 jiwa; koreksi dari audio `1.900`).
2. **1930–1931**: stempel merah tegas **`KETIDAKPERCAYAAN WARGA TERHADAP APARAT`** (koreksi dari audio `"terhadap rakyat"`).
3. **NPM Mahasiswa**: isi melalui input `student_npm` pada `workflow_dispatch` GitHub Actions (atau variabel `student_npm` di `index.html`).

## Render via GitHub Actions

1. Buka tab **Actions → Render Surabaya 1900 Documentary (9-Worker Parallel Matrix)**.
2. Klik **Run workflow**, masukkan `student_npm` asli Benny Wira Sanjaya dan pilih `quality` (`standard` atau `delivery`).
3. Setelah 9 worker selesai & digabung (~4–7 menit), unduh artifact **`FINAL-Video-UAS-Surabaya-1900an`** berisi `FINAL_Krisis_Ekologi_Surabaya_1900an.mp4` dan `QA_contact_sheet_16.jpg`.
