#!/usr/bin/env python3
"""
Fast Vox-Museum + Dark Archival 2.5D Master Audio Rebuild using the winning
MossFormer2_SE_48K Studio AI VO (zero-clip, -16.0 LUFS, SNR +15 dB vs v6).
Leaves the polished VO spectrum 100% untouched; reuses proven v4/v5 5-act score,
11 tactile SFX, and Mode B atmospheric cues (sub-drone, mist breeze, glass stress).
"""
import json
import os
import subprocess
import sys
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_doc_audio_v4 as v4
import build_doc_audio_v5 as v5

VO_PATH = Path(os.environ.get("VO_PATH", str(ROOT / "in_vo/VO_Studio_AI_MossFormer2_Surabaya_1900an.mp3")))
OUT_M4A = Path(os.environ.get("OUT_M4A", str(ROOT / "out/remux_mf2/master_mix_v7_mf2.m4a")))
OUT_M4A.parent.mkdir(parents=True, exist_ok=True)


def main():
    assert VO_PATH.exists(), f"Missing VO_PATH: {VO_PATH}"
    print(f"0) Loading winning MossFormer2_SE_48K Studio VO -> {VO_PATH} ...")
    vo_m = v4.load_audio(VO_PATH, mono=True)
    vo = np.zeros((v4.N, 2), dtype=np.float32)
    take = min(len(vo_m), v4.N)
    rms = float(np.sqrt(np.mean(vo_m[:take] ** 2) + 1e-9))
    vo[:take, 0] = vo_m[:take] * (0.168 / rms)
    vo[:take, 1] = vo[:take, 0]

    bgm_raw = v4.build_score()
    bgm = v4.vocal_pocket_duck(bgm_raw, vo)
    sfx = v4.build_sfx_bus()
    sfx = v5.add_modeb_atmosphere(sfx)

    # Identical proven vivid documentary balance (VO clear & forward, BGM vivid on phone speakers)
    mix = vo + bgm * 0.49 + sfx * 0.82
    pk = float(np.max(np.abs(mix)))
    if pk > 0.96:
        mix *= 0.96 / pk

    vo_db = 20 * np.log10(np.sqrt(np.mean(vo[:take] ** 2)) + 1e-9)
    bgm_db = 20 * np.log10(np.sqrt(np.mean((bgm[:take] * 0.49) ** 2)) + 1e-9)
    sfx_pk = 20 * np.log10(np.max(np.abs(sfx * 0.82)) + 1e-9)
    print(f"   LEVELS -> VO RMS: {vo_db:.1f} dBFS | BGM RMS (ducked): {bgm_db:.1f} dBFS (delta: {bgm_db - vo_db:.1f} dB) | SFX peak: {sfx_pk:.1f} dBFS")

    pre = OUT_M4A.with_suffix(".pre.wav")
    sf.write(str(pre), mix, v4.SR, subtype="PCM_16")
    print(f"3) 2-pass EBU R128 mastering (-14.2 LUFS, TP <= -1.0 dBTP) [peak={pk:.3f}]...")

    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", "loudnorm=I=-14.2:TP=-1.0:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    txt = p1.stderr
    stats = json.loads(txt[txt.rfind("{") : txt.rfind("}") + 1])
    print("   Pass 1:", stats)

    af = (
        f"loudnorm=I=-14.2:TP=-1.0:LRA=7:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "224k", str(OUT_M4A)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    pre.unlink(missing_ok=True)
    print(f"DONE -> {OUT_M4A} ({OUT_M4A.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
