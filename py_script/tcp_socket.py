#!/usr/bin/env python3
import socket
import json
import time
import re

HOST = "0.0.0.0"
PORT = 7007

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind((HOST, PORT))
print(f"Listening on UDP {HOST}:{PORT}")

def fmt_float(x, nd=2):
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return "NA"

def fmt_int(x):
    try:
        return str(int(round(float(x))))
    except Exception:
        return "NA"

_anchor_re = re.compile(r"^A(\d+)$", re.IGNORECASE)

def anchor_sort_key(aid: str):
    m = _anchor_re.match(aid.strip())
    if m:
        return (0, int(m.group(1)))
    return (1, aid)

while True:
    data, addr = sock.recvfrom(4096)
    s = data.decode("utf-8", errors="ignore").strip()
    ts = time.strftime("%H:%M:%S")

    try:
        obj = json.loads(s)
    except Exception:
        print(f"[{ts}] [RAW] {addr}: {s}")
        continue

    tag_id = obj.get("tag_id", "NA")
    anchors = obj.get("anchors", {}) or {}

    if not isinstance(anchors, dict) or not anchors:
        print(f"[{ts}] tag={tag_id} from {addr} (no anchors)")
        continue

    items = [(aid, v) for aid, v in anchors.items() if isinstance(v, dict)]
    items.sort(key=lambda x: anchor_sort_key(x[0]))

    # عنوان بسيط لكل باكِت
    print(f"\n[{ts}] tag={tag_id} from {addr}")

    # كل Anchor لحاله
    for aid, v in items:
        dist_cm  = v.get("distance")
        raw_cm   = v.get("raw")
        uwb_rssi = v.get("rssi")
        fp_rssi  = v.get("fp_rssi")
        wifi_rssi= v.get("esp_rssi")
        clk_off  = v.get("clock_offset")

        print(
            f"  {aid}: "
            f"dist={fmt_float(dist_cm,2)}cm "
            f"raw={fmt_float(raw_cm,2)}cm "
            f"UWB_rssi={fmt_float(uwb_rssi,2)}dBm "
            f"FP={fmt_float(fp_rssi,2)}dBm "
            f"WiFi_rssi={fmt_int(wifi_rssi)}dBm "
            f"clk={clk_off}"
        )
