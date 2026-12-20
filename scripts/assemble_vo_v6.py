#!/usr/bin/env python3
"""
Surgical retake-free VO assembler for raw 2026_12_20 recording (vo_raw_denoised.mp3).
Uses exact Whisper-small word timestamps + direct listening verification to keep ONLY
the cleanest take of every sentence, joined with natural breath pauses & 20ms micro-fades.
Outputs:
  - audio/vo_v6_edited.mp3 (48kHz mono, clean denoised no-retake VO)
  - timeline/chapters_v6.json (exact chapter start/end/duration timestamps!)
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "out/vo_analysis/vo_raw_denoised.mp3"

# (chapter_id, label, [(raw_start, raw_end, pause_after_s), ...])
CHAPTER_CUTS = [
    ("ch01a_hook_identitas", "Prolog & Identitas", [
        (1.30,   14.88, 0.55),  # [001-002] Jejak Langkah
        (30.92,  45.65, 0.65),  # [005-007] Halo saya Benny Wira Sanjaya (skip [003-004] ulang!)
    ]),
    ("ch01b_pra1900_ruang", "I · Fondasi Ruang Pra-1900", [
        (49.25,  65.42, 0.35),  # [008-010] Akar krisis, 80% aluvial 3-6m, Nov-Apr
        (72.60,  87.75, 0.45),  # [012-013] Sistem segregasi Wijkenstelsel (skip [011] wad!)
        (95.85, 107.75, 0.65),  # [015-016] Satu sungai lima fungsi (skip [014] retake!)
    ]),
    ("ch02_krisis_air_1903", "II · Wabah 1900–1902 & Air Kasri 1903", [
        (113.40, 129.95, 0.35), # [017-019] 1900-1901, kembali 1902
        (130.25, 142.65, 0.50), # [020-021] De Locomotief 2600, Kebalen & Krambangan
        (147.55, 155.92, 0.35), # [022-023] Mata Air Kasri Nov 1903 timpang
        (161.75, 176.95, 0.65), # [025-028] H. van Kol 150L/50L/5L (skip [024] retake!)
    ]),
    ("ch03_kalimas_gemeente", "III · Sampah Kali Mas & Gemeente 1906", [
        (181.20, 193.60, 0.40), # [029-033] Bintang Soerabaja 27 Jan 1904
        (195.80, 201.25, 0.30), # [034-035] 150.000 jiwa pada 1906
        (209.45, 216.90, 0.65), # [037-038] Gemeente Surabaya 1 April 1906 (skip [036]!)
    ]),
    ("ch04_wabah_tillema", "IV · Mortalitas 1910 & Rantai Kausal", [
        (221.28, 231.55, 0.30), # [039-041] Kolera 1908, Pes 1910
        (238.62, 249.28, 0.45), # [043-045] Freek Colombijn 57/1.000 (skip [042]!)
        (274.78, 290.45, 0.35), # [049-051] Decentralisatie Verslag + Tillema 1916 (skip [046-048]!)
        (321.82, 336.68, 0.65), # [060-065] Selokan 80 cm + bakteri + Reinigingsdienst 1916 (skip [052-059]!)
    ]),
    ("ch05_ketabang_aturan", "V · Ketabang 1917 & Banjir Peneleh 1924", [
        (338.05, 366.15, 0.40), # [066-074] Ketabang 1.100 rumah! 1918! 1922! Wonokromo & Jagir!
        (389.65, 398.45, 0.65), # [082-086] Pewarta Soerabaia 9 Jan 1924 Peneleh (skip [075-081]!)
    ]),
    ("ch06a_kampongverbetering", "VI · Kampongverbetering 1925–1928", [
        (401.22, 416.30, 0.38), # [087-094] Kampongverbetering 1925 beton & sanitasi
        (418.08, 442.45, 0.65), # [095-108] Sarkawi B. Husain (2023), 1926 koin, 1928 WC 1 sen
    ]),
    ("ch06b_benturan_budaya", "VI · 1930–1931 & Benturan Budaya", [
        (459.95, 490.45, 0.70), # [116-136] 331rb jiwa, 68/80 MCK, Peneleh-Plampitan-Undaan, APARAT! (skip [109-115]!)
    ]),
    ("ch07_kesimpulan_kredit", "Penutup · Kesimpulan & Kredit Arsip", [
        (496.55, 515.25, 0.42), # [140-158] Kesimpulan 1 (skip [137-139]!)
        (526.35, 540.60, 0.00), # [167-177] Kesimpulan 2 + Terima kasih (skip [159-166]!)
    ]),
]

def main():
    tmp_dir = ROOT / "out/vo_splice_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    concat_list = []
    chapters_out = []
    cursor = 0.0
    seg_idx = 0

    for ch_id, ch_label, cuts in CHAPTER_CUTS:
        ch_start = round(cursor, 3)
        for s0, s1, pause_s in cuts:
            seg_idx += 1
            dur = round(s1 - s0, 3)
            wav_p = tmp_dir / f"seg_{seg_idx:02d}.wav"
            # 22ms soft fade-in/out eliminates ANY click at splice edges!
            fo_st = max(0.0, dur - 0.024)
            af = f"afade=t=in:st=0:d=0.020,afade=t=out:st={fo_st:.3f}:d=0.024"
            if pause_s > 0.0:
                af += f",apad=pad_dur={pause_s:.3f}"
            subprocess.run([
                "ffmpeg", "-y", "-ss", f"{s0:.3f}", "-t", f"{dur:.3f}",
                "-i", str(SRC), "-af", af,
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(wav_p)
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            concat_list.append(f"file '{wav_p}'")
            cursor += dur + pause_s

        # Hold extra 3.6s on final chapter for clean end-credits fade-out!
        extra_tail = 3.6 if ch_id == "ch07_kesimpulan_kredit" else 0.0
        ch_end = round(cursor + extra_tail, 3)
        ch_dur = round(ch_end - ch_start, 3)
        chapters_out.append({
            "id": ch_id,
            "start": ch_start,
            "end": ch_end,
            "duration": ch_dur,
            "frames": round(ch_dur * 30),
            "label": ch_label,
        })
        print(f"  {ch_id:28s}: {ch_start:7.2f} -> {ch_end:7.2f}  ({ch_dur:5.2f}s, {round(ch_dur*30):4d} frames)")

    list_p = tmp_dir / "list.txt"
    list_p.write_text("\n".join(concat_list) + "\n")
    out_mp3 = ROOT / "audio/vo_v6_edited.mp3"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_p),
        "-ar", "48000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    meta = {
        "title": "Jejak Krisis Ekologi Kota: Hubungan Tata Kelola Sampah, Banjir, dan Wabah Kolera di Surabaya Awal 1900-an",
        "author": "Benny Wira Sanjaya",
        "program": "Ilmu Sejarah, Universitas Padjadjaran",
        "width": 1920,
        "height": 1080,
        "fps": 30,
        "voDuration": round(cursor, 3),
        "totalDuration": round(cursor + 3.6, 3),
        "chapters": chapters_out,
    }
    (ROOT / "timeline/chapters_v6.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f"\nDONE! VO edited: {cursor:.2f}s | Total video: {cursor+3.6:.2f}s | {out_mp3} ({out_mp3.stat().st_size//1024} KB)")

if __name__ == "__main__":
    main()
