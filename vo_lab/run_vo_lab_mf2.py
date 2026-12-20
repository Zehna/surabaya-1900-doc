#!/usr/bin/env python3
"""
Candidate C: Pre-Declip + Alibaba ClearerVoice MossFormer2_SE_48K (48kHz native!)
Runs on the TWO benchmark clips (0-40s opening + 220-265s heaviest 6,248-clip window!)
and measures exact CPU RTF, SNR, and spectral balance vs DeepFilterNet3 & VoiceFixer.
"""
import subprocess
import time
from pathlib import Path
import sys
import torch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vo_lab"))
import vo_enhance_dsp as dsp

RAW = ROOT / "audio/raw_2026_12_20.mp3"
OUT = ROOT / "out/vo_lab/mf2"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    torch.set_num_threads(4)
    from clearvoice import ClearVoice
    print("Loading ClearerVoice MossFormer2_SE_48K (CPU, 4 threads)...")
    cv = ClearVoice(task="speech_enhancement", model_names=["MossFormer2_SE_48K"])

    for tag, ss, dur in [("sample_0_40", 0, 40), ("sample_220_265", 220, 45)]:
        t0 = time.time()
        raw_seg = OUT / f"{tag}_raw.wav"
        dec_seg = OUT / f"{tag}_dec.wav"
        mf_wav = OUT / f"{tag}_mf2_raw.wav"
        master_wav = OUT / f"{tag}_mf2_master.wav"
        master_mp3 = OUT / f"mf2_{tag}.mp3"

        subprocess.run([
            "ffmpeg", "-y", "-ss", str(ss), "-t", str(dur), "-i", str(RAW),
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(raw_seg)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        dsp.pre_declip(raw_seg, dec_seg)

        print(f"Running MossFormer2_SE_48K on {tag} ({dur}s)...")
        dec_s16 = OUT / f"{tag}_dec16.wav"
        subprocess.run([
            "ffmpeg", "-y", "-i", str(dec_seg), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(dec_s16)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        out_wav_arr = cv(input_path=str(dec_s16), online_write=False)
        cv.write(out_wav_arr, output_path=str(mf_wav))
        rtf = (time.time() - t0) / dur
        print(f"   MossFormer2_SE_48K {tag} done in {time.time() - t0:.1f}s (RTF={rtf:.2f}x)")
        dsp.analyze_metrics(f"MF2_RAW_{tag}", mf_wav)

        dsp.studio_polish_and_master(mf_wav, master_wav, out_mp3=master_mp3, target_i=-16.0)
        dsp.analyze_metrics(f"MF2_MASTER_{tag}", master_wav)

        for p in (raw_seg, dec_seg, dec_s16, mf_wav, master_wav):
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
