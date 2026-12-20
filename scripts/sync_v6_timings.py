#!/usr/bin/env python3
"""
Cleanly syncs all 9 chapter compositions + index.html + timeline/chapters.json
to the new denoised, retake-free VO v6 timestamps (timeline/chapters_v6.json),
and updates correction stamp wording where Benny's new recording fixed the slips!
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
v6 = json.loads((ROOT / "timeline/chapters_v6.json").read_text(encoding="utf-8"))
OLD_DURS = {
    "ch01a_hook_identitas": 25.00,
    "ch01b_pra1900_ruang": 44.35,
    "ch02_krisis_air_1903": 48.10,
    "ch03_kalimas_gemeente": 28.25,
    "ch04_wabah_tillema": 50.75,
    "ch05_ketabang_aturan": 39.50,
    "ch06a_kampongverbetering": 42.05,
    "ch06b_benturan_budaya": 34.50,
    "ch07_kesimpulan_kredit": 39.50,
}

# Replace timeline/chapters.json with exact v6 source of truth
(ROOT / "timeline/chapters.json").write_text(json.dumps(v6, indent=2, ensure_ascii=False))

# Rebuild index.html cleanly with exact cumulative start/duration
hosts = []
for idx, ch in enumerate(v6["chapters"]):
    track = 1 if idx % 2 == 0 else 2
    hosts.append(
        f'      <div id="{ch["id"]}" data-composition-id="{ch["id"]}" '
        f'data-composition-src="compositions/{ch["id"]}.html" '
        f'data-start="{ch["start"]}" data-duration="{ch["duration"]}" '
        f'data-track-index="{track}" data-track-kind="graphics" '
        f'data-width="1920" data-height="1080"></div>'
    )
total = v6["totalDuration"]
idx_html = f"""<!DOCTYPE html>
<html lang="id">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080, initial-scale=1.0" />
    <title>Jejak Krisis Ekologi Kota Surabaya Awal 1900-an</title>
    <link rel="stylesheet" href="assets/fonts/fonts.css" />
    <link rel="stylesheet" href="components/vox-museum.css" />
    <script src="assets/vendor/gsap.min.js"></script>
    <script src="components/vox-museum.js"></script>
    <style>
      html, body {{ width: 1920px; height: 1080px; margin: 0; padding: 0; overflow: hidden; background: #0c141b; }}
      #root {{ position: relative; width: 1920px; height: 1080px; overflow: hidden; background: #0c141b; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1920" data-height="1080" data-fps="30">
{chr(10).join(hosts)}

      <audio id="master-mix" src="audio/master_mix.m4a" data-start="0" data-duration="{total}" data-volume="1" data-track-index="3"></audio>
    </div>

    <script>
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
(ROOT / "index.html").write_text(idx_html, encoding="utf-8")

# Scale data-duration & exit timestamps cleanly inside each chapter HTML
for ch in v6["chapters"]:
    cid = ch["id"]
    p = ROOT / "compositions" / f"{cid}.html"
    txt = p.read_text(encoding="utf-8")
    old_d = OLD_DURS[cid]
    new_d = ch["duration"]
    ratio = new_d / old_d

    # Update root data-duration
    txt = re.sub(
        r'(<div id="root"[^>]*data-duration=")[0-9.]+(")',
        rf'\g<1>{new_d}\2',
        txt,
        count=1
    )

    # Scale clip data-start / data-duration (keep 0 as 0, keep fade-badge-auto at 2.6)
    def scale_val(val):
        return round(float(val) * ratio, 2)

    def scale_clip_attr(m):
        tag = m.group(0)
        # Do not alter root div (already updated)
        if 'id="root"' in tag:
            return tag
        def repl_start(sm):
            v = float(sm.group(2))
            return f'{sm.group(1)}{0 if v == 0 else scale_val(v)}{sm.group(3)}'
        def repl_dur(dm):
            v = float(dm.group(2))
            return f'{dm.group(1)}{scale_val(v)}{dm.group(3)}'
        tag = re.sub(r'(data-start=")([0-9.]+)(")', repl_start, tag)
        tag = re.sub(r'(data-duration=")([0-9.]+)(")', repl_dur, tag)
        return tag

    txt = re.sub(r'<div[^>]*data-(?:start|duration)="[0-9.]+"[^>]*>', scale_clip_attr, txt)
    txt = re.sub(r'<video[^>]*data-(?:start|duration)="[0-9.]+"[^>]*>', scale_clip_attr, txt)

    # Scale GSAP timestamps & caption s/e inside <script>...</script> only!
    parts = txt.split("<script>")
    if len(parts) == 2:
        sc = parts[1]
        # Scale caption { s: X, e: Y, html: ... }
        sc = re.sub(
            r'\{\s*s:\s*([0-9.]+),\s*e:\s*([0-9.]+),',
            lambda m: f'{{ s: {scale_val(m.group(1))}, e: {scale_val(m.group(2))},',
            sc
        )
        # Scale V.cutSlideOut(tl, "...", TIME, ...)
        sc = re.sub(
            r'(V\.cutSlideOut\(tl,\s*"[^"]+",\s*)([0-9.]+)(,)',
            lambda m: f'{m.group(1)}{scale_val(m.group(2))}{m.group(3)}',
            sc
        )
        # Scale V.hlSweep / collagePop / frameSwing / stampSlap / redBarReveal / drawStroke / cloudReveal position args
        for fn in ["hlSweep", "collagePop", "frameSwing", "stampSlap", "redBarReveal", "drawStroke"]:
            sc = re.sub(
                rf'(V\.{fn}\(tl,\s*"[^"]+",\s*)([0-9.]+)([,)])',
                lambda m: f'{m.group(1)}{scale_val(m.group(2))}{m.group(3)}',
                sc
            )
        # Scale V.countTo(tl, "...", a, b, AT, ...)
        sc = re.sub(
            r'(V\.countTo\(tl,\s*"[^"]+",\s*[0-9.]+,\s*[0-9.]+,\s*)([0-9.]+)([,)])',
            lambda m: f'{m.group(1)}{scale_val(m.group(2))}{m.group(3)}',
            sc
        )
        # Scale V.plateDrift(tl, "...", startAt, dur, ...)
        sc = re.sub(
            r'(V\.plateDrift\(tl,\s*"[^"]+",\s*)([0-9.]+)(,\s*)([0-9.]+)([,)])',
            lambda m: f'{m.group(1)}{scale_val(m.group(2))}{m.group(3)}{scale_val(m.group(4))}{m.group(5)}',
            sc
        )
        # Scale trailing position arg on tl.fromTo(...) / tl.to(...) except badge auto-fade line
        out_lines = []
        for ln in sc.splitlines():
            if "fade-badge-auto" in ln or '".chapter-badge"' in ln:
                out_lines.append(ln)
            else:
                ln = re.sub(r'(\}\s*,\s*)([0-9.]+)(\s*\);)', lambda m: f'{m.group(1)}{scale_val(m.group(2))}{m.group(3)}', ln)
                out_lines.append(ln)
        txt = parts[0] + "<script>" + "\n".join(out_lines)

    # Update wording where new 2026_12_20 VO fixed the old slips!
    if cid == "ch05_ketabang_aturan":
        txt = txt.replace("★ KOREKSI DATA LAYAR (LITERATUR SEJARAH)", "DATA ARSIP · KETABANG 1917")
        txt = txt.replace("Terdampak ±5.500 jiwa · Di audio sempat terucap 1.900 rumah (Ketabang, 1917)", "Terdampak ±5.500 jiwa · Stadsgemeente Soerabaja (1917)")
        txt = txt.replace(" (koreksi dari VO 1.900)", "")
    if cid == "ch06b_benturan_budaya":
        txt = txt.replace("★ KOREKSI TEKS LAYAR WAJIB", "SIMPULAN FAKTOR UTAMA · 1930–1931")
        txt = txt.replace("Di audio sempat terucap “terhadap rakyat” — maksud historis: aparat kolonial", "Benturan regulasi kolonial, ekonomi warga & kepercayaan publik")
        txt = txt.replace("UNIT MCK UMUM<br/>DIBANGUN HINGGA 1931", "UNIT MCK UMUM (1931)<br/><span style='font-size:12px;opacity:.75'>Catatan arsip (VO: 80 unit)</span>")

    p.write_text(txt, encoding="utf-8")
    print(f"[SYNC] {cid:28s}: {old_d:5.2f}s -> {new_d:5.2f}s (x{ratio:.4f})")

print("DONE syncing all 9 chapters & index.html!")
