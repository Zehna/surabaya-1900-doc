#!/usr/bin/env python3
"""
Winning Studio VO Pipeline:
  Pre-Declip (adeclip) -> Alibaba ClearerVoice MossFormer2_SE_48K (chunked float32, ZERO clipping)
  -> Adaptive STFT De-Harsh ('Soothe-lite') -> Velvety Breath & Pause Tamer (-15 dB)
  -> Warm Broadcast Clarity EQ -> Dual-Stage Leveling -> 2-Pass -16.0 LUFS / -1.5 dBTP
  -> Exact v6 CHAPTER_CUTS splice (351.41s, 100% synced to v6 & v7 Hybrid 2.5D video!).
Outputs:
  out/vo_lab/mf2_full/VO_Studio_AI_MossFormer2_Surabaya_1900an.mp3  (351.41s edited, 256kbps)
  out/vo_lab/mf2_full/mf2_full_raw_polished_545s.mp3                (optional full backup check)
  out/vo_lab/mf2_full/mf2_sample_0_40_v2.mp3                        (A/B sample)
  out/vo_lab/mf2_full/mf2_sample_220_265_v2.mp3                     (A/B tough-clip sample)
"""
import ast
import json
import subprocess
import time
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from scipy import signal
from scipy.ndimage import maximum_filter1d, median_filter, uniform_filter1d

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "audio/raw_2026_12_20.mp3"
OUT = ROOT / "out/vo_lab/mf2_full"
OUT.mkdir(parents=True, exist_ok=True)
SR = 48000


