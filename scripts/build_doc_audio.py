#!/usr/bin/env python3
"""
Documentary Audio Designer & Mastering Engine for surabaya-1900-doc.
Layers:
  1. Narrator VO (high-pass 75Hz, center stereo, untouched natural phrasing)
  2. Restrained archival underscore (warm D-minor/Dorian cello pad + sparse felt-piano notes -> hopeful D-major/sus2 finale)
  3. Subtle 16mm archival room tone / hiss (-42 dBFS)
  4. Real CC0 Freesound Foley WAVs (shutter, stamp_hit, whip_whoosh, marker_stroke) + deterministic paper_rip & chapter boom
  5. Dual-stage vocal-pocket ducking (-5.5 dB envelope + parametric bell cut @ 2.2 kHz under speech)
  6. Two-pass FFmpeg EBU R128 mastering (-15.5 LUFS, TP <= -1.2 dBTP, 48kHz stereo)
"""
import json
import subprocess
from pathlib import Path
import numpy as np
from scipy import signal
import soundfile as sf

ROOT = Path("/root/surabaya-1900-doc")
SR = 48000
TOTAL_DUR = 352.0
N = int(TOTAL_DUR * SR)

def load_mono_or_stereo(path, sr=SR):
    tmp = path.with_suffix(".tmp48k.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(path), "-ar", str(sr), "-ac", "2", "-c:a", "pcm_s16le", str(tmp)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )
    data, _ = sf.read(str(tmp), dtype="float32", always_2d=True)
    tmp.unlink(missing_ok=True)
    return data

def highpass(sig, cutoff=75.0, order=2):
    b, a = signal.butter(order, cutoff / (SR * 0.5), btype="highpass")
    return signal.filtfilt(b, a, sig, axis=0).astype(np.float32)

def lowpass(sig, cutoff=2800.0, order=2):
    b, a = signal.butter(order, cutoff / (SR * 0.5), btype="lowpass")
    return signal.filtfilt(b, a, sig, axis=0).astype(np.float32)

def synth_paper_rip(dur=0.45, seed=1904):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    noise = rng.standard_normal(n).astype(np.float32)
    # Band-pass crisp paper fiber frequencies
    b, a = signal.butter(3, [900 / (SR * 0.5), 6200 / (SR * 0.5)], btype="bandpass")
    crisp = signal.lfilter(b, a, noise)
    # Crackling tear envelope bursts
    env = np.sin(np.pi * t / dur) ** 0.7 * (0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 23 * t + 0.8)))
    sig = crisp * env * 0.45
    pan = np.linspace(-0.35, 0.35, n)
    L = sig * np.cos((pan + 1) * np.pi * 0.25)
    R = sig * np.sin((pan + 1) * np.pi * 0.25)
    return np.stack([L, R], axis=1).astype(np.float32)

def synth_chapter_thump(dur=1.15):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    f = 82.0 * np.exp(-t * 4.5) + 36.0
    phase = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(phase) * np.exp(-t * 3.8)
    # Warm damped wood resonance
    wood = np.sin(2 * np.pi * 142.0 * t) * np.exp(-t * 9.0) * 0.22
    mono = (sub * 0.55 + wood) * np.minimum(1.0, t / 0.008)
    return np.stack([mono, mono], axis=1).astype(np.float32)

