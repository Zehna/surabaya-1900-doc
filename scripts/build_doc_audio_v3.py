#!/usr/bin/env python3
"""
Vox-Style Broadcast Sound Designer & Mastering Engine v3
Reuses smoothed DeepFilterNet3 VO (audio/VO_Halus_Surabaya_1900an.mp3) and fixes
phone-speaker audibility!
Balance targets (measured for small phone speakers AND YouTube headphones):
  - Integrated Mix: -14.5 LUFS, TP <= -1.0 dBTP, 48kHz stereo
  - BGM (5-act Kevin MacLeod documentary suite, HPF 110Hz):
      * During narration: -11.5 to -13 dB below VO (clearly audible & rhythmic!)
      * During pauses / seams / credits: swells to -6 dB below VO
      * Gentle vocal-pocket carve: -3.2 dB @ 1.9-2.9 kHz (NO midband muting!)
  - SFX (3-layer hybrid cinema foley, clearly tactile on phone speakers):
      * Stamps: -5 dB real stamp + sub-thump + timpani roll lead-in
      * Transitions: -8 dB whoosh + warm sub boom + crisp page turn
      * Paper tear: -7 dB | Typewriter: -9 dB | Shutter: -9 dB | Marker: -10 dB
      * Mechanical clock ticking: -17 dB tension pulse on key historical dates
      * Rain & 16mm projector ambience: -16 dB during flood/B-roll beats
"""
import json
import subprocess
from pathlib import Path
import numpy as np
from scipy import signal
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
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
            t = np.linspace(0, np.pi * 0.5, xf, dtype=np.float32)[:, None]
            out[pos - xf:pos] = out[pos - xf:pos] * np.cos(t) + clip[:xf] * np.sin(t)
            copy_len = min(len(clip) - xf, target_n - pos)
            if copy_len > 0:
                out[pos:pos + copy_len] = clip[xf:xf + copy_len]
            pos += max(1, copy_len)
    return out

def norm_rms(c, target=0.14):
    r = float(np.sqrt(np.mean(c ** 2) + 1e-9))
    return c * (target / r)

def norm_peak(c, target=0.95):
    return c * (target / (float(np.max(np.abs(c))) + 1e-6))

def synth_sub_boom(dur=0.95):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    freq = 105.0 * np.exp(-t * 5.2) + 38.0
    ph = 2 * np.pi * np.cumsum(freq) / SR
    sub = np.sin(ph) * np.exp(-t * 4.2) * np.minimum(1.0, t / 0.008)
    # Add subtle 2nd harmonic punch so small phone speakers FEEL the thump!
    punch = np.sin(2 * ph) * np.exp(-t * 10.5) * 0.35
    mono = (sub * 0.8 + punch)
    return norm_peak(np.stack([mono, mono], axis=1).astype(np.float32), 0.9)

