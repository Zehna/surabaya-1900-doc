#!/usr/bin/env python3
"""
Candidate A: Pre-Declip + DeepFilterNet3 (48kHz native, atten_lim=24 dB, NO --pf)
             + Adaptive STFT De-Harsh + Studio Clarity EQ & Dual Leveling (-16.0 LUFS).
Processes FULL raw_2026_12_20.mp3 -> cuts exact v6 CHAPTER_CUTS (351.41s, 100% synced!)
plus saves 45s tough-clip sample (220-265s, 6,248 raw clips!) for direct A/B shootout.
"""
import subprocess
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vo_lab"))
import vo_enhance_dsp as dsp

RAW = ROOT / "audio/raw_2026_12_20.mp3"
OUT = ROOT / "out/vo_lab/df3"
OUT.mkdir(parents=True, exist_ok=True)

# Exact same CHAPTER_CUTS as scripts/assemble_vo_v6.py (keeps 351.41s exact sync!)
import ast
def load_cuts():
    src = (ROOT / "scripts/assemble_vo_v6.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if getattr(t, "id", "") == "CHAPTER_CUTS":
                    return ast.literal_eval(node.value)
    raise RuntimeError("CHAPTER_CUTS not found")


def splice_edited(full_wav, out_wav):
    cuts_all = load_cuts()
    tmp = OUT / "segs"
    tmp.mkdir(exist_ok=True)
    lines = []
    idx = 0
    for ch_id, _, cuts in cuts_all:
        for s0, s1, pause_s in cuts:
            idx += 1
            dur = round(s1 - s0, 3)
            fo_st = max(0.0, dur - 0.024)
            af = f"afade=t=in:st=0:d=0.020,afade=t=out:st={fo_st:.3f}:d=0.024"
            if pause_s > 0.0:
                af += f",apad=pad_dur={pause_s:.3f}"
            wp = tmp / f"seg_{idx:02d}.wav"
            subprocess.run([
                "ffmpeg", "-y", "-ss", f"{s0:.3f}", "-t", f"{dur:.3f}",
                "-i", str(full_wav), "-af", af,
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(wp)
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            lines.append(f"file '{wp}'")
    lp = tmp / "list.txt"
    lp.write_text("\n".join(lines) + "\n")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lp),
        "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


def main():
    t0 = time.time()
    pre_wav = OUT / "raw_declipped.wav"
    print("1) Pre-declipping full raw_2026_12_20.mp3 (adeclip w=55 o=85 a=10 t=4)...")
    dsp.pre_declip(RAW, pre_wav)
    dsp.analyze_metrics("RAW_FULL_DECLIPPED", pre_wav)

    print("2) Running DeepFilterNet3 (48kHz, atten_lim=24 dB, NO post-filter)...")
    df_dir = OUT / "df3_raw"
    df_dir.mkdir(exist_ok=True)
    subprocess.run([
        "deepFilter", "-m", "DeepFilterNet3", "-a", "24",
        "-o", str(df_dir), str(pre_wav)
    ], check=True)
    df_wav = df_dir / "raw_declipped.wav"
    if not df_wav.exists():
        df_wav = next(df_dir.glob("*.wav"))
    print(f"   DeepFilterNet3 done in {time.time() - t0:.1f}s -> {df_wav}")
    dsp.analyze_metrics("AFTER_DF3_24DB", df_wav)

    print("3) Applying STFT De-Harsh ('Soothe-lite') + Pause Tamer + Studio Clarity EQ + -16.0 LUFS...")
    full_master_wav = OUT / "full_df3_master.wav"
    dsp.studio_polish_and_master(df_wav, full_master_wav, out_mp3=None, target_i=-16.0)
    dsp.analyze_metrics("DF3_FULL_MASTER", full_master_wav)

    print("4) Splicing exact v6 CHAPTER_CUTS (351.41s, 100% video sync!)...")
    edited_wav = OUT / "vo_v7_df3_edited.wav"
    edited_mp3 = OUT / "VO_v7_DF3_Studio_Surabaya_1900an.mp3"
    splice_edited(full_master_wav, edited_wav)
    subprocess.run([
        "ffmpeg", "-y", "-i", str(edited_wav),
        "-ar", "48000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "256k", str(edited_mp3)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    dsp.analyze_metrics("DF3_EDITED_351S", edited_wav)

    # Save exact 220-265s tough-clip sample + 0-40s opening sample for A/B listening
    for tag, ss, dur in [("sample_0_40", 0, 40), ("sample_220_265", 220, 45)]:
        subprocess.run([
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(dur), "-i", str(full_master_wav),
            "-c:a", "libmp3lame", "-b:a", "256k", str(OUT / f"df3_{tag}.mp3")
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Clean up large intermediates before artifact upload
    pre_wav.unlink(missing_ok=True)
    full_master_wav.unlink(missing_ok=True)
    edited_wav.unlink(missing_ok=True)
    print(f"DONE Candidate A (DF3) in {time.time() - t0:.1f}s -> {edited_mp3} ({edited_mp3.stat().st_size//1024} KB)")


if __name__ == "__main__":
    main()