def synth_documentary_bgm():
    """Restrained, historically evocative archival underscore (no cheesy synth pops!)."""
    t = np.arange(N, dtype=np.float32) / SR
    bgm = np.zeros((N, 2), dtype=np.float32)

    # Chord progression in Hz (warm cello/contrabass triad voicings, evolving by narrative act!)
    # Acts: 0-69.35 Dm/Am tension, 69.35-145.7 Dm->Bb->Gm->A, 145.7-235.95 dark Cm/Gm/F#dim tension,
    #       235.95-312.5 Dm->F->C->Gm reflective, 312.5-352.0 Dsus2 -> D major hopeful scholarly resolution
    sections = [
        (0.0, 25.0, [73.42, 110.0, 174.61], 0.16),      # Dm
        (25.0, 69.35, [65.41, 98.0, 155.56, 220.0], 0.14), # Am/G low bed
        (69.35, 94.2, [73.42, 110.0, 146.83], 0.18),    # Dm somber
        (94.2, 117.45, [58.27, 87.31, 138.59], 0.18),   # Bb/F tension
        (117.45, 145.7, [65.41, 98.0, 146.83], 0.16),   # C/G suspended
        (145.7, 168.0, [61.74, 92.50, 130.81], 0.20),   # dark cholera low
        (168.0, 196.45, [73.42, 110.0, 138.59], 0.17),  # Dm tense
        (196.45, 235.95, [65.41, 98.0, 130.81], 0.18),  # C/G gravity
        (235.95, 278.0, [73.42, 110.0, 164.81], 0.16),  # Dsus2 reflection
        (278.0, 312.5, [87.31, 130.81, 174.61], 0.16),  # F reflective
        (312.5, 333.4, [73.42, 110.0, 164.81, 220.0], 0.19), # Dsus2 opening
        (333.4, 352.0, [73.42, 110.0, 146.83, 185.00, 220.0], 0.22), # D major resolution
    ]
    for s0, s1, freqs, gain in sections:
        i0, i1 = int(s0 * SR), min(N, int(s1 * SR))
        ln = i1 - i0
        tl = np.arange(ln, dtype=np.float32) / SR
        fade = np.minimum(1.0, tl / 1.8) * np.minimum(1.0, (ln - np.arange(ln)) / (SR * 1.8))
        padL = np.zeros(ln, dtype=np.float32)
        padR = np.zeros(ln, dtype=np.float32)
        for k, f in enumerate(freqs):
            det = 1.0 + (k - 1) * 0.0014
            # Warm bowed string spectrum (fundamental + gentle 2nd/3rd harmonics)
            vib = 0.0022 * np.sin(2 * np.pi * (4.1 + k * 0.3) * tl)
            phL = 2 * np.pi * f * (1.0 + vib) * tl + k * 0.9
            phR = 2 * np.pi * f * det * (1.0 + vib) * tl + k * 1.7
            wL = np.sin(phL) + 0.32 * np.sin(2 * phL) + 0.12 * np.sin(3 * phL)
            wR = np.sin(phR) + 0.32 * np.sin(2 * phR) + 0.12 * np.sin(3 * phR)
            wt = 0.65 / (k * 0.55 + 1.0)
            padL += wL * wt
            padR += wR * wt
        bgm[i0:i1, 0] += padL * fade * gain
        bgm[i0:i1, 1] += padR * fade * gain

    # Sparse felt-piano motif (soft bell-free woody decay every ~3.2s)
    motif = [293.66, 349.23, 329.63, 261.63, 293.66, 440.0, 392.0, 329.63]
    rng = np.random.default_rng(1906)
    pos = 1.2
    idx = 0
    while pos < TOTAL_DUR - 4.0:
        f = motif[idx % len(motif)]
        # Shift to D major F# in finale!
        if pos > 330.0 and abs(f - 349.23) < 1:
            f = 369.99
        dur = 2.6
        ln = int(dur * SR)
        i0 = int(pos * SR)
        i1 = min(N, i0 + ln)
        tl = np.arange(i1 - i0, dtype=np.float32) / SR
        env = np.minimum(1.0, tl / 0.018) * np.exp(-tl * 1.65)
        tone = (np.sin(2 * np.pi * f * tl) + 0.22 * np.sin(4 * np.pi * f * tl) * np.exp(-tl * 3.0)) * env * 0.095
        pan = -0.3 + 0.6 * ((idx % 3) / 2.0)
        bgm[i0:i1, 0] += tone * np.cos((pan + 1) * np.pi * 0.25)
        bgm[i0:i1, 1] += tone * np.sin((pan + 1) * np.pi * 0.25)
        pos += 3.1 + float(rng.uniform(0.0, 0.9))
        idx += 1

    # Low-pass warm film aesthetic + subtle vinyl/16mm room warmth
    bgm = lowpass(bgm, cutoff=2100.0, order=2)
    hiss = rng.standard_normal((N, 2)).astype(np.float32) * 0.0022
    b, a = signal.butter(2, [350 / (SR * 0.5), 3200 / (SR * 0.5)], btype="bandpass")
    hiss = signal.lfilter(b, a, hiss, axis=0).astype(np.float32)
    bgm += hiss
    return bgm