def build_score():
    print("1) Building 5-act audible Vox-style score (Kevin MacLeod, HPF 110Hz)...")
    gymno  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_gymnopedie1.ogg"), 0.14)
    clean  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_clean_soul.ogg"), 0.145)
    sonat  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_sonatina_cminor.ogg"), 0.145)
    darkw  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_dark_walk.mp3"), 0.15)
    invest = norm_rms(load_audio(ROOT / "audio/bgm/bgm_investigations.mp3"), 0.155)

    cues = [
        (0.0,    25.2,  gymno,   0.0, 1.00),  # Prolog: reflective piano
        (24.2,   69.8,  clean,   0.0, 1.00),  # Bab I: urban foundation
        (68.6,  146.2,  sonat,   0.0, 1.02),  # Bab II-III: cholera & 1903 inequality
        (145.0, 236.5,  darkw,   0.0, 1.08),  # Bab IV-V: 57/1000, Tillema, Ketabang, Peneleh
        (235.2, 313.0,  invest,  0.0, 1.08),  # Bab VI: Vox investigative groove 1925-1931
        (311.8, 352.0,  gymno,  42.0, 1.15),  # Finale: bookend resolution + warm swell
    ]
    bgm = np.zeros((N, 2), dtype=np.float32)
    xf_s = 2.0
    for s0, s1, trk, off_s, g in cues:
        i0, i1 = int(s0 * SR), min(N, int(s1 * SR))
        ln = i1 - i0
        off = int(off_s * SR) % len(trk)
        shifted = np.concatenate([trk[off:], trk[:off]], axis=0)
        seg = loop_to_len(shifted, ln, xfade_s=1.8)
        fade_in = min(int(xf_s * SR), ln // 3)
        fade_out = min(int(2.8 * SR) if s1 >= 351.0 else int(xf_s * SR), ln // 3)
        env = np.ones(ln, dtype=np.float32)
        if s0 > 0.5:
            env[:fade_in] = np.sin(np.linspace(0, np.pi * 0.5, fade_in))
        else:
            env[:int(0.35 * SR)] = np.linspace(0.0, 1.0, int(0.35 * SR))
        env[-fade_out:] = (np.cos(np.linspace(0, np.pi * 0.5, fade_out)) if s1 < 351.0
                           else np.linspace(1.0, 0.0, fade_out) ** 1.35)
        bgm[i0:i1] += seg * (env[:, None] * g)

    # HPF 110Hz so phone speakers don't lose music to muddy sub-bass; keep full crisp highs!
    sos_hp = signal.butter(2, 110.0 / (SR * 0.5), btype="highpass", output="sos")
    return signal.sosfilt(sos_hp, bgm, axis=0).astype(np.float32)

def vocal_pocket_duck(bgm, vo):
    """Phone-friendly gentle ducker: -4.2 dB duck during speech + light -3 dB 1.9-2.9kHz pocket."""
    vo_m = vo.mean(axis=1)
    hop = SR // 100
    nf = len(vo_m) // hop
    rms = np.sqrt(np.mean(vo_m[:nf * hop].reshape(nf, hop) ** 2, axis=1) + 1e-12)
    act = np.clip((np.convolve(rms, np.ones(7) / 7, mode="same") - 0.02) / 0.07, 0.0, 1.0)
    sm = np.convolve(act, np.ones(28) / 28, mode="same").astype(np.float32)
    smooth = np.interp(np.arange(len(vo_m), dtype=np.float32), np.arange(nf, dtype=np.float32) * hop, sm)
    # Only -4.2 dB dip while speaking (swells back up in pauses & credits!)
    vol_env = 1.0 - 0.38 * smooth
    sos = signal.butter(2, [1900 / (SR * 0.5), 2950 / (SR * 0.5)], btype="bandpass", output="sos")
    mid = signal.sosfilt(sos, bgm, axis=0).astype(np.float32)
    carved = bgm - mid * (0.31 * smooth[:, None])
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

def build_sfx_bus():
    print("2) Layering tactile phone-audible SFX bus (11 real + hybrid sounds)...")
    bus = np.zeros((N, 2), dtype=np.float32)
    sfx_dir = ROOT / "audio/sfx"

    def ld(fn):
        p = sfx_dir / fn
        return norm_peak(load_audio(p), 0.92) if p.exists() else None

    page_turn  = ld("sfx_page_turn.ogg")
    typewriter = ld("sfx_typewriter.ogg")
    rain       = ld("sfx_rain_ambient.ogg")
    projector  = ld("sfx_projector.ogg")
    paper_tear = ld("sfx_paper_tear.wav")
    clock_tick = ld("sfx_clock_tick.ogg")
    timpani    = ld("sfx_timpani.ogg")
    shutter    = ld("shutter.wav")
    stamp      = ld("stamp_hit.wav")
    whoosh     = ld("whip_whoosh.wav")
    marker     = ld("marker_stroke.wav")
    boom       = synth_sub_boom()

    # Crisp Paper Tears on TornPaperSplit beats (-6..-7 dB)
    if paper_tear is not None:
        ptear = paper_tear[int(0.2 * SR):int(1.25 * SR)] if len(paper_tear) > int(1.25 * SR) else paper_tear
        for t_r, p in [(0.15, -0.2), (117.50, 0.2)]:
            place(bus, ptear, t_r, gain=0.44, pan=p)

    # Chapter transitions: whoosh + sub-boom + page turn (punchy & unmistakable!)
    for t_c in [25.0, 69.35, 117.45, 145.70, 196.45, 235.95, 278.00, 312.50]:
        if whoosh is not None:
            place(bus, whoosh[:int(0.65 * SR)], t_c - 0.16, gain=0.38, pan=-0.18)
        place(bus, boom, t_c - 0.02, gain=0.28)
        if page_turn is not None:
            place(bus, page_turn[:int(1.1 * SR)], t_c + 0.04, gain=0.38, pan=0.14)

    # Authoritative Rubber Stamps (Gemeente 1906, Ketabang 1.100, 1930 Aparat)
    # 3-layer: Timpani swell lead-in + real stamp hit + warm chest boom!
    for t_st, g in [(136.45, 0.56), (202.05, 0.68), (308.20, 0.68)]:
        if timpani is not None:
            tr = timpani[:int(1.15 * SR)]
            fade = np.linspace(0.2, 1.0, len(tr), dtype=np.float32)[:, None]
            place(bus, tr * fade, t_st - 0.95, gain=0.24)
        if stamp is not None:
            place(bus, stamp[:int(0.55 * SR)], t_st, gain=g, pan=0.05)
        place(bus, boom, t_st, gain=0.38)

    # Real WWS Typewriter mechanical bursts right on dates & headlines
    if typewriter is not None:
        chunks = [typewriter[int(o * SR):int((o + 0.72) * SR)] for o in [0.8, 4.2, 8.0, 12.2]]
        for idx, t_tw in enumerate([12.2, 71.55, 84.3, 131.8, 174.5, 264.4, 270.0, 279.4]):
            place(bus, chunks[idx % len(chunks)], t_tw, gain=0.34, pan=-0.12 + 0.08 * (idx % 3))

    # Mechanical clockwork ticking under key historical tension windows!
    if clock_tick is not None:
        for s0, s1, g in [(71.8, 82.0, 0.16), (196.6, 202.0, 0.18), (278.2, 285.0, 0.15)]:
            seg = loop_to_len(clock_tick, int((s1 - s0) * SR), xfade_s=0.3)
            fd = int(0.8 * SR)
            env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
            place(bus, seg * env[:, None], s0, gain=g, pan=0.18)

    # Vintage Camera Shutter clicks on gallery frames swinging in
    if shutter is not None:
        sh = shutter[:int(0.75 * SR)]
        for t_s, p in [(11.6, -0.2), (42.5, 0.2), (76.0, -0.15), (103.5, 0.2),
                       (149.0, -0.2), (201.5, 0.18), (240.0, 0.15), (288.0, -0.15)]:
            place(bus, sh, t_s, gain=0.34, pan=p)

    # Crisp Highlighter Marker Swipes
    if marker is not None:
        mk = marker[:int(0.55 * SR)]
        for t_m in [8.8, 83.9, 108.0, 123.6, 165.0, 259.0, 325.1, 337.9]:
            place(bus, mk, t_m, gain=0.28, pan=0.12)

    # Atmospheric Rain (Kali Mas 1904 & Peneleh 1924 flood!) + Projector hum on B-roll
    if rain is not None:
        for s0, s1, g in [(117.4, 131.0, 0.13), (211.8, 236.2, 0.17)]:
            seg = loop_to_len(rain, int((s1 - s0) * SR), xfade_s=1.2)
            fd = int(1.4 * SR)
            env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
            place(bus, seg * env[:, None], s0, gain=g)

    if projector is not None:
        seg = loop_to_len(projector, int(24.0 * SR), xfade_s=1.0)
        fd = int(1.0 * SR)
        env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
        place(bus, seg * env[:, None], 212.0, gain=0.12)

    return bus

def main():
    print("0) Loading pre-smoothed DeepFilterNet3 VO (VO_Halus_Surabaya_1900an.mp3)...")
    vo_m = load_audio(ROOT / "audio/VO_Halus_Surabaya_1900an.mp3", mono=True)
    vo = np.zeros((N, 2), dtype=np.float32)
    take = min(len(vo_m), N)
    rms = float(np.sqrt(np.mean(vo_m[:take] ** 2) + 1e-9))
    vo[:take, 0] = vo_m[:take] * (0.168 / rms)  # ~-15.5 dBFS RMS anchor!
    vo[:take, 1] = vo[:take, 0]

    bgm_raw = build_score()
    bgm = vocal_pocket_duck(bgm_raw, vo)
    sfx = build_sfx_bus()

    # Phone-audible balance: BGM RMS ~-12.5 dB below VO during speech, -6 dB in pauses/credits!
    mix = vo + bgm * 0.44 + sfx * 0.72
    pk = float(np.max(np.abs(mix)))
    if pk > 0.96:
        mix *= 0.96 / pk

    # Quick quantitative dB report so we know exact VO vs BGM ratio!
    vo_db = 20 * np.log10(np.sqrt(np.mean(vo[:take] ** 2)) + 1e-9)
    bgm_db = 20 * np.log10(np.sqrt(np.mean((bgm[:take] * 0.44) ** 2)) + 1e-9)
    sfx_pk = 20 * np.log10(np.max(np.abs(sfx * 0.72)) + 1e-9)
    print(f"   LEVELS -> VO RMS: {vo_db:.1f} dBFS | BGM RMS (ducked): {bgm_db:.1f} dBFS (delta: {bgm_db - vo_db:.1f} dB) | SFX peak: {sfx_pk:.1f} dBFS")

    pre = ROOT / "audio/master_mix_v3_pre.wav"
    sf.write(str(pre), mix, SR, subtype="PCM_16")
    print(f"3) 2-pass EBU R128 mastering (-14.5 LUFS, TP <= -1.0 dBTP) [peak={pk:.3f}]...")

    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", "loudnorm=I=-14.5:TP=-1.0:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True
    )
    txt = p1.stderr
    stats = json.loads(txt[txt.rfind("{"):txt.rfind("}") + 1])
    print("   Pass 1:", stats)

    af = (
        f"loudnorm=I=-14.5:TP=-1.0:LRA=7:"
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
