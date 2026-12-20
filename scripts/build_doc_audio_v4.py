#!/usr/bin/env python3
"""
Vox-Style Broadcast Sound Designer & Mastering Engine v4
Driven directly by timeline/chapters_v6.json + audio/vo_v6_edited.mp3 (RNNoise sh.rnnn!).
Clearer, punchier phone-speaker & headphone balance:
  - Integrated Mix: -14.2 LUFS, TP <= -1.0 dBTP, 48kHz stereo AAC
  - 5-Act Kevin MacLeod Documentary Score (HPF 105Hz + subtle 2.5-4.5kHz clarity sheen):
      * During speech: -10.8 dB below VO RMS (vivid & emotive even on phone speakers!)
      * During pauses / chapter seams / end credits: swells cleanly to -5.5 dB below VO
      * Gentle vocal-pocket carve: ONLY -2.6 dB @ 1.9-2.9 kHz (NO midband mud/muting!)
  - 11 Hybrid Tactile SFX synced to chapters_v6.json exact boundaries:
      * Stamps: timpani swell + real stamp_hit (-4.5 dB) + warm 2nd-harmonic chest boom
      * Chapter seams: stereo whip_whoosh + sub-boom + crisp page turn
      * Paper tear, WWS typewriter bursts, antique clock ticking, shutter, marker, rain, projector
"""
import json
import subprocess
from pathlib import Path
import numpy as np
from scipy import signal
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
META = json.loads((ROOT / "timeline/chapters_v6.json").read_text(encoding="utf-8"))
CH = {c["id"]: c for c in META["chapters"]}
SR = 48000
TOTAL_DUR = float(META["totalDuration"])
N = int(round(TOTAL_DUR * SR))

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

def loop_to_len(clip, target_n, xfade_s=1.8):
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

def norm_rms(c, target=0.145):
    return c * (target / float(np.sqrt(np.mean(c ** 2) + 1e-9)))

def norm_peak(c, target=0.94):
    return c * (target / (float(np.max(np.abs(c))) + 1e-6))

def synth_sub_boom(dur=0.95):
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    freq = 108.0 * np.exp(-t * 5.2) + 40.0
    ph = 2 * np.pi * np.cumsum(freq) / SR
    sub = np.sin(ph) * np.exp(-t * 4.0) * np.minimum(1.0, t / 0.008)
    punch = np.sin(2 * ph) * np.exp(-t * 9.5) * 0.42
    mono = sub * 0.78 + punch
    return norm_peak(np.stack([mono, mono], axis=1).astype(np.float32), 0.92)