def place(buf, clip, t_sec, gain=1.0, pan=0.0):
    i0 = max(0, int(t_sec * SR))
    if i0 >= N:
        return
    ln = min(len(clip), N - i0)
    c = clip[:ln].copy()
    if abs(pan) > 0.01:
        gL = np.cos((pan + 1) * np.pi * 0.25) * 1.15
        gR = np.sin((pan + 1) * np.pi * 0.25) * 1.15
        c[:, 0] *= gL
        c[:, 1] *= gR
    buf[i0:i0 + ln] += c * gain

def vocal_pocket_duck(bgm, vo):
    """Dual-stage ducker: fast 100Hz RMS envelope dip + dynamic 2.2kHz bell carve."""
    vo_mono = vo.mean(axis=1)
    hop = SR // 100  # 10ms frames (35,200 frames instead of 16.9M!)
    n_frames = len(vo_mono) // hop
    frames = vo_mono[:n_frames * hop].reshape(n_frames, hop)
    rms_100 = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    # 80ms moving average + 350ms release smoothing at 100Hz (tiny array!)
    win_k = np.ones(8, dtype=np.float32) / 8.0
    rel_k = np.ones(32, dtype=np.float32) / 32.0
    active_100 = np.clip((np.convolve(rms_100, win_k, mode="same") - 0.015) / 0.055, 0.0, 1.0)
    smooth_100 = np.convolve(active_100, rel_k, mode="same").astype(np.float32)
    t_f = np.arange(n_frames, dtype=np.float32) * hop
    smooth = np.interp(np.arange(len(vo_mono), dtype=np.float32), t_f, smooth_100).astype(np.float32)
    vol_env = 1.0 - 0.42 * smooth  # ~-4.7 dB gentle duck during speech

    # Parametric vocal-pocket bell cut (1.2k-3.4kHz) using fast SOS filter
    sos = signal.butter(2, [1200 / (SR * 0.5), 3400 / (SR * 0.5)], btype="bandpass", output="sos")
    mid_band = signal.sosfilt(sos, bgm, axis=0).astype(np.float32)
    carved = bgm - mid_band * (0.48 * smooth[:, None])
    return (carved * vol_env[:, None]).astype(np.float32)

