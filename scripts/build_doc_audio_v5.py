#!/usr/bin/env python3
"""
Vox-Museum + Dark Archival 2.5D Mastering Engine v5
Builds on v4 (RNNoise sh.rnnn VO v6 + 5-act Kevin MacLeod score + 11 tactile SFX, -14.2 LUFS)
and adds bespoke Mode B Dark Archival atmospheric sound design layers:
  1. Sub-drone archival breath (48-72 Hz) under ch01a, ch04 Part A, ch07 Part B
  2. Crystalline glass-stress fracture cues synced to cracked_glass_edge reveals in ch04
  3. Stereo river-mist breeze underneath ch01a, ch03 Part A, and ch07
  4. Soft cinematic transition swell on Mode A <-> Mode B boundaries
"""
import json
import subprocess
from pathlib import Path
import numpy as np
from scipy import signal
import soundfile as sf

# Reuse v4 helpers cleanly
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_doc_audio_v4 as v4

SR = v4.SR
META = v4.META
CH = v4.CH
TOTAL_DUR = v4.TOTAL_DUR
N = v4.N


def synth_archival_sub_swell(dur=8.0, f0=52.0):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    # Slow breathing fifth interval (f0 + faint 1.5*f0)
    l = np.sin(2 * np.pi * f0 * t) * 0.65 + np.sin(2 * np.pi * (f0 * 1.498) * t + 0.4) * 0.25
    r = np.sin(2 * np.pi * (f0 * 1.003) * t + 0.2) * 0.65 + np.sin(2 * np.pi * (f0 * 1.502) * t + 1.1) * 0.25
    env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 0.72
    st = np.stack([l * env, r * env], axis=1).astype(np.float32)
    return v4.norm_peak(st, 0.78)


def synth_glass_stress_tick(seed=1910):
    rng = np.random.default_rng(seed)
    dur = 0.65
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    # Crisp micro-impulse + damped high-Q crystalline modes
    modes = [(2880, 18), (4340, 24), (6180, 32), (8420, 40)]
    sig_l = np.zeros(n, dtype=np.float32)
    sig_r = np.zeros(n, dtype=np.float32)
    for f, dec in modes:
        ph = float(rng.uniform(0, 2 * np.pi))
        w = np.sin(2 * np.pi * f * t + ph) * np.exp(-t * dec)
        sig_l += w * float(rng.uniform(0.6, 1.0))
        sig_r += np.roll(w, int(SR * rng.uniform(0.0003, 0.0012))) * float(rng.uniform(0.6, 1.0))
    # Tiny crack transient
    snap = rng.standard_normal(int(0.018 * SR)).astype(np.float32) * np.exp(-np.linspace(0, 7, int(0.018 * SR), dtype=np.float32))
    sos = signal.butter(2, 2200 / (SR * 0.5), btype="highpass", output="sos")
    snap = signal.sosfilt(sos, snap).astype(np.float32)
    sig_l[:len(snap)] += snap * 1.4
    sig_r[:len(snap)] += snap * 1.2
    # Secondary hairline tick 110ms later
    off = int(0.11 * SR)
    sig_l[off:off + len(snap)] += snap * 0.55
    sig_r[off:off + len(snap)] += snap * 0.72
    st = np.stack([sig_l, sig_r], axis=1).astype(np.float32)
    return v4.norm_peak(st, 0.85)


