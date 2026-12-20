#!/usr/bin/env python3
"""
Candidate B: Pre-Declip + VoiceFixer (mode=0, neural declipping + denoising + dereverb!)
Tests on the TWO key benchmark clips first (0-40s opening + 220-265s heaviest 6,248-clip window!)
and measures exact CPU RTF so we can evaluate true quality vs DeepFilterNet3 & MossFormer2!
"""
import subprocess
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vo_lab"))
import vo_enhance_dsp as dsp

RAW = ROOT / "audio/raw_2026_12_20.mp3"
OUT = ROOT / "out/vo_lab/vf"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    from voicefixer import VoiceFixer
    print("Loading VoiceFixer (CPU)...")
    vf = VoiceFixer()

    for tag, ss, dur in [("sample_0_40", 0, 40), ("sample_220_265", 220, 45)]:
        t0 = time.time()
        raw_seg = OUT / f"{tag}_raw.wav"
        dec_seg = OUT / f"{tag}_dec.wav"
        vf_wav = OUT / f"{tag}_vf_raw.wav"
        master_wav = OUT / f"{tag}_vf_master.wav"
        master_mp3 = OUT / f"vf_{tag}.mp3"

        subprocess.run([
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(dur), "-i", str(RAW),
            "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(raw_seg)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        dsp.pre_declip(raw_seg, dec_seg)
        # VoiceFixer expects 44.1kHz mono WAV
        dec44 = OUT / f"{tag}_dec44.wav"
        subprocess.run([
            "ffmpeg", "-y", "-i", str(dec_seg), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(dec44)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        print(f"Running VoiceFixer mode=0 on {tag} ({dur}s)...")
        vf.restore(input=str(dec44), output=str(vf_wav), cuda=False, mode=0)
        rtf = (time.time() - t0) / dur
        print(f"   VoiceFixer {tag} done in {time.time() - t0:.1f}s (RTF={rtf:.2f}x)")
        dsp.analyze_metrics(f"VF_RAW_{tag}", vf_wav)

        dsp.studio_polish_and_master(vf_wav, master_wav, out_mp3=master_mp3, target_i=-16.0)
        dsp.analyze_metrics(f"VF_MASTER_{tag}", master_wav)

        for p in (raw_seg, dec_seg, dec44, vf_wav, master_wav):
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