def load_cuts():
    src = (ROOT / "scripts/assemble_vo_v6.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if getattr(t, "id", "") == "CHAPTER_CUTS":
                    return ast.literal_eval(node.value)
    raise RuntimeError("CHAPTER_CUTS not found")


def analyze_metrics(label, x, sr=SR):
    peak_db = 20 * np.log10(np.max(np.abs(x)) + 1e-9)
    rms_db = 20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-9)
    clip_cnt = int(np.sum(np.abs(x) >= 0.99))
    fs = int(sr * 0.025)
    nf = len(x) // fs
    fr = np.sqrt(np.mean(x[: nf * fs].reshape(nf, fs) ** 2, axis=1) + 1e-12)
    fr_db = 20 * np.log10(fr)
    p10, p50, p90 = np.percentile(fr_db, [10, 50, 90])

    active = fr > np.percentile(fr, 65)
    nfft = 4096
    spec = np.zeros(nfft // 2 + 1, dtype=np.float64)
    cnt = 0
    win = np.hanning(nfft)
    for i in np.where(active)[0][::4]:
        seg = x[i * fs : i * fs + nfft]
        if len(seg) < nfft:
            continue
        spec += np.abs(np.fft.rfft(seg * win)) ** 2
        cnt += 1
    spec /= max(cnt, 1)
    freqs = np.fft.rfftfreq(nfft, 1 / sr)

    def bdb(f0, f1):
        m = (freqs >= f0) & (freqs < f1)
        return 10 * np.log10(np.mean(spec[m]) + 1e-15)

    ref = bdb(150, 450)
    print(
        f"[{label}] peak={peak_db:.2f}dB rms={rms_db:.2f}dB clip={clip_cnt} | "
        f"p10_noise={p10:.1f}dB p50={p50:.1f}dB p90={p90:.1f}dB (SNR~{p90 - p10:.1f}dB)"
    )
    print(
        f"   BANDS rel(150-450): 60-120={bdb(60,120)-ref:+.1f} | 350-800={bdb(350,800)-ref:+.1f} | "
        f"1k-2k={bdb(1000,2000)-ref:+.1f} | 2k-4k={bdb(2000,4000)-ref:+.1f} | "
        f"4k-8k={bdb(4000,8000)-ref:+.1f} | 8k-16k={bdb(8000,16000)-ref:+.1f}"
    )


def dynamic_deharsh_stft(x, sr=SR, f_lo=1600.0, f_hi=7500.0, max_cut_db=5.5, ratio=0.65, thresh_mult=1.36):
    nperseg = 2048
    noverlap = 1536
    freqs, _, Z = signal.stft(x, fs=sr, window="hann", nperseg=nperseg, noverlap=noverlap, boundary="zeros")
    mag = np.abs(Z).astype(np.float32)
    phase = np.angle(Z).astype(np.float32)

    env_f = median_filter(mag, size=(11, 1), mode="nearest")
    env_f = uniform_filter1d(env_f, size=3, axis=1)

    band_mask = (freqs >= f_lo) & (freqs <= f_hi)
    w_band = np.zeros(len(freqs), dtype=np.float32)
    w_band[band_mask] = 1.0
    idx = np.where(band_mask)[0]
    fe = min(8, len(idx) // 8)
    if fe > 0:
        w_band[idx[:fe]] = np.linspace(0.0, 1.0, fe, dtype=np.float32)
        w_band[idx[-fe:]] = np.linspace(1.0, 0.0, fe, dtype=np.float32)

    min_gain = 10.0 ** (-max_cut_db / 20.0)
    excess = mag / (env_f * thresh_mult + 1e-8)
    target = np.ones_like(mag, dtype=np.float32)
    over = excess > 1.0
    target[over] = np.clip(np.power(excess[over], -ratio), min_gain, 1.0)
    gain = 1.0 - (1.0 - target) * w_band[:, None]
    gain = np.clip(uniform_filter1d(gain, size=5, axis=1), min_gain, 1.0)

    _, y = signal.istft((mag * gain) * np.exp(1j * phase), fs=sr, window="hann", nperseg=nperseg, noverlap=noverlap, boundary=True)
    y = y[: len(x)].astype(np.float32)
    return np.pad(y, (0, max(0, len(x) - len(y))))


def velvety_pause_breath_tamer(x, sr=SR, dip_db=15.0):
    """Lowers dead-air hiss & sharp close-mic inhale gaps by ~15 dB smoothly."""
    hop = sr // 100
    nf = len(x) // hop
    rms = np.sqrt(np.mean(x[: nf * hop].reshape(nf, hop) ** 2, axis=1) + 1e-12)
    db = 20.0 * np.log10(rms)
    p20, p80 = np.percentile(db, [20, 80])
    # Anchor comfortably below quiet speech syllables so tails stay 100% intact
    thr_lo = max(p20 + 6.0, p80 - 30.0)
    thr_hi = thr_lo + 9.5
    open_f = np.clip((db - thr_lo) / max(thr_hi - thr_lo, 1.0), 0.0, 1.0)
    open_f = maximum_filter1d(open_f, size=18)
    open_f = uniform_filter1d(open_f, size=20)
    min_g = 10.0 ** (-dip_db / 20.0)
    g_frames = (min_g + (1.0 - min_g) * open_f).astype(np.float32)
    g = np.interp(np.arange(len(x), dtype=np.float32), np.arange(nf, dtype=np.float32) * hop, g_frames)
    return (x * g).astype(np.float32)


def run_mf2_chunked(in_wav, out_wav, chunk_s=60.0, xfade_s=2.5):
    """Runs ClearerVoice MossFormer2_SE_48K in 60s chunks with linear crossfade & float32 headroom (ZERO clipping!)."""
    torch.set_num_threads(4)
    from clearvoice import ClearVoice
    print("2) Loading MossFormer2_SE_48K (CPU, 4 threads)...")
    cv = ClearVoice(task="speech_enhancement", model_names=["MossFormer2_SE_48K"])

    x, sr = sf.read(str(in_wav), dtype="float32")
    assert sr == SR
    n_total = len(x)
    c_len = int(chunk_s * sr)
    xf = int(xfade_s * sr)
    step = c_len - xf
    out = np.zeros(n_total, dtype=np.float32)
    wsum = np.zeros(n_total, dtype=np.float32)
    tmp_in = OUT / "_chunk_in.wav"

    pos = 0
    ci = 0
    while pos < n_total:
        ci += 1
        end = min(n_total, pos + c_len)
        seg = x[pos:end]
        # Safe int16 scaling (~0.70 headroom) so ClearVoice internal IO never clips!
        seg_max = float(np.max(np.abs(seg))) + 1e-9
        seg_scaled = seg * min(1.0, 0.72 / seg_max)
        sf.write(str(tmp_in), seg_scaled, sr, subtype="PCM_16")
        tc = time.time()
        res = cv(input_path=str(tmp_in), online_write=False)
        y = np.asarray(res, dtype=np.float32).squeeze()
        # Restore exact natural chunk gain scaled safely below clipping
        if len(y) > len(seg):
            y = y[: len(seg)]
        elif len(y) < len(seg):
            y = np.pad(y, (0, len(seg) - len(y)))
        y_pk = float(np.max(np.abs(y))) + 1e-9
        if y_pk > 0.72:
            y *= 0.72 / y_pk
        # Match chunk RMS conservatively to input peak-safe envelope so chunks glue seamlessly
        in_rms = float(np.sqrt(np.mean(seg ** 2) + 1e-9))
        y_rms = float(np.sqrt(np.mean(y ** 2) + 1e-9))
        y *= np.clip((in_rms / y_rms) * 0.90, 0.55, 1.35)
        y_pk2 = float(np.max(np.abs(y))) + 1e-9
        if y_pk2 > 0.85:
            y *= 0.85 / y_pk2

        w = np.ones(len(seg), dtype=np.float32)
        if pos > 0:
            fi = min(xf, len(seg) // 3)
            w[:fi] = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        if end < n_total:
            fo = min(xf, len(seg) // 3)
            w[-fo:] = np.linspace(1.0, 0.0, fo, dtype=np.float32)

        out[pos:end] += y * w
        wsum[pos:end] += w
        print(f"   chunk {ci}: {pos/sr:5.1f}s -> {end/sr:5.1f}s ({time.time()-tc:.1f}s, pk={np.max(np.abs(y)):.2f})")
        if end >= n_total:
            break
        pos += step

    tmp_in.unlink(missing_ok=True)
    out /= np.maximum(wsum, 1e-6)
    sf.write(str(out_wav), out, sr, subtype="FLOAT")
    return out


def warm_radio_master(x_in, out_wav, target_i=-16.0):
    print("3) Applying STFT De-Harsh ('Soothe-lite') + Velvety Breath Tamer...")
    x = dynamic_deharsh_stft(x_in, SR, f_lo=1600.0, f_hi=7500.0, max_cut_db=5.5, ratio=0.65, thresh_mult=1.36)
    x = velvety_pause_breath_tamer(x, SR, dip_db=15.0)
    tmp_ds = OUT / "_tmp_ds.wav"
    sf.write(str(tmp_ds), x, SR, subtype="FLOAT")

    print("4) Warm Broadcast EQ + Dual-Stage Leveling + De-Esser...")
    af_chain = (
        "highpass=f=90:p=2,"
        "lowpass=f=15000:p=2,"
        "adeclick=w=55:o=75:t=2.4,"
        "equalizer=f=112:width_type=q:width=1.0:g=-2.0,"
        "equalizer=f=210:width_type=q:width=1.2:g=1.6,"
        "equalizer=f=340:width_type=q:width=1.5:g=-2.4,"
        "equalizer=f=1850:width_type=q:width=1.3:g=1.2,"
        "equalizer=f=3150:width_type=q:width=2.0:g=-1.6,"
        "equalizer=f=5200:width_type=q:width=1.3:g=1.2,"
        "treble=g=1.0:f=10500,"
        "deesser=i=0.38:m=0.50:f=0.56:s=o,"
        "acompressor=threshold=-22dB:ratio=2.6:attack=15:release=185:knee=6:makeup=2.2,"
        "dynaudnorm=f=220:g=17:p=0.90:m=4.0:s=14"
    )
    tmp_eq = OUT / "_tmp_eq.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_ds), "-af", af_chain, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_f32le", str(tmp_eq)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    tmp_ds.unlink(missing_ok=True)

    print("5) 2-Pass EBU R128 Broadcast Mastering (-16.0 LUFS, TP <= -1.5 dBTP, LRA=5.0)...")
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_eq), "-af", f"loudnorm=I={target_i}:TP=-1.5:LRA=5.0:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    txt = p1.stderr
    stats = json.loads(txt[txt.rfind("{") : txt.rfind("}") + 1])
    print("   Pass 1:", stats)
    af_ln = (
        f"loudnorm=I={target_i}:TP=-1.5:LRA=5.0:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_eq), "-af", af_ln, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    tmp_eq.unlink(missing_ok=True)


def splice_and_audit(full_wav, out_mp3):
    print("6) Splicing exact v6 CHAPTER_CUTS (351.41s, 100% synced!) & per-chapter loudness audit...")
    cuts_all = load_cuts()
    tmp = OUT / "segs"
    tmp.mkdir(exist_ok=True)
    lines = []
    idx = 0
    cursor = 0.0
    ch_ranges = []
    for ch_id, _, cuts in cuts_all:
        cs = cursor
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
                "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(wp)
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            lines.append(f"file '{wp}'")
            cursor += dur + pause_s
        ch_ranges.append((ch_id, cs, cursor))

    lp = tmp / "list.txt"
    lp.write_text("\n".join(lines) + "\n")
    edited_wav = OUT / "_edited.wav"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lp),
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(edited_wav)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Final tiny gentle safety normalize to guarantee edited splice hits exact -16.0 LUFS / -1.5 dBTP!
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(edited_wav), "-af", "loudnorm=I=-16.0:TP=-1.5:LRA=5.0:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    txt = p1.stderr
    stats = json.loads(txt[txt.rfind("{") : txt.rfind("}") + 1])
    print("   Edited VO Loudnorm Pass 1:", stats)
    af_ln = (
        f"loudnorm=I=-16.0:TP=-1.5:LRA=5.0:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    final_wav = OUT / "VO_Studio_AI_MossFormer2_Surabaya_1900an.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(edited_wav), "-af", af_ln,
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(final_wav)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run([
        "ffmpeg", "-y", "-i", str(final_wav),
        "-ar", str(SR), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "256k", str(out_mp3)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Audit consistency across all 9 chapters
    xf, _ = sf.read(str(final_wav), dtype="float32")
    analyze_metrics("FINAL_EDITED_VO_351S", xf)
    print("   PER-CHAPTER RMS CONSISTENCY:")
    for ch_id, s0, s1 in ch_ranges:
        seg = xf[int(s0 * SR) : int(s1 * SR)]
        rms_db = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9)
        pk_db = 20 * np.log10(np.max(np.abs(seg)) + 1e-9)
        print(f"     {ch_id:28s} {s0:6.2f}->{s1:6.2f}s  RMS={rms_db:6.2f} dB  PEAK={pk_db:6.2f} dB")

    # Clean up WAVs to keep artifact compact
    edited_wav.unlink(missing_ok=True)
    final_wav.unlink(missing_ok=True)


def main():
    t0 = time.time()
    pre_wav = OUT / "_raw_declipped.wav"
    print("1) Pre-declipping full raw_2026_12_20.mp3 (545.8s, -3.5 dB headroom + adeclip)...")
    af = "volume=-3.5dB,adeclip=w=55:o=85:a=10:t=4:m=a,highpass=f=76:p=2"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(RAW), "-af", af, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_f32le", str(pre_wav)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    xp, _ = sf.read(str(pre_wav), dtype="float32")
    analyze_metrics("RAW_DECLIPPED_FULL", xp)

    mf_wav = OUT / "_mf2_full.wav"
    ymf = run_mf2_chunked(pre_wav, mf_wav, chunk_s=60.0, xfade_s=2.5)
    pre_wav.unlink(missing_ok=True)
    analyze_metrics("MF2_CLEAN_FULL_ZERO_CLIP", ymf)

    full_master_wav = OUT / "_mf2_full_master.wav"
    warm_radio_master(ymf, full_master_wav, target_i=-16.0)
    mf_wav.unlink(missing_ok=True)

    # Save 2 quick A/B comparison samples
    for tag, ss, dur in [("sample_0_40_v2", 0, 40), ("sample_220_265_v2", 220, 45)]:
        subprocess.run([
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(dur), "-i", str(full_master_wav),
            "-c:a", "libmp3lame", "-b:a", "256k", str(OUT / f"mf2_{tag}.mp3")
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    out_mp3 = OUT / "VO_Studio_AI_MossFormer2_Surabaya_1900an.mp3"
    splice_and_audit(full_master_wav, out_mp3)
    full_master_wav.unlink(missing_ok=True)
    print(f"DONE FULL MF2 STUDIO VO in {time.time() - t0:.1f}s -> {out_mp3} ({out_mp3.stat().st_size//1024} KB)")


if __name__ == "__main__":
    main()