def main():
    vo_src = ROOT / "audio" / "master_vo.mp3"
    print("Loading master VO...")
    vo_raw = load_mono_or_stereo(vo_src, SR)
    vo = np.zeros((N, 2), dtype=np.float32)
    ln = min(len(vo_raw), N)
    vo[:ln] = highpass(vo_raw[:ln], cutoff=75.0)

    print("Synthesizing archival documentary underscore...")
    bgm = synth_documentary_bgm()
    bgm_ducked = vocal_pocket_duck(bgm, vo)

    print("Placing CC0 Foley & chapter accents...")
    sfx_bus = np.zeros((N, 2), dtype=np.float32)
    paper_rip = synth_paper_rip()
    thump = synth_chapter_thump()

    sfx_dir = ROOT / "audio" / "sfx"
    loaded = {}
    for name in ["shutter", "stamp_hit", "whip_whoosh", "marker_stroke"]:
        p = sfx_dir / f"{name}.wav"
        if p.exists():
            data, _ = sf.read(str(p), dtype="float32", always_2d=True)
            peak = float(np.max(np.abs(data)) + 1e-6)
            loaded[name] = data / peak
            print(f"  Loaded CC0 foley: {name}.wav ({len(data)/SR:.2f}s)")

    # Chapter openings (subdued impact + whip whoosh)
    for t_ch in [0.1, 25.0, 69.35, 117.45, 145.70, 196.45, 235.95, 278.00, 312.50]:
        place(sfx_bus, thump, t_ch, gain=0.22)
        if "whip_whoosh" in loaded and t_ch > 1.0:
            place(sfx_bus, loaded["whip_whoosh"][:int(0.65 * SR)], t_ch - 0.14, gain=0.14, pan=-0.15)

    # Paper rips on TornPaperSplit beats
    for t_rip, pan in [(0.15, -0.2), (117.55, 0.15), (130.8, -0.1), (222.5, 0.2), (263.0, -0.15)]:
        place(sfx_bus, paper_rip, t_rip, gain=0.22, pan=pan)

    # Vintage shutter clicks when archival MuseumSpotlightFrame photos appear
    if "shutter" in loaded:
        sh = loaded["shutter"][:int(0.8 * SR)]
        for t_sh, pan in [
            (11.6, 0.15), (42.5, -0.2), (55.0, 0.25), (76.0, -0.15),
            (103.5, 0.2), (135.2, -0.15), (149.0, 0.2), (186.0, -0.2),
            (201.5, 0.15), (218.0, -0.2), (240.0, 0.15), (288.0, -0.15),
        ]:
            place(sfx_bus, sh, t_sh, gain=0.12, pan=pan)

    # Rubber stamps on Gemeente 1906 + MANDATORY CORRECTION STAMPS (Ketabang 1.100 & 1930 Aparat!)
    if "stamp_hit" in loaded:
        st = loaded["stamp_hit"][:int(0.55 * SR)]
        for t_st, g in [(136.5, 0.26), (202.2, 0.34), (308.6, 0.34), (160.2, 0.24)]:
            place(sfx_bus, st, t_st, gain=g, pan=0.05)

    # Marker scribble accents on yellow highlights / red circles
    if "marker_stroke" in loaded:
        mk = loaded["marker_stroke"][:int(0.55 * SR)]
        for t_mk in [83.2, 108.0, 121.0, 162.8, 174.5, 250.5, 270.0]:
            place(sfx_bus, mk, t_mk, gain=0.075, pan=0.1)

    # Final fade-out at 350.0 -> 352.0
    fade_out_len = int(2.2 * SR)
    fade_curve = np.linspace(1.0, 0.0, fade_out_len, dtype=np.float32)[:, None]
    bgm_ducked[-fade_out_len:] *= fade_curve

    mix = vo * 0.94 + bgm_ducked * 0.28 + sfx_bus * 0.52
    # Gentle soft limiter ceiling pre-loudnorm
    peak = float(np.max(np.abs(mix)))
    if peak > 0.96:
        mix *= 0.96 / peak

    pre_wav = ROOT / "audio" / "master_mix_pre.wav"
    sf.write(str(pre_wav), mix, SR, subtype="PCM_16")
    print(f"Pre-master written: {pre_wav} (peak={peak:.3f})")

    # Two-pass EBU R128 mastering (-15.5 LUFS, TP <= -1.2 dBTP)
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre_wav), "-af", "loudnorm=I=-15.5:TP=-1.2:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True
    )
    txt = p1.stderr
    jtxt = txt[txt.rfind("{"):txt.rfind("}") + 1]
    stats = json.loads(jtxt)
    print("Loudnorm pass 1:", stats)

    af = (
        f"loudnorm=I=-15.5:TP=-1.2:LRA=7:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    out_m4a = ROOT / "audio" / "master_mix.m4a"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre_wav), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out_m4a)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )
    pre_wav.unlink(missing_ok=True)
    print(f"DONE -> {out_m4a} ({out_m4a.stat().st_size//1024} KB)")

if __name__ == "__main__":
    main()
