#!/usr/bin/env python3
"""
Studio Post-AI Mastering DSP for Natural, Non-Raspy, Crystal-Clear Indonesian VO.
Includes:
  1. Open-source 'Soothe-lite' Dynamic Spectral Resonance Suppressor (tames throat rasp
     / clipping harshness around 1.8-6.8 kHz ONLY when narrow spikes poke above the envelope,
     preserving natural consonant intelligibility!)
  2. Gentle Breath & Pause Noise Tamer (smooth -10 dB floor dip in silence gaps without harsh gating)
  3. Measured-target EQ (removes 60-125 Hz proximity boom + 330 Hz mud; gently restores
     1.9 kHz vowel clarity + 4.6 kHz consonant definition + 10.5 kHz studio condenser air)
  4. Dual-stage transparent leveling (gentle opto comp + soft dynaudnorm) + 2-pass -16.0 LUFS
  5. Objective diagnostic printer (peak, RMS, clip count, p10 noise floor, SNR, spectral bands)
"""
import json
import subprocess
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.ndimage import median_filter, uniform_filter1d
import soundfile as sf

SR = 48000


def analyze_metrics(label, wav_path):
    x, sr = sf.read(str(wav_path), dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    peak_db = 20 * np.log10(np.max(np.abs(x)) + 1e-9)
    rms_db = 20 * np.log10(np.sqrt(np.mean(x * x)) + 1e-9)
    clip_cnt = int(np.sum(np.abs(x) >= 0.99))

    fs = int(sr * 0.025)
    nf = len(x) // fs
    fr = np.sqrt(np.mean(x[: nf * fs].reshape(nf, fs) ** 2, axis=1) + 1e-12)
    fr_db = 20 * np.log10(fr)
    p10, p50, p90 = np.percentile(fr_db, [10, 50, 90])

    # Active speech frame spectrum
    active = fr > np.percentile(fr, 65)
    nfft = 4096
    spec = np.zeros(nfft // 2 + 1, dtype=np.float64)
    cnt = 0
    win = np.hanning(nfft)
    for i in np.where(active)[0][::3]:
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


def dynamic_deharsh_stft(x, sr=SR, f_lo=1700.0, f_hi=7200.0, max_cut_db=5.0, ratio=0.62, thresh_mult=1.42):
    """
    Adaptive Spectral Resonance Suppressor ('Soothe-lite'):
    Only attenuates sharp narrowband harsh/raspy spikes in 1.7-7.2 kHz that stick out
    significantly above the smoothed local spectral envelope, preserving smooth consonant clarity.
    """
    nperseg = 2048
    noverlap = 1536
    freqs, _, Z = signal.stft(x, fs=sr, window="hann", nperseg=nperseg, noverlap=noverlap, boundary="zeros")
    mag = np.abs(Z).astype(np.float32)
    phase = np.angle(Z).astype(np.float32)

    # Frequency-smoothed spectral envelope (median across frequency bins removes sharp peaks)
    env_f = median_filter(mag, size=(11, 1), mode="nearest")
    # Mild temporal smoothing avoids pumping
    env_f = uniform_filter1d(env_f, size=3, axis=1)

    band_mask = (freqs >= f_lo) & (freqs <= f_hi)
    # Feather band edges smoothly
    w_band = np.zeros(len(freqs), dtype=np.float32)
    w_band[band_mask] = 1.0
    fe = min(6, np.sum(band_mask) // 8)
    idx = np.where(band_mask)[0]
    if fe > 0:
        w_band[idx[:fe]] = np.linspace(0.0, 1.0, fe, dtype=np.float32)
        w_band[idx[-fe:]] = np.linspace(1.0, 0.0, fe, dtype=np.float32)

    gain = np.ones_like(mag, dtype=np.float32)
    eps = 1e-8
    min_gain = 10.0 ** (-max_cut_db / 20.0)
    excess = mag / (env_f * thresh_mult + eps)
    over = excess > 1.0
    target = np.ones_like(mag, dtype=np.float32)
    target[over] = np.clip(np.power(excess[over], -ratio), min_gain, 1.0)
    # Apply only inside 1.7-7.2 kHz weighted band
    gain = 1.0 - (1.0 - target) * w_band[:, None]
    # Smooth gain over time so zero watery/phasiness
    gain = uniform_filter1d(gain, size=5, axis=1)
    gain = np.clip(gain, min_gain, 1.0)

    Z_out = (mag * gain) * np.exp(1j * phase)
    _, y = signal.istft(Z_out, fs=sr, window="hann", nperseg=nperseg, noverlap=noverlap, boundary=True)
    y = y[: len(x)].astype(np.float32)
    if len(y) < len(x):
        y = np.pad(y, (0, len(x) - len(y)))
    return y


def gentle_pause_tamer(x, sr=SR, dip_db=10.5):
    """Smoothly lowers pure noise/breath pauses by ~10.5 dB with soft 180-240ms envelopes."""
    hop = sr // 100  # 10ms
    nf = len(x) // hop
    frames = x[: nf * hop].reshape(nf, hop)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    db = 20.0 * np.log10(rms)
    # Speech threshold adaptively anchored between p25 and p70
    p15, p75 = np.percentile(db, [15, 75])
    thr_lo = min(p15 + 4.5, p75 - 24.0)
    thr_hi = thr_lo + 9.0
    open_f = np.clip((db - thr_lo) / max(thr_hi - thr_lo, 1.0), 0.0, 1.0)
    # Hold open slightly around syllables so tails NEVER clip!
    from scipy.ndimage import maximum_filter1d
    open_f = maximum_filter1d(open_f, size=16)
    open_f = uniform_filter1d(open_f, size=18)
    min_g = 10.0 ** (-dip_db / 20.0)
    g_frames = (min_g + (1.0 - min_g) * open_f).astype(np.float32)
    g = np.interp(np.arange(len(x), dtype=np.float32), np.arange(nf, dtype=np.float32) * hop, g_frames)
    return (x * g).astype(np.float32)


def pre_declip(in_path, out_wav):
    """Step 0: Repair clipped 0.0 dBFS waveforms BEFORE any AI network sees them!"""
    # -3.0 dB headroom gives adeclip safe room to reconstruct sheared peaks
    af = "volume=-3.0dB,adeclip=w=55:o=85:a=10:t=4:m=a,highpass=f=70:p=2"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(in_path), "-af", af, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_f32le", str(out_wav)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )


def studio_polish_and_master(in_wav, out_wav, out_mp3=None, target_i=-16.0):
    """Steps 2-5: De-harsh (STFT), Pause Tamer, Studio Clarity EQ, Dual Leveling, 2-Pass -16 LUFS."""
    x, sr = sf.read(str(in_wav), dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        tmp_r = Path(str(in_wav) + ".r48.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(in_wav), "-ar", str(SR), "-ac", "1", "-c:a", "pcm_f32le", str(tmp_r)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        x, sr = sf.read(str(tmp_r), dtype="float32")
        tmp_r.unlink(missing_ok=True)

    # Dynamic resonance suppressor tames harsh/raspy ("serak") spikes while keeping consonants bright!
    x = dynamic_deharsh_stft(x, sr=SR, f_lo=1700.0, f_hi=7200.0, max_cut_db=5.0, ratio=0.60, thresh_mult=1.40)
    # Soft pause/breath tamer lowers dead-air hiss naturally
    x = gentle_pause_tamer(x, sr=SR, dip_db=10.5)

    tmp_ds = Path(str(out_wav) + ".ds.wav")
    sf.write(str(tmp_ds), x, SR, subtype="FLOAT")

    # Measured studio EQ + opto leveling + gentle soft de-esser + subtle dynaudnorm
    af_chain = (
        "highpass=f=90:p=2,"
        "lowpass=f=15500:p=2,"
        "adeclick=w=55:o=75:t=2.5,"
        "equalizer=f=108:width_type=q:width=1.0:g=-2.2,"
        "equalizer=f=220:width_type=q:width=1.3:g=0.8,"
        "equalizer=f=335:width_type=q:width=1.6:g=-2.4,"
        "equalizer=f=1900:width_type=q:width=1.3:g=1.4,"
        "equalizer=f=3150:width_type=q:width=2.0:g=-1.2,"
        "equalizer=f=4800:width_type=q:width=1.2:g=2.2,"
        "treble=g=1.5:f=10500,"
        "deesser=i=0.32:m=0.45:f=0.58:s=o,"
        "acompressor=threshold=-22dB:ratio=2.4:attack=16:release=195:knee=6:makeup=2.2,"
        "dynaudnorm=f=220:g=15:p=0.90:m=4.0:s=14"
    )
    tmp_eq = Path(str(out_wav) + ".eq.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_ds), "-af", af_chain, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_f32le", str(tmp_eq)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    tmp_ds.unlink(missing_ok=True)

    # 2-pass broadcast EBU R128 mastering (-16.0 LUFS, TP <= -1.5 dBTP, natural LRA=5.5)
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_eq), "-af", f"loudnorm=I={target_i}:TP=-1.5:LRA=5.5:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    txt = p1.stderr
    stats = json.loads(txt[txt.rfind("{") : txt.rfind("}") + 1])
    af_ln = (
        f"loudnorm=I={target_i}:TP=-1.5:LRA=5.5:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_eq), "-af", af_ln, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    tmp_eq.unlink(missing_ok=True)

    if out_mp3 is not None:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(out_wav), "-ar", str(SR), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "256k", str(out_mp3)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
    print(f"   Loudnorm Pass1 -> I={stats['input_i']} TP={stats['input_tp']} LRA={stats['input_lra']}")
    return stats
