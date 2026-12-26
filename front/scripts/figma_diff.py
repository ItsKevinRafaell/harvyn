#!/usr/bin/env python3
"""Diff Figma vs manifest — tunjukkan frame mana yang berubah di Figma.

Pemakaian:
  python3 scripts/figma_diff.py            # bandingkan Figma live vs figma-manifest/pages.json
  python3 --refresh                        # (default) tarik metadata Figma dulu, lalu diff

Butuh: akses MCP Figma (jalan dari ~/.hermes/hermes-agent) ATAU manifest fresh di /tmp/figma_manifest.json.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "figma-manifest" / "pages.json"
FILE_KEY = "fz1WcGm8yU6HAZG1qHfv7v"
FRAME_RE = re.compile(r'<frame id="([^"]+)" name="([^"]+)" x="(-?\d+)" y="(-?\d+)" width="(\d+)" height="(\d+)"')


def fetch_fresh_manifest() -> dict:
    """Tarik metadata Figma live via MCP, balikin {node: {name, section, w, h}}."""
    script = f"""
import sys, json
sys.path.insert(0, '.')
from tools.mcp.manager import register_mcp_servers
register_mcp_servers({{"figma": {{"url": "https://mcp.figma.com/mcp", "auth": "oauth", "enabled": True}}}})
from tools.mcp.handlers import _make_tool_handler
h = _make_tool_handler("figma", "get_metadata", 120)
out = h({{"fileKey": "{FILE_KEY}", "nodeId": "0:1"}})
d = json.loads(out)
xml = d["result"] if isinstance(d, dict) else str(d)
open("/tmp/figma_ui_page_fresh.txt", "w").write(xml)
"""
    r = subprocess.run(
        ["python3", "-c", script],
        cwd=Path.home() / ".hermes/hermes-agent",
        capture_output=True, text=True, timeout=180,
    )
    if r.returncode != 0:
        sys.exit(f"Gagal tarik metadata Figma: {r.stderr[-500:]}")
    xml = Path("/tmp/figma_ui_page_fresh.txt").read_text()
    live = {}
    section = None
    for line in xml.split("\n"):
        m = re.search(r'<section id="([^"]+)" name="([^"]+)"', line)
        if m:
            section = m.group(2).replace("&amp;", "&")
            continue
        m = FRAME_RE.search(line)
        if m and m.group(5) == "1440" and "hidden" not in line:
            nid, name, x, y, w, h = m.groups()
            live[nid] = {
                "name": name.replace("&amp;", "&"),
                "section": section,
                "x": int(x), "y": int(y),
                "w": int(w), "h": int(h),
            }
    return live


def main() -> None:
    known = json.loads(MANIFEST.read_text())
    live = fetch_fresh_manifest()

    by_node = {v["node"]: (k, v) for k, v in known.items()}
    changed, added, removed = [], [], []

    # Hanya bandingkan frame level-halaman (yang di-slice), bukan sub-frame di dalamnya.
    # Frame halaman punya lebar 1440 dan x/y di grid canvas; sub-frame kecil di-skip.
    page_nodes = {v["node"] for v in known.values()}

    for node, (name, entry) in by_node.items():
        if node not in live:
            removed.append(name)
            continue
        lv = live[node]
        if lv["name"] != entry["name"] or [lv["w"], lv["h"]] != entry["size"]:
            changed.append((name, entry["name"], entry["size"], [lv["w"], lv["h"]]))

    for node, lv in live.items():
        if node in page_nodes:
            continue
        # kandidat frame baru: level-halaman = yang jadi child langsung section
        # (sub-frame di dalam halaman punya parent frame 1440 — di metadata mereka
        #  muncul setelah frame halaman, jadi cukup filter yang bukan child-nya).
        # Deteksi: x/y = posisi di dalam parent → sub-frame punya x/y kecil relatif.
        # Level halaman selalu punya y = 48/1012/1052/1112/1200 & x = 48/1552/3056/1567/3141.
        if lv["w"] == 1440 and (lv.get("x"), lv.get("y")) in [(48,48),(1552,48),(3056,48),(1567,48),(3141,48),(48,1012),(48,1052),(48,1112),(48,1200),(1552,1012),(1552,1052),(1552,1112),(1552,1200)]:
            added.append((node, lv["name"], lv["section"]))

    print(f"Manifest: {len(known)} frame | Figma live: {len(live)} frame\n")
    if changed:
        print("BERUBAH (ukuran/nama beda):")
        for name, old, old_sz, new_sz in changed:
            print(f"  - {name}: {old_sz} -> {new_sz}")
    if added:
        print("\nBARU di Figma (belum ada di manifest):")
        for node, name, sec in added:
            print(f"  - {node}  {name}  [{sec}]")
    if removed:
        print("\nHILANG dari Figma:")
        for name in removed:
            print(f"  - {name}")
    if not (changed or added or removed):
        print("Semua sinkron — nggak ada yang perlu di-adjust.")


if __name__ == "__main__":
    main()
