# Analisis, Pengembangan, & Implementasi Blueprint
**Jejak Krisis Ekologi Kota: Tata Kelola Sampah, Banjir, dan Wabah Kolera di Surabaya Awal 1900-an**
*Benny Wira Sanjaya · Ilmu Sejarah, Universitas Padjadjaran*

---

## 1. Hasil Audit Kritis Terhadap Blueprint PDF & Audio VO

| Temuan | Di Blueprint PDF | Fakta / Realitas Terverifikasi | Perbaikan yang Diterapkan |
|---|---|---|---|
| **Durasi & Frame Count** | Tertulis `05:48` (`10.440` frame) | Audio `VO_Edited_Krisis_Ekologi_Surabaya_1900an (1) (1).mp3` berdurasi eksak **348,276 detik (`05:48,28`)** (`-15,74 LUFS`, mono 44.1 kHz, LRA `2.70 LU`) | Total video dijadikan **352,0 detik (`10.560` frame @ 30fps)** agar kredit akhir bertahan ±3,7s setelah kalimat terakhir — tidak terpotong mendadak oleh `-shortest` |
| **Workflow GitHub Actions PDF** | Memakai `working-directory: scenes/...`, tanpa cache Chromium, tanpa dependensi Mesa/libnss3, dan `npm ci` belum dilengkapi `hyperframes browser ensure` | Akan gagal/sangat lambat di runner Ubuntu GitHub Actions (7 runner mengunduh Chromium berulang kali; tanpa `LIBGL_ALWAYS_SOFTWARE=1` + `--no-browser-gpu` bisa gagal) | Diperbarui dengan **9 worker paralel**, `actions/cache@v4` untuk Chromium/HyperFrames, dependensi OS lengkap, `--no-browser-gpu`, serta validasi `ffprobe` + `loudnorm` otomatis |
| **Pembagian Bab Paralel** | 7 worker (`28.5s` s.d. `76.5s` — `ch06` terlalu berat) | `ch01` (`69.4s`) & `ch06` (`76.5s`) jadi *bottleneck* waktu render | Dipecah menjadi **9 bab seimbang (`25.0s–50.8s`/worker)** sesuai jeda napas asli hasil `silencedetect` → total CI jauh lebih cepat & hemat RAM |
| **Kualitas & Kebocoran Aset `de_locomotief_1927.png`** | Disebut *"Kliping koran De Locomotief 1927"* | Setelah diinspeksi visual, file `Soeangkoepon_1927_in_De_Locomotief.png` ternyata **foto potret pria berpeci**, bukan kliping koran! | Tidak dipakai sebagai kliping koran. Diganti dengan **rekonstruksi tipografi koran periodik berlabel jujur** (*"REKONSTRUKSI TIPOGRAFI DARI TEKS ARSIP"*) sesuai aturan etika dokumenter |
| **`cloud_overlay.png`** | Disebut awan PNG transparan | Setelah diinspeksi, latar berpalet **biru pekat** (halo biru saat di-overlay) | Diganti dengan **`cloud_left.png` & `cloud_right.png` RGBA procedural fBM** bertepi lembut tanpa halo |
| **Arsip Leiden KITLV (yang memblokir bot)** | Diminta unduh manual dari browser (`724255`, `723049`, `725948`, `891391`) | Ditemukan salinan resmi beresolusi tinggi (**2612–3447 px, CC BY 4.0!**) di Wikimedia Commons: **`KITLV 10940` (`724255`), `KITLV 10947` (`723049`), `KITLV 10937`, `KITLV 10944`, `KITLV 10921`, `KITLV 10960`, `KITLV 10958`, `KITLV 1404626` (Kali Mas–Kampong Baroe), `KITLV 1407078` (Kampong Baroe)** + **`TMnr 10010450` vs `10010451`** (*Before/After Kampongverbetering*!) | Seluruh bingkai putih album KITLV A19 dipangkas otomatis ke `assets/photos/cropped/`. Semua foto ≤700px tetap dikurung di `MuseumSpotlightFrame` / Polaroid (tidak pernah ditarik *fullscreen*) |
| **Verifikasi Fakta Sejarah & Slip VO** | 2 koreksi wajib (Ketabang & 1930–31) + `Kemayoran 1928` | Terverifikasi literatur sejarah: **(1) Ketabang 1917 = `1.100` rumah kampung (~5.500 jiwa)** (di VO terucap `1.900`); **(2) 1930–1931 = ketidakpercayaan warga terhadap `aparat`** (di VO terucap `rakyat`); **(3) *Pewarta Soerabaia* 7 Januari 1928** memuat keengganan warga **Kampung Kemayoran** (sekitar Masjid Kemayoran) membayar 1 sen; **(4) `150.188` jiwa (1906)** & **`331.509` jiwa (1930)** terverifikasi *Jaarverslagen Gemeente / Volkstelling 1930* | Ditambahkan komponen ke-9: **`ArchivalCorrectionStamp`** (stempel merah arsip yang menampar tegas di layar pada `03:22` dan `05:08`) + **rekap sumber akademik di bawah kartu** |
| **Audio & Sound Design** | Hanya VO kering mono tanpa musik/SFX | Terasa datar untuk dokumenter sejarah 5 menit 52 detik | Ditambahkan **`scripts/build_doc_audio.py`**: musik latar dokumenter *archival cello/felt-piano* (D minor/Dorian → resolusi D mayor di kesimpulan), **4 SFX Foley CC0 Freesound asli** (*shutter, stamp, whip whoosh, marker scribble*) + *paper tear* prosedural, **dual-stage vocal-pocket spectral carve (`2.2 kHz`)**, mastering dua-pass **`-15.5 LUFS`, `TP <= -1.2 dBTP`** |
| **3 Infografis** | Mengasumsikan 3 file PNG sudah ada | File PNG belum tersedia di workspace lokal | Dibangun ulang sebagai **3 infografis vektor SVG/HTML teranimasi GSAP di 1080p** (jauh lebih tajam dari PNG statis dan setiap batang/panah/tahun muncul sinkron dengan narasi VO!) |
| **NPM Belum Terucap** | Wajib tampil besar di pembuka & penutup | NPM tidak ada di audio maupun PDF | Disediakan field terpusat `npm` di `timeline/chapters.json` & placeholder yang **wajib diganti pengguna sebelum publikasi** (`[NPM]` ditandai jelas di layar/laporan) |