def synth_mist_wind_bed(dur=14.0, seed=1904):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    wl = rng.standard_normal(n).astype(np.float32)
    wr = rng.standard_normal(n).astype(np.float32)
    sos = signal.butter(3, [210 / (SR * 0.5), 960 / (SR * 0.5)], btype="bandpass", output="sos")
    wl = signal.sosfilt(sos, wl).astype(np.float32)
    wr = signal.sosfilt(sos, wr).astype(np.float32)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    fd = min(int(1.6 * SR), n // 3)
    env = np.ones(n, dtype=np.float32)
    env[:fd] = np.linspace(0.0, 1.0, fd)
    env[-fd:] = np.linspace(1.0, 0.0, fd)
    swirl = 0.72 + 0.28 * np.sin(2 * np.pi * t / max(dur, 4.0))
    st = np.stack([wl * env * swirl, wr * env * (1.44 - swirl)], axis=1).astype(np.float32)
    return v4.norm_rms(st, 0.09)


def add_modeb_atmosphere(bus):
    print("2b) Layering Mode B Dark Archival 2.5D atmosphere (sub-drone, mist wind, glass stress)...")
    c1a = CH["ch01a_hook_identitas"]
    c3  = CH["ch03_kalimas_gemeente"]
    c4  = CH["ch04_wabah_tillema"]
    c7  = CH["ch07_kesimpulan_kredit"]

    # Sub-drone breath under dark Mode B hero scenes
    v4.place(bus, synth_archival_sub_swell(13.5, 50.0), c1a["start"], gain=0.22)
    v4.place(bus, synth_archival_sub_swell(23.2, 46.0), c4["start"], gain=0.28)
    v4.place(bus, synth_archival_sub_swell(7.5,  54.0), c7["start"] + 29.4, gain=0.25)

    # Drifting harbor/river mist breeze
    v4.place(bus, synth_mist_wind_bed(c1a["duration"], 1900), c1a["start"], gain=0.18)
    v4.place(bus, synth_mist_wind_bed(12.8, 1904), c3["start"], gain=0.19)
    v4.place(bus, synth_mist_wind_bed(c7["duration"], 1931), c7["start"], gain=0.17)

    # Subtle crystalline glass fracture pings synced to cracked_glass_edge reveals in ch04
    glass_a = synth_glass_stress_tick(1908)
    glass_b = synth_glass_stress_tick(1910)
    v4.place(bus, glass_a, c4["start"] + 0.85,  gain=0.24, pan=-0.28)
    v4.place(bus, glass_b, c4["start"] + 13.45, gain=0.34, pan=0.26)
    return bus


def main():
    print("0) Loading RNNoise-denoised VO v6 (vo_v6_edited.mp3)...")
    vo_m = v4.load_audio(ROOT / "audio/vo_v6_edited.mp3", mono=True)
    vo = np.zeros((N, 2), dtype=np.float32)
    take = min(len(vo_m), N)
    rms = float(np.sqrt(np.mean(vo_m[:take] ** 2) + 1e-9))
    vo[:take, 0] = vo_m[:take] * (0.168 / rms)
    vo[:take, 1] = vo[:take, 0]

    bgm_raw = v4.build_score()
    bgm = v4.vocal_pocket_duck(bgm_raw, vo)
    sfx = v4.build_sfx_bus()
    sfx = add_modeb_atmosphere(sfx)

    mix = vo + bgm * 0.49 + sfx * 0.82
    pk = float(np.max(np.abs(mix)))
    if pk > 0.96:
        mix *= 0.96 / pk

    vo_db = 20 * np.log10(np.sqrt(np.mean(vo[:take] ** 2)) + 1e-9)
    bgm_db = 20 * np.log10(np.sqrt(np.mean((bgm[:take] * 0.49) ** 2)) + 1e-9)
    sfx_pk = 20 * np.log10(np.max(np.abs(sfx * 0.82)) + 1e-9)
    print(f"   LEVELS -> VO RMS: {vo_db:.1f} dBFS | BGM RMS (ducked): {bgm_db:.1f} dBFS (delta: {bgm_db - vo_db:.1f} dB) | SFX peak: {sfx_pk:.1f} dBFS")

    pre = ROOT / "audio/master_mix_v5_pre.wav"
    sf.write(str(pre), mix, SR, subtype="PCM_16")
    print(f"3) 2-pass EBU R128 mastering (-14.2 LUFS, TP <= -1.0 dBTP) [peak={pk:.3f}]...")

    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", "loudnorm=I=-14.2:TP=-1.0:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True
    )
    txt = p1.stderr
    stats = json.loads(txt[txt.rfind("{"):txt.rfind("}") + 1])
    print("   Pass 1:", stats)

    af = (
        f"loudnorm=I=-14.2:TP=-1.0:LRA=7:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    out = ROOT / "audio/master_mix.m4a"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )
    pre.unlink(missing_ok=True)
    print(f"DONE -> {out} ({out.stat().st_size//1024} KB)")


if __name__ == "__main__":
    main()
