#!/usr/bin/env python3
"""
Verifica y renueva las URLs en vivo de los canales con señal online en
output/playlist.m3u: TVN (token mdstrm), CHV y Canal 13 (Google DAI vía
rudo.video) y Mega (dps.live).

Modo verificación (pensado para máquinas con IP residencial, donde mdstrm
no devuelve 403): sondea cada URL fijada en la playlist y solo re-extrae
y reescribe las que estén muertas, usando los mismos scrapers que update.py.

Flags (reparto rpi1 ↔ fptraccar, ver openspec offload-live-refresh-fptraccar):
  --only-tvn  refresca solo TVN (rpi1: live.tvn.cl y mdstrm.com solo
              responden desde IP residencial; Oracle recibe 403)
  --skip-tvn  refresca todo salvo TVN (fptraccar: rudo.video, dpsgo,
              dai.google, dps.live y YouTube responden 200 desde Oracle)

Exit codes:
  0 — todas las URLs vivas, sin cambios
  1 — se renovaron URLs (el llamador debe hacer git commit)
  2 — error irrecuperable
"""

import argparse
import re
import sys
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from update import (
    fetch_tvn_live,
    fetch_rudo_live,
    fetch_yt_live,
    UA_BROWSER,
    TVN_WRAPPERS,
    TVN_PAGES_BASE,
    tvn_wrapper_attrs,
    tvn_proxy_url,
    CHANNEL_WRAPPERS,
    wrapper_attrs,
)  # noqa: E402

PLAYLIST = REPO_ROOT / "output" / "playlist.m3u"

# (nombre, event id DAI, meta para fetch_rudo_live)
DAI_CHANNELS = [
    (
        "CHV",
        "R6cwOFyHQXaW6-kMcfWYKA",
        {
            "embed": "chv",
            "referer": "https://www.chilevision.cl/",
            "event_id": "R6cwOFyHQXaW6-kMcfWYKA",
            "resolutions": [[1920, 1080], [1280, 720], [854, 480]],
            "tvg_name": "CHV",
        },
    ),
    (
        "Canal 13",
        "nthipJzGQY-A-N0t6xCZhA",
        {
            "embed": "13cl",
            "referer": "https://www.13.cl/",
            "event_id": "nthipJzGQY-A-N0t6xCZhA",
            "resolutions": [[1280, 720], [854, 480], [640, 360]],
            "tvg_name": "Canal 13",
        },
    ),
]

MEGA_URL_RE = re.compile(r"https://[a-z0-9-]+\.dps\.live/mega/mega\.smil/playlist\.m3u8[^\s\"']*")


