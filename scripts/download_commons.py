#!/usr/bin/env python3
"""Download and verify all Wikimedia Commons archival assets for surabaya-1900-doc."""
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path("/root/surabaya-1900-doc")
UA = {"User-Agent": "Surabaya1900UAS/1.0 (https://github.com/Zehna; Universitas Padjadjaran UAS)"}

ASSETS = [
    # Maps
    ("assets/maps/soerabaja_1929.jpg", "Plattegrond_van_Soerabaja_-_uitgave_en_lithografie_H._van_Ingen_-_btv1b531728814.jpg", 3200),
    ("assets/maps/soerabaja_1880.jpg", "Kaart_van_de_Hoofdplaats_Soerabaja_en_omstreken_--_Top._Bur._v.d._Gen._Staf,_Batavia_-_KONB16-41175581_-_Prent_1_van_1.jpg", 2000),
    # Core archival photos (PDF verified)
    ("assets/photos/jembatan_merah.jpg", "COLLECTIE_TROPENMUSEUM_De_Roode_Brug_te_Soerabaja_TMnr_60041854.jpg", 0),
    ("assets/photos/kalimas_dermaga.jpg", "COLLECTIE_TROPENMUSEUM_Bedrijvigheid_op_de_kades_van_de_Kali_Mas_in_Soerabaja_TMnr_60005118.jpg", 0),
    ("assets/photos/kalimas_sungai.jpg", "COLLECTIE_TROPENMUSEUM_De_rivier_Kali_Mas_in_Soerabaja_Oost-Java._TMnr_60008003.jpg", 0),
    ("assets/photos/sluice_gubeng.jpg", "Sluice_Gubeng_-_Surabaya_-_Nederlandsch-Indisch_Publiciteitsbureau,_Batavia,_Soerabaja_-_KITLV_1404612.jpg", 2400),
    ("assets/photos/bandjirsluis_wonokromo.jpg", "COLLECTIE_TROPENMUSEUM_Bovenstrooms_aanzicht_van_de_bandjirsluis_Wonokromo_(met_schotbalkloods)_Soerabaja_Oost-Java_TMnr_10007868.jpg", 0),
    ("assets/photos/simpang_cbz.jpg", "COLLECTIE_TROPENMUSEUM_Luchtfoto_van_Soerabaja_met_sluisbruggen_en_omgeving_zicht_op_Simpang_en_rechts_boven_C.B.Z_TMnr_10007859.jpg", 0),
    ("assets/photos/rs_simpangweg.jpg", "COLLECTIE_TROPENMUSEUM_Het_militair_hospitaal_aan_de_Simpangweg_te_Soerabaja._TMnr_60007549.jpg", 0),
    ("assets/photos/gubeng_1947.jpg", "Goebeng-stuw_met_sluizencomplex_in_de_Kali_Soerabaja_(Brantas)_te_Soerabaja,_Bestanddeelnr_11128.jpg", 2400),
    ("assets/photos/trem_palmenlaan.jpg", "Collectie_NMvWereldculturen,_TM-60023433,_Foto,_'De_tram_van_Wonokromo_naar_Willemsplein_(en_terug)_op_de_Palmenlaan,_Soerabaja',_fotograaf_onbekend,_1929-1930.jpg", 0),
    ("assets/photos/viaduct_pasar_besar_1926.jpg", "COLLECTIE_TROPENMUSEUM_Het_viaduct_op_de_Pasar_Besar_in_Soerabaja_is_geopend_op_28_oktober_1926._Er_rijden_auto's_fietsers_en_een_geëlectrificeerde_tram_van_de_Oost-Java_Stoomtram_Maatschappij_onderdoor_TMnr_10007571.jpg", 0),
    ("assets/photos/willemskade.jpg", "COLLECTIE_TROPENMUSEUM_Kantoorgebouwen_op_de_Willemskade_langs_de_Kali_Mas_Soerabaja_TMnr_60043851.jpg", 0),
    ("assets/photos/darmo.jpg", "COLLECTIE_TROPENMUSEUM_Zusterhuis_Darmo_Soerabaja_TMnr_10014834.jpg", 0),
    # Textures, newspapers, engravings, overlays
    ("assets/textures/old_paper.jpg", "Old_Paper_texture.jpg", 2000),
    ("assets/textures/wrinkled_paper.jpg", "Wrinkled_Paper_Texture_Free_Creative_Commons_(6816216700).jpg", 2400),
    ("assets/textures/cloud_overlay.png", "Cloud_PNG_Image.png", 0),
    ("assets/textures/de_locomotief_1927.png", "Soeangkoepon_1927_in_De_Locomotief.png", 0),
    ("assets/textures/hand_engraving.jpg", "Typographic_Ornaments_-_Pointing_Hand.jpg", 0),
    ("assets/textures/steam_engine_engraving.jpg", "Steam_engine_-_Mr._Watt's_double_steam_engine_from_his_specification_of_1782_LCCN2006691752.jpg", 1800),
]

def resolve_commons(filename, max_width=0):
    params = {
        "action": "query",
        "format": "json",
        "titles": f"File:{filename}",
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
    }
    if max_width > 0:
        params["iiurlwidth"] = str(max_width)
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    data = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
    pages = data.get("query", {}).get("pages", {})
    for pid, p in pages.items():
        if pid == "-1" or "imageinfo" not in p:
            return None
        ii = p["imageinfo"][0]
        ext = ii.get("extmetadata") or {}
        dl_url = ii.get("thumburl") if (max_width > 0 and ii.get("thumburl")) else ii.get("url")
        return {
            "title": p.get("title"),
            "dl_url": dl_url,
            "orig_url": ii.get("url"),
            "width": ii.get("thumbwidth") or ii.get("width"),
            "height": ii.get("thumbheight") or ii.get("height"),
            "orig_w": ii.get("width"),
            "orig_h": ii.get("height"),
            "mime": ii.get("mime"),
            "license": (ext.get("LicenseShortName") or {}).get("value", "Unknown"),
            "artist": (ext.get("Artist") or {}).get("value", ""),
            "credit": (ext.get("Credit") or {}).get("value", ""),
        }
    return None

def download_file(url, dest):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return len(data)

manifest = []
ok = 0
fail = 0
for rel, fname, mw in ASSETS:
    dest = ROOT / rel
    try:
        info = resolve_commons(fname, mw)
        if not info:
            print(f"[MISS] {rel} <- {fname}")
            fail += 1
            continue
        if not dest.exists() or dest.stat().st_size < 1024:
            nbytes = download_file(info["dl_url"], dest)
        else:
            nbytes = dest.stat().st_size
        print(f"[OK] {rel} ({info['width']}x{info['height']}, {nbytes//1024} KB, {info['license']})")
        info["path"] = rel
        info["bytes"] = nbytes
        manifest.append(info)
        ok += 1
    except Exception as e:
        print(f"[ERR] {rel}: {e}")
        fail += 1

(ROOT / "assets" / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
print(f"\nDONE: {ok} OK, {fail} FAIL")