## 2. Peta 10 Komponen Visual (`components/vox-museum.css` + `vox-museum.js`)

1. **`TornPaperSplit`** — sobekan kertas diagonal bertumpuk dengan bayangan nyata.
2. **`DepthOccludedTitle`** — judul serif raksasa (*SOERABAJA*) yang terjepit di belakang objek/foto arsip berlapis.
3. **`MuseumSpotlightFrame`** — bingkai kayu/kuningan museum berayun pegas di bawah kerucut *spotlight* galeri + plakat label arsip & *shelfmark*.
4. **`GreenCuttingMatStage`** — alas potong hijau `#1c4f3c` dengan grid milimeter 20px/100px untuk bukti data & koran.
5. **`RedLoupeCallout`** — kaca pembesar cincin merah + garis penunjuk + strip *zoom* detail 2,2×.
6. **`RoughMarkerHighlight`** — stabilo kuning `#FFE619` menyapu L→R (stepEase 12–14fps) & garis/lingkaran SVG `stroke-dashoffset`.
7. **`CloudMapReveal`** — peta antik 1880 & 1929 berperspektif 3D dengan awan RGBA lembut yang menyibak + pin lokasi merah Surabaya.
8. **`StopMotionParallax`** — elemen kolase 12fps *stepEase* dipadu gerak kamera 30fps halus + *grain* & *halftone*.
9. **`ArchivalCorrectionStamp`** *(Pengembangan Baru)* — stempel koreksi data merah tegas dengan hentakan skala + audio `stamp_hit.wav`.
10. **`EditorialCaptionRail`** *(Pengembangan Baru)* — strip subtitle ringkas & bersih di bawah layar (sinkron ke jeda & kalimat VO, otomatis disembunyikan saat teks layar besar sudah menampilkan kata kunci yang sama).

## 3. Aturan Integritas Sejarah & Kualitas Visual
- **Bebas *Kampong Tosari***: `KITLV 1405798`, `26970`, dan `28601` (Pasuruan) **tidak dipakai**.
- **Bebas foto modern**: `Langgar dukur Peneleh` berwarna modern dikeluarkan dari lini masa 1900-an.
- **Proteksi resolusi 700px**: Semua foto Tropenmuseum ≤700px (`IMG-02`, `IMG-03`, `IMG-03B`, `IMG-04B`, `IMG-06`, `IMG-07`, `IMG-10`, `IMG-10B`, `TMnr 10010450/51`) hanya ditampilkan ≤680px di dalam *frame* museum atau *polaroid* berselotip.
- **Transparansi rekonstruksi & B-roll**: Footage banjir `banjir_modjokerto_clip.mp4` diberi label jelas **Pasca-PD II**, dan kliping koran tanpa scan asli diberi label **Rekonstruksi Tipografi dari Sumber Arsip**.