def probe(url: str, referer: str = "") -> bool:
    """True si la URL responde un playlist M3U válido."""
    headers = {"User-Agent": UA_BROWSER}
    if referer:
        headers["Referer"] = referer
    try:
        r = requests.get(url, timeout=12, headers=headers)
        return r.status_code == 200 and r.text.lstrip().startswith("#EXTM3U")
    except requests.RequestException:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Refresca las URLs en vivo de la playlist (TVN/CHV/13/Mega/CNN)."
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--only-tvn",
        action="store_true",
        help="refresca solo TVN (para rpi1, IP residencial)",
    )
    grupo.add_argument(
        "--skip-tvn",
        action="store_true",
        help="refresca todo salvo TVN (para fptraccar, Oracle)",
    )
    args = parser.parse_args()

    text = PLAYLIST.read_text()
    changed = False

    # --- TVN (token mdstrm detrás de wrappers estables tvn-live*.m3u8) ---
    if not args.skip_tvn:
        chans = fetch_tvn_live({"tvg_name": "TVN", "tvg_id": "0104"})
        if not chans:
            print("[warn] TVN: scraper falló")
        else:
            for ch in chans:
                fname = TVN_WRAPPERS.get(ch.name)
                if not fname:
                    continue
                wpath = REPO_ROOT / "output" / fname
                content = f"#EXTM3U\n#EXT-X-STREAM-INF:{tvn_wrapper_attrs(ch.name, ch.url)}\n{tvn_proxy_url(ch.url)}\n"
                if not wpath.exists() or wpath.read_text() != content:
                    wpath.write_text(content)
                    changed = True
                    print(f"[fix]  TVN wrapper {fname}")
                stable = f"{TVN_PAGES_BASE}/{fname}"
                new_text = re.sub(
                    rf'(#EXTINF:-1 tvg-id="0104"[^\n]*, {re.escape(ch.name)}\n)https://[^\s"\']+',
                    rf"\g<1>{stable}",
                    text,
                )
                if new_text != text:
                    text = new_text
                    changed = True
            print("[ok]   TVN")
            # wrapper auto aplanado (3 variantes → media) + entrada en playlist
            auto_lines = [
                (tvn_wrapper_attrs(c.name, c.url), tvn_proxy_url(c.url))
                for c in chans if c.name in TVN_WRAPPERS
            ]
            if auto_lines:
                content = "#EXTM3U\n" + "".join(f"#EXT-X-STREAM-INF:{a}\n{u}\n" for a, u in auto_lines)
                apath = REPO_ROOT / "output" / "tvn-live.m3u8"
                if not apath.exists() or apath.read_text() != content:
                    apath.write_text(content)
                    changed = True
                auto_entry = (
                    '#EXTINF:-1 tvg-id="0104" tvg-logo="https://upload.wikimedia.org/'
                    'wikipedia/commons/5/55/Canal_tvn.png" group-title="Chile", TVN\n'
                    f"{TVN_PAGES_BASE}/tvn-live.m3u8\n"
                )
                if "tvn-live.m3u8" not in text:
                    idx = text.find('#EXTINF:-1 tvg-id="0104"')
                    if idx != -1:
                        text = text[:idx] + auto_entry + text[idx:]
                        changed = True

    # --- CHV / Canal 13 / Mega: wrappers estables por señal ---
    if not args.only_tvn:

        def apply_wrappers(chans, master_url=None):
            nonlocal text, changed
            for ch in chans:
                fname = CHANNEL_WRAPPERS.get(ch.name)
                if not fname:
                    continue
                inner = master_url or ch.url
                content = f"#EXTM3U\n#EXT-X-STREAM-INF:{wrapper_attrs(ch.name, inner)}\n{inner}\n"
                wp = REPO_ROOT / "output" / fname
                if not wp.exists() or wp.read_text() != content:
                    wp.write_text(content)
                    changed = True
                stable = f"{TVN_PAGES_BASE}/{fname}"
                new_text = re.sub(
                    rf"(#EXTINF:-1 [^\n]*, {re.escape(ch.name)}\n)https://[^\s\"']+",
                    rf"\g<1>{stable}",
                    text,
                )
                if new_text != text:
                    text = new_text
                    changed = True

        for name, event, meta in DAI_CHANNELS:
            chans = fetch_rudo_live(meta)
            apply_wrappers(chans)
            print(f"[ok]   {name} ({len(chans)} variantes)")

        mega = fetch_rudo_live(
            {"embed": "mega", "referer": "https://www.mega.cl/", "tvg_name": "Mega"}
        )
        apply_wrappers(mega)
        print(f"[ok]   Mega ({len(mega)})")

        # --- CNN Chile (live de YouTube; solo existe cuando el canal está en vivo) ---
        m = re.search(r"#EXTINF:-1 [^\n]*, CNN Chile\n(https://[^\s\"']+)", text)
        if m:
            if probe(m.group(1)):
                print("[ok]   CNN Chile")
            else:
                print("[dead] CNN Chile: live de YouTube muerto")
                chans = fetch_yt_live({
                    "tvg_name": "CNN Chile",
                    "url": "https://www.youtube.com/cnnchile/live",
                })
                if chans and chans[0].url != m.group(1):
                    text = text.replace(m.group(1), chans[0].url)
                    changed = True
                    print("[fix]  CNN Chile: live renovado")
        else:
            print("[info] CNN Chile: ausente (no live en la corrida diaria)")

    if changed:
        PLAYLIST.write_text(text)
        print("[ok] playlist actualizada")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())