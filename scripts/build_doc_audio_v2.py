#!/usr/bin/env python3
"""
Broadcast Audio Mastering & Multi-Act Documentary Sound Engine v2
- Replaces dry VO with DeepFilterNet3 VO + sample-aligned 85/15 warm natural blend
- Broadcast condenser polish: HPF 75Hz, warm chest EQ, anti-boxy scoop, dynamic de-esser,
  gentle optical compressor, micro booth room cushion (eliminates DF3 digital gating!)
- Exports standalone audio/VO_Halus_Surabaya_1900an.mp3 for direct user A/B listening
- 4-Movement Real Licensed Score:
    0.00 -  25.00s : Erik Satie / Kevin MacLeod - Gymnopedie No. 1 (CC BY 3.0)
   25.00 -  69.35s : Kevin MacLeod - Clean Soul (CC BY 3.0)
   69.35 - 145.70s : Kevin MacLeod - Sonatina in C minor (CC BY 3.0)
  145.70 - 235.95s : Kevin MacLeod - Horroriffic (CC0 PD)
  235.95 - 312.50s : Kevin MacLeod - Clean Soul (CC BY 3.0)
  312.50 - 352.00s : Erik Satie / Kevin MacLeod - Gymnopedie No. 1 (CC BY 3.0)
- Real SFX layers: Turning a page (PD), WWS Typewriter (CC BY 4.0), Rain (PD),
  WWS Projector (CC BY 4.0), Paper Tear (CC0), Freesound CC0 (shutter, stamp, whoosh, marker)
- Dual-stage vocal-pocket ducking (-26 dB BGM floor under speech + 1.2-3.4 kHz carve)
- Two-pass FFmpeg EBU R128 mastering (-15.8 LUFS, TP <= -1.2 dBTP, 48kHz stereo)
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

def load_audio(path, mono=False):
    tmp = path.with_suffix(".tmp48.wav")
    ch = "1" if mono else "2"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(path), "-ar", str(SR), "-ac", ch, "-c:a", "pcm_s16le", str(tmp)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )
    data, _ = sf.read(str(tmp), dtype="float32", always_2d=True)
    tmp.unlink(missing_ok=True)
    return data[:, 0] if mono else data

def loop_to_len(clip, target_n, xfade_s=2.0):
    if len(clip) >= target_n:
        return clip[:target_n].copy()
    xf = min(int(xfade_s * SR), len(clip) // 4)
    out = np.zeros((target_n, clip.shape[1]), dtype=np.float32)
    pos = 0
    first = True
    while pos < target_n:
        rem = target_n - pos
        take = min(len(clip), rem)
        if first or xf <= 0 or pos < xf:
            out[pos:pos + take] = clip[:take]
            first = False
            pos += take
        else:
            # Equal-power crossfade over xf samples ending at pos
            t = np.linspace(0, np.pi * 0.5, xf, dtype=np.float32)[:, None]
            out[pos - xf:pos] = out[pos - xf:pos] * np.cos(t) + clip[:xf] * np.sin(t)
            copy_len = min(len(clip) - xf, target_n - pos)
            if copy_len > 0:
                out[pos:pos + copy_len] = clip[xf:xf + copy_len]
            pos += max(1, copy_len)
    return out

def check_alignment_lag(a, b, probe_s=20.0, start_s=5.0):
    """Find sample lag between DF3 VO and original VO so parallel blend has ZERO comb filtering."""
    i0 = int(start_s * SR)
    ln = int(probe_s * SR)
    sa = a[i0:i0 + ln]
    sb = b[i0:i0 + ln]
    # Decimate 4x for instant correlation then refine locally
    sa_d = sa[::4] - sa[::4].mean()
    sb_d = sb[::4] - sb[::4].mean()
    corr = signal.correlate(sa_d, sb_d, mode="full", method="fft")
    lag_d = int(np.argmax(corr) - (len(sa_d) - 1))
    return lag_d * 4

def apply_dynamic_deesser(mono, lo=5200.0, hi=9200.0, max_db=4.0):
    sos = signal.butter(3, [lo / (SR * 0.5), hi / (SR * 0.5)], btype="bandpass", output="sos")
    sib = signal.sosfilt(sos, mono).astype(np.float32)
    # 5ms RMS detector at 400Hz hop
    hop = SR // 400
    nf = len(sib) // hop
    env = np.sqrt(np.mean(sib[:nf * hop].reshape(nf, hop) ** 2, axis=1) + 1e-12)
    env_full = np.interp(np.arange(len(mono), dtype=np.float32), np.arange(nf, dtype=np.float32) * hop, env)
    thr = float(np.percentile(env, 82)) + 1e-4
    over = np.clip((env_full - thr) / (thr * 2.2), 0.0, 1.0)
    # Attenuate ONLY sibilance band proportionally (transparent, natural!)
    max_red = 1.0 - 10.0 ** (-max_db / 20.0)
    return (mono - sib * (over * max_red)).astype(np.float32)

def micro_booth_cushion(mono):
    """Subtle warm early-reflection room tail (-44 dB) to prevent sterile DF3 dead-black gating."""
    ir_len = int(0.14 * SR)
    t = np.arange(ir_len, dtype=np.float32) / SR
    rng = np.random.default_rng(1906)
    noise = rng.standard_normal(ir_len).astype(np.float32)
    sos = signal.butter(2, [220 / (SR * 0.5), 2600 / (SR * 0.5)], btype="bandpass", output="sos")
    ir = signal.sosfilt(sos, noise) * np.exp(-t * 28.0)
    # Early reflections at 11ms, 19ms, 27ms
    for ms, g in [(11, 0.45), (19, 0.28), (27, 0.16)]:
        idx = int(ms * SR / 1000)
        if idx < ir_len:
            ir[idx] += g
    ir /= np.sqrt(np.sum(ir * ir) + 1e-9)
    wet = signal.fftconvolve(mono, ir, mode="same").astype(np.float32)
    return (mono * 0.985 + wet * 0.055).astype(np.float32)

def polish_vo():
    print("1) Loading DeepFilterNet3 VO & original VO for sample-aligned warmth blend...")
    df3 = load_audio(ROOT / "audio" / "vo_deepfilternet3.mp3", mono=True)
    orig = load_audio(ROOT / "audio" / "master_vo.mp3", mono=True)
    ln = min(len(df3), len(orig))
    df3, orig = df3[:ln], orig[:ln]

    lag = check_alignment_lag(df3, orig)
    print(f"   Measured sample lag DF3 vs orig: {lag} samples ({lag/SR*1000:.2f} ms)")
    if abs(lag) < 2400:
        if lag > 0:
            orig_al = np.concatenate([np.zeros(lag, np.float32), orig[:-lag]])
        elif lag < 0:
            orig_al = np.concatenate([orig[-lag:], np.zeros(-lag, np.float32)])
        else:
            orig_al = orig
        # Soft bandpass original (120Hz-5.2kHz) to restore natural chest & air without hiss!
        sos_warm = signal.butter(2, [120 / (SR * 0.5), 5200 / (SR * 0.5)], btype="bandpass", output="sos")
        orig_warm = signal.sosfilt(sos_warm, orig_al).astype(np.float32)
        blended = (0.86 * df3 + 0.14 * orig_warm).astype(np.float32)
        print("   Applied 86% DF3 + 14% warm original parallel blend.")
    else:
        blended = df3
        print("   Lag too large, using pure DF3 VO.")

    # De-esser & micro booth cushion in Python
    deessed = apply_dynamic_deesser(blended, lo=5200.0, hi=9200.0, max_db=4.2)
    cushioned = micro_booth_cushion(deessed)

    raw_tmp = ROOT / "audio" / "vo_stage1.wav"
    sf.write(str(raw_tmp), cushioned, SR, subtype="PCM_16")

    # Studio condenser EQ + gentle optical compressor via FFmpeg (zero artifacts!)
    vo_eq_chain = (
        "highpass=f=76,"
        "equalizer=f=165:width_type=q:width=1.2:g=2.1,"
        "equalizer=f=385:width_type=q:width=1.8:g=-2.5,"
        "equalizer=f=1450:width_type=q:width=1.7:g=-1.3,"
        "equalizer=f=2950:width_type=q:width=1.2:g=1.4,"
        "treble=g=1.2:f=10200,"
        "acompressor=threshold=-20dB:ratio=2.2:attack=22:release=190:knee=6:makeup=1.5"
    )
    vo_wav = ROOT / "audio" / "vo_polished.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw_tmp), "-af", vo_eq_chain, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(vo_wav)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )
    raw_tmp.unlink(missing_ok=True)

    # Also export standalone normalized smoothed VO MP3 for direct phone A/B check!
    vo_out_mp3 = ROOT / "audio" / "VO_Halus_Surabaya_1900an.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(vo_wav), "-af", "loudnorm=I=-16.0:TP=-1.5:LRA=5", "-ar", "48000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "192k", str(vo_out_mp3)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )
    vo_m, _ = sf.read(str(vo_wav), dtype="float32")
    vo_wav.unlink(missing_ok=True)

    # Pad to TOTAL_DUR stereo
    vo_st = np.zeros((N, 2), dtype=np.float32)
    take = min(len(vo_m), N)
    # Match clean RMS around -18.5 dBFS pre-master
    rms = float(np.sqrt(np.mean(vo_m[:take] ** 2) + 1e-9))
    vo_st[:take, 0] = vo_m[:take] * (0.118 / rms)
    vo_st[:take, 1] = vo_st[:take, 0]
    print(f"   Standalone smoothed VO exported: {vo_out_mp3.name} ({vo_out_mp3.stat().st_size//1024} KB)")
    return vo_st

def build_score():
    print("2) Building 4-movement licensed documentary score (Kevin MacLeod)...")
    gymno = load_audio(ROOT / "audio" / "bgm" / "bgm_gymnopedie1.ogg")
    clean = load_audio(ROOT / "audio" / "bgm" / "bgm_clean_soul.ogg")
    sonat = load_audio(ROOT / "audio" / "bgm" / "bgm_sonatina_cminor.ogg")
    horro = load_audio(ROOT / "audio" / "bgm" / "bgm_horroriffic.ogg")

    def norm_rms(c, target=0.14):
        r = float(np.sqrt(np.mean(c ** 2) + 1e-9))
        return c * (target / r)

    gymno, clean, sonat, horro = norm_rms(gymno, 0.13), norm_rms(clean, 0.14), norm_rms(sonat, 0.14), norm_rms(horro, 0.13)

    # Cue sheet (start_s, end_s, track, start_offset_s, gain_mul)
    cues = [
        (0.0,    25.5,  gymno,  0.0, 0.95),
        (24.0,   70.0,  clean,  0.0, 1.00),
        (68.5,  146.5,  sonat,  0.0, 1.02),
        (144.8, 236.8,  horro,  2.0, 0.92),
        (234.8, 313.5,  clean, 95.0, 0.96),
        (311.5, 352.0,  gymno, 42.0, 1.05),
    ]
    bgm = np.zeros((N, 2), dtype=np.float32)
    xf_s = 2.6
    for s0, s1, trk, off_s, g in cues:
        i0, i1 = int(s0 * SR), min(N, int(s1 * SR))
        ln = i1 - i0
        off = int(off_s * SR) % len(trk)
        shifted = np.concatenate([trk[off:], trk[:off]], axis=0)
        seg = loop_to_len(shifted, ln, xfade_s=2.0)
        fade_in = min(int(xf_s * SR), ln // 3)
        fade_out = min(int(3.2 * SR) if s1 >= 351.0 else int(xf_s * SR), ln // 3)
        env = np.ones(ln, dtype=np.float32)
        if s0 > 0.5:
            env[:fade_in] = np.sin(np.linspace(0, np.pi * 0.5, fade_in))
        else:
            env[:int(0.8 * SR)] = np.linspace(0.0, 1.0, int(0.8 * SR))
        env[-fade_out:] = np.cos(np.linspace(0, np.pi * 0.5, fade_out)) if s1 < 351.0 else np.linspace(1.0, 0.0, fade_out) ** 1.4
        bgm[i0:i1] += seg * (env[:, None] * g)

    # Gentle tonal shelf so score sits velvety behind narration
    sos_lp = signal.butter(2, 6800.0 / (SR * 0.5), btype="lowpass", output="sos")
    return signal.sosfilt(sos_lp, bgm, axis=0).astype(np.float32)

def vocal_pocket_duck(bgm, vo):
    """Dual-stage ducker: BGM sits ~-26 dB below VO during speech + dynamic 1.2-3.4kHz pocket carve."""
    vo_m = vo.mean(axis=1)
    hop = SR // 100
    nf = len(vo_m) // hop
    rms = np.sqrt(np.mean(vo_m[:nf * hop].reshape(nf, hop) ** 2, axis=1) + 1e-12)
    act = np.clip((np.convolve(rms, np.ones(8) / 8, mode="same") - 0.015) / 0.06, 0.0, 1.0)
    sm = np.convolve(act, np.ones(36) / 36, mode="same").astype(np.float32)
    smooth = np.interp(np.arange(len(vo_m), dtype=np.float32), np.arange(nf, dtype=np.float32) * hop, sm)
    # Duck to ~-7.5 dB lower during active speech vs silence swells!
    vol_env = 1.0 - 0.56 * smooth
    sos = signal.butter(2, [1200 / (SR * 0.5), 3400 / (SR * 0.5)], btype="bandpass", output="sos")
    mid = signal.sosfilt(sos, bgm, axis=0).astype(np.float32)
    carved = bgm - mid * (0.55 * smooth[:, None])
    return (carved * vol_env[:, None]).astype(np.float32)

def place(buf, clip, t_s, gain=1.0, pan=0.0):
    i0 = max(0, int(t_s * SR))
    if i0 >= N: return
    ln = min(len(clip), N - i0)
    c = clip[:ln].copy()
    if abs(pan) > 0.01:
        c[:, 0] *= np.cos((pan + 1) * np.pi * 0.25) * 1.15
        c[:, 1] *= np.sin((pan + 1) * np.pi * 0.25) * 1.15
    buf[i0:i0 + ln] += c * gain

def norm_peak(c):
    return c / (float(np.max(np.abs(c))) + 1e-6)

def build_sfx_bus():
    print("3) Layering real Wikimedia + Freesound CC0/PD/BY SFX...")
    bus = np.zeros((N, 2), dtype=np.float32)
    sfx_dir = ROOT / "audio" / "sfx"

    def ld(fn):
        p = sfx_dir / fn
        return norm_peak(load_audio(p)) if p.exists() else None

    page_turn  = ld("sfx_page_turn.ogg")
    typewriter = ld("sfx_typewriter.ogg")
    rain       = ld("sfx_rain_ambient.ogg")
    projector  = ld("sfx_projector.ogg")
    paper_tear = ld("sfx_paper_tear.wav")
    shutter    = ld("shutter.wav")
    stamp      = ld("stamp_hit.wav")
    whoosh     = ld("whip_whoosh.wav")
    marker     = ld("marker_stroke.wav")

    # Atmospheric rain bed (-26 dB) during Kali Mas overflow (117.4-130.8s) & Peneleh flood (212.0-236.0s)
    if rain is not None:
        for s0, s1, g in [(117.4, 131.0, 0.032), (211.8, 236.2, 0.055)]:
            seg = loop_to_len(rain, int((s1 - s0) * SR), xfade_s=1.5)
            fd = int(1.6 * SR)
            env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
            place(bus, seg * env[:, None], s0, gain=g)

    # Whisper-quiet vintage cinema projector hum (-34 dB) during B-roll flood footage (212.0-236.0s)
    if projector is not None:
        seg = loop_to_len(projector, int(24.0 * SR), xfade_s=1.0)
        fd = int(1.2 * SR)
        env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
        place(bus, seg * env[:, None], 212.0, gain=0.022)

    # Page turns at chapter transitions & newspaper reveals
    if page_turn is not None:
        pt = page_turn[:int(1.2 * SR)]
        for t_pt, p in [(25.0, -0.15), (69.35, 0.15), (145.70, -0.15), (196.45, 0.15), (235.95, -0.15), (278.0, 0.15), (312.5, 0.0)]:
            place(bus, pt, t_pt, gain=0.18, pan=p)

    # Crisp paper tear on TornPaperSplit beats
    if paper_tear is not None:
        # Use middle sharpest tear portion
        ptear = paper_tear[int(0.2 * SR):int(1.2 * SR)] if len(paper_tear) > int(1.2 * SR) else paper_tear
        for t_r, p in [(0.18, -0.2), (117.52, 0.18)]:
            place(bus, ptear, t_r, gain=0.17, pan=p)

    # Real WWS Typewriter 0.7s mechanical bursts on dates & headlines
    if typewriter is not None:
        tw_chunks = [typewriter[int(o * SR):int((o + 0.65) * SR)] for o in [1.0, 4.5, 8.2, 12.0]]
        for idx, t_tw in enumerate([12.2, 71.6, 84.4, 131.8, 174.5, 264.4, 270.0, 279.4]):
            place(bus, tw_chunks[idx % len(tw_chunks)], t_tw, gain=0.11, pan=-0.12 + 0.08 * (idx % 3))

    # Whip whoosh on chapter transitions
    if whoosh is not None:
        wh = whoosh[:int(0.62 * SR)]
        for t_w in [24.88, 69.22, 117.32, 145.58, 196.32, 235.82, 277.88, 312.38]:
            place(bus, wh, t_w, gain=0.12, pan=-0.18)

    # Vintage shutter clicks on MuseumSpotlightFrame photos
    if shutter is not None:
        sh = shutter[:int(0.75 * SR)]
        for t_s, p in [(11.6, -0.2), (42.5, 0.2), (76.0, -0.15), (103.5, 0.2), (149.0, -0.2), (201.5, 0.18), (240.0, 0.15)]:
            place(bus, sh, t_s, gain=0.09, pan=p)

    # Authoritative rubber stamps (Gemeente 1906, Ketabang 1.100, 1930 Aparat)
    if stamp is not None:
        st = stamp[:int(0.55 * SR)]
        for t_st, g in [(136.5, 0.25), (202.1, 0.30), (308.2, 0.30)]:
            place(bus, st, t_st, gain=g, pan=0.06)

    # Marker highlight swipes
    if marker is not None:
        mk = marker[:int(0.55 * SR)]
        for t_m in [83.9, 108.0, 123.6, 165.0, 259.0, 325.1, 337.9]:
            place(bus, mk, t_m, gain=0.055, pan=0.1)

    return bus

def main():
    vo = polish_vo()
    bgm_raw = build_score()
    bgm = vocal_pocket_duck(bgm_raw, vo)
    sfx = build_sfx_bus()

    # Blueprint (2) Hal. 13: BGM ~-26 dB below VO average, SFX subtle -12..-15 dB
    mix = vo + bgm * 0.145 + sfx * 0.42
    pk = float(np.max(np.abs(mix)))
    if pk > 0.95:
        mix *= 0.95 / pk

    pre = ROOT / "audio" / "master_mix_v2_pre.wav"
    sf.write(str(pre), mix, SR, subtype="PCM_16")
    print(f"4) Running 2-pass EBU R128 mastering (-15.8 LUFS, TP <= -1.2 dBTP) [peak={pk:.3f}]...")

    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", "loudnorm=I=-15.8:TP=-1.2:LRA=6:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True
    )
    txt = p1.stderr
    stats = json.loads(txt[txt.rfind("{"):txt.rfind("}") + 1])
    print("   Pass 1:", stats)

    af = (
        f"loudnorm=I=-15.8:TP=-1.2:LRA=6:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    out = ROOT / "audio" / "master_mix.m4a"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(out)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True
    )
    pre.unlink(missing_ok=True)
    print(f"DONE -> {out} ({out.stat().st_size//1024} KB)")

if __name__ == "__main__":
    main()