def build_score():
    print("1) Building brighter, clearer 5-act Vox score...")
    gymno  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_gymnopedie1.ogg"), 0.145)
    clean  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_clean_soul.ogg"), 0.15)
    sonat  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_sonatina_cminor.ogg"), 0.15)
    darkw  = norm_rms(load_audio(ROOT / "audio/bgm/bgm_dark_walk.mp3"), 0.155)
    invest = norm_rms(load_audio(ROOT / "audio/bgm/bgm_investigations.mp3"), 0.16)

    c1a = CH["ch01a_hook_identitas"]["start"]
    c1b = CH["ch01b_pra1900_ruang"]["start"]
    c2  = CH["ch02_krisis_air_1903"]["start"]
    c4  = CH["ch04_wabah_tillema"]["start"]
    c6a = CH["ch06a_kampongverbetering"]["start"]
    c7  = CH["ch07_kesimpulan_kredit"]["start"]

    cues = [
        (c1a, c1b + 0.8, gymno,  0.0,  1.00),
        (c1b - 0.8, c2 + 0.8, clean, 0.0, 1.02),
        (c2 - 0.8, c4 + 0.8, sonat,  0.0, 1.04),
        (c4 - 0.8, c6a + 0.8, darkw, 0.0, 1.08),
        (c6a - 0.8, c7 + 0.8, invest, 0.0, 1.12),
        (c7 - 0.8, TOTAL_DUR, gymno, 42.0, 1.18),
    ]
    bgm = np.zeros((N, 2), dtype=np.float32)
    xf_s = 2.0
    for s0, s1, trk, off_s, g in cues:
        i0, i1 = max(0, int(s0 * SR)), min(N, int(s1 * SR))
        ln = i1 - i0
        off = int(off_s * SR) % len(trk)
        shifted = np.concatenate([trk[off:], trk[:off]], axis=0)
        seg = loop_to_len(shifted, ln, xfade_s=1.8)
        fi = min(int(xf_s * SR), ln // 3)
        fo = min(int(3.0 * SR) if s1 >= TOTAL_DUR - 0.5 else int(xf_s * SR), ln // 3)
        env = np.ones(ln, dtype=np.float32)
        env[:fi] = np.sin(np.linspace(0, np.pi * 0.5, fi)) if s0 > 0.5 else np.linspace(0.15, 1.0, fi)
        env[-fo:] = (np.cos(np.linspace(0, np.pi * 0.5, fo)) if s1 < TOTAL_DUR - 0.5
                     else np.linspace(1.0, 0.0, fo) ** 1.35)
        bgm[i0:i1] += seg * (env[:, None] * g)

    # Phone-speaker clarity: HPF 105Hz + subtle +1.5dB 2.5-4.8kHz definition sheen!
    sos_hp = signal.butter(2, 105.0 / (SR * 0.5), btype="highpass", output="sos")
    bgm = signal.sosfilt(sos_hp, bgm, axis=0).astype(np.float32)
    sos_hi = signal.butter(2, [2500.0 / (SR * 0.5), 5200.0 / (SR * 0.5)], btype="bandpass", output="sos")
    bgm = bgm + signal.sosfilt(sos_hi, bgm, axis=0).astype(np.float32) * 0.18
    return bgm

def vocal_pocket_duck(bgm, vo):
    """Gentle duck (-3.6 dB during speech + light -2.5 dB pocket @ 1.9-2.9kHz) so music stays vivid!"""
    vo_m = vo.mean(axis=1)
    hop = SR // 100
    nf = len(vo_m) // hop
    rms = np.sqrt(np.mean(vo_m[:nf * hop].reshape(nf, hop) ** 2, axis=1) + 1e-12)
    act = np.clip((np.convolve(rms, np.ones(7) / 7, mode="same") - 0.02) / 0.07, 0.0, 1.0)
    sm = np.convolve(act, np.ones(26) / 26, mode="same").astype(np.float32)
    smooth = np.interp(np.arange(len(vo_m), dtype=np.float32), np.arange(nf, dtype=np.float32) * hop, sm)
    vol_env = 1.0 - 0.34 * smooth
    sos = signal.butter(2, [1900 / (SR * 0.5), 2900 / (SR * 0.5)], btype="bandpass", output="sos")
    mid = signal.sosfilt(sos, bgm, axis=0).astype(np.float32)
    return ((bgm - mid * (0.25 * smooth[:, None])) * vol_env[:, None]).astype(np.float32)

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
    print("2) Syncing 11 crisp SFX layers to exact v6 chapter timestamps...")
    bus = np.zeros((N, 2), dtype=np.float32)
    sd = ROOT / "audio/sfx"

    def ld(fn):
        p = sd / fn
        return norm_peak(load_audio(p), 0.94) if p.exists() else None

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

    # Crisp Paper Tears on TornPaperSplit beats
    if paper_tear is not None:
        ptear = paper_tear[int(0.2 * SR):int(1.25 * SR)] if len(paper_tear) > int(1.25 * SR) else paper_tear
        for t_r, p in [(0.15, -0.2), (CH["ch03_kalimas_gemeente"]["start"] + 0.08, 0.2)]:
            place(bus, ptear, t_r, gain=0.50, pan=p)

    # All 8 chapter seams: whoosh + warm sub boom + page turn
    for c in META["chapters"][1:]:
        tc = float(c["start"])
        if whoosh is not None:
            place(bus, whoosh[:int(0.65 * SR)], tc - 0.16, gain=0.44, pan=-0.18)
        place(bus, boom, tc - 0.02, gain=0.34)
        if page_turn is not None:
            place(bus, page_turn[:int(1.1 * SR)], tc + 0.04, gain=0.46, pan=0.14)

    # Authoritative Stamps synced dynamically inside ch03, ch05, ch06b!
    stamps = [
        (CH["ch03_kalimas_gemeente"]["start"] + 19.0 * (CH["ch03_kalimas_gemeente"]["duration"] / 28.25), 0.62),
        (CH["ch05_ketabang_aturan"]["start"]  +  5.6 * (CH["ch05_ketabang_aturan"]["duration"] / 39.50),  0.76),
        (CH["ch06b_benturan_budaya"]["start"] + 30.2 * (CH["ch06b_benturan_budaya"]["duration"] / 34.50), 0.76),
    ]
    for ts, g in stamps:
        if timpani is not None:
            tr = timpani[:int(1.15 * SR)]
            fade = np.linspace(0.22, 1.0, len(tr), dtype=np.float32)[:, None]
            place(bus, tr * fade, ts - 0.95, gain=0.30)
        if stamp is not None:
            place(bus, stamp[:int(0.55 * SR)], ts, gain=g, pan=0.05)
        place(bus, boom, ts, gain=0.44)

    # Mechanical WWS Typewriter bursts synced to date/headline reveals
    tw_times = [
        CH["ch01a_hook_identitas"]["start"] + 14.5,
        CH["ch02_krisis_air_1903"]["start"] + 2.5,
        CH["ch02_krisis_air_1903"]["start"] + 16.5,
        CH["ch03_kalimas_gemeente"]["start"] + 13.5,
        CH["ch04_wabah_tillema"]["start"] + 25.0,
        CH["ch06a_kampongverbetering"]["start"] + 27.5,
        CH["ch06a_kampongverbetering"]["start"] + 33.0,
        CH["ch06b_benturan_budaya"]["start"] + 1.4,
    ]
    if typewriter is not None:
        chunks = [typewriter[int(o * SR):int((o + 0.72) * SR)] for o in [0.8, 4.2, 8.0, 12.2]]
        for idx, t_tw in enumerate(tw_times):
            place(bus, chunks[idx % len(chunks)], t_tw, gain=0.40, pan=-0.12 + 0.08 * (idx % 3))

    # Antique clockwork ticking under key historical tension windows!
    if clock_tick is not None:
        windows = [
            (CH["ch02_krisis_air_1903"]["start"] + 2.0, CH["ch02_krisis_air_1903"]["start"] + 12.5, 0.21),
            (CH["ch05_ketabang_aturan"]["start"] + 0.2, CH["ch05_ketabang_aturan"]["start"] + 5.6,  0.24),
            (CH["ch06b_benturan_budaya"]["start"] + 0.2, CH["ch06b_benturan_budaya"]["start"] + 7.5, 0.20),
        ]
        for s0, s1, g in windows:
            seg = loop_to_len(clock_tick, int((s1 - s0) * SR), xfade_s=0.3)
            fd = int(0.8 * SR)
            env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
            place(bus, seg * env[:, None], s0, gain=g, pan=0.18)

    # Vintage Camera Shutter clicks on gallery frames
    if shutter is not None:
        sh = shutter[:int(0.75 * SR)]
        for t_s, p in [
            (CH["ch01a_hook_identitas"]["start"] + 14.0, -0.2),
            (CH["ch01b_pra1900_ruang"]["start"] + 17.5, 0.2),
            (CH["ch02_krisis_air_1903"]["start"] + 7.0, -0.15),
            (CH["ch02_krisis_air_1903"]["start"] + 31.0, 0.2),
            (CH["ch04_wabah_tillema"]["start"] + 0.5, -0.2),
            (CH["ch05_ketabang_aturan"]["start"] + 0.4, 0.18),
            (CH["ch06a_kampongverbetering"]["start"] + 2.0, 0.15),
        ]:
            place(bus, sh, t_s, gain=0.40, pan=p)

    # Highlighter Marker Swipes
    if marker is not None:
        mk = marker[:int(0.55 * SR)]
        for t_m in [10.0, CH["ch02_krisis_air_1903"]["start"] + 16.0, CH["ch03_kalimas_gemeente"]["start"] + 5.8,
                    CH["ch04_wabah_tillema"]["start"] + 22.0, CH["ch06a_kampongverbetering"]["start"] + 22.0,
                    CH["ch07_kesimpulan_kredit"]["start"] + 11.5, CH["ch07_kesimpulan_kredit"]["start"] + 24.0]:
            place(bus, mk, t_m, gain=0.34, pan=0.12)

    # Rain & 16mm Projector Ambience under Kali Mas 1904 & Peneleh 1924 flood B-roll
    c3s = CH["ch03_kalimas_gemeente"]["start"]
    c5s = CH["ch05_ketabang_aturan"]["start"]
    c5d = CH["ch05_ketabang_aturan"]["duration"]
    broll_s = c5s + 15.5 * (c5d / 39.50)
    broll_d = CH["ch05_ketabang_aturan"]["end"] - broll_s
    if rain is not None:
        for s0, s1, g in [(c3s, c3s + 12.6, 0.16), (broll_s, CH["ch05_ketabang_aturan"]["end"], 0.21)]:
            seg = loop_to_len(rain, int((s1 - s0) * SR), xfade_s=1.2)
            fd = int(1.2 * SR)
            env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
            place(bus, seg * env[:, None], s0, gain=g)

    if projector is not None:
        seg = loop_to_len(projector, int(broll_d * SR), xfade_s=1.0)
        fd = int(1.0 * SR)
        env = np.ones(len(seg), np.float32); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
        place(bus, seg * env[:, None], broll_s, gain=0.16)

    return bus

def main():
    print("0) Loading RNNoise-denoised, retake-free VO v6 (vo_v6_edited.mp3)...")
    vo_m = load_audio(ROOT / "audio/vo_v6_edited.mp3", mono=True)
    vo = np.zeros((N, 2), dtype=np.float32)
    take = min(len(vo_m), N)
    rms = float(np.sqrt(np.mean(vo_m[:take] ** 2) + 1e-9))
    vo[:take, 0] = vo_m[:take] * (0.168 / rms)
    vo[:take, 1] = vo[:take, 0]

    bgm_raw = build_score()
    bgm = vocal_pocket_duck(bgm_raw, vo)
    sfx = build_sfx_bus()

    # Vivid, phone-audible documentary balance (~-10.8 dB BGM delta during speech!)
    mix = vo + bgm * 0.49 + sfx * 0.80
    pk = float(np.max(np.abs(mix)))
    if pk > 0.96:
        mix *= 0.96 / pk

    vo_db = 20 * np.log10(np.sqrt(np.mean(vo[:take] ** 2)) + 1e-9)
    bgm_db = 20 * np.log10(np.sqrt(np.mean((bgm[:take] * 0.49) ** 2)) + 1e-9)
    sfx_pk = 20 * np.log10(np.max(np.abs(sfx * 0.80)) + 1e-9)
    print(f"   LEVELS -> VO RMS: {vo_db:.1f} dBFS | BGM RMS (ducked): {bgm_db:.1f} dBFS (delta: {bgm_db - vo_db:.1f} dB) | SFX peak: {sfx_pk:.1f} dBFS")

    pre = ROOT / "audio/master_mix_v4_pre.wav"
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
