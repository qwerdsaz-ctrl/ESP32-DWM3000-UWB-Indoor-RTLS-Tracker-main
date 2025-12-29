#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import socket
import json
import numpy as np

# ===================== CONFIG =====================
HOST = "0.0.0.0"
PORT = 7007

ROOM_W = 500
ROOM_H = 500
MARGIN = 15  # cm

ANCHOR_KEYS = ["A1", "A2", "A3", "A4"]

# Anchors (cm) — A1 تحت-يسار
anchor_positions = {
    "A1": (MARGIN,           MARGIN),
    "A2": (ROOM_W - MARGIN,  MARGIN),
    "A3": (MARGIN,           ROOM_H - MARGIN),
    "A4": (ROOM_W - MARGIN,  ROOM_H - MARGIN),
}

DIST_FIELD = "distance"   # أو "raw"
DIST_SCALE = 1.0          # cm
MIN_DIST_CM = 5.0
MAX_DIST_CM = 3000.0

PRINT_HEADER_EVERY = 30   # كل كم سطر يعيد طباعة الهيدر
# ================================================

def valid_distance(d: float) -> bool:
    return (d is not None) and (MIN_DIST_CM <= d <= MAX_DIST_CM)

def trilateration_linear(distances: dict) -> tuple:
    """
    Linear least squares using >=3 anchors.
    distances: {"A1": d_cm, ...}
    returns (x_cm, y_cm) or (None, None)
    """
    ids = [k for k in ANCHOR_KEYS if k in distances and k in anchor_positions]
    if len(ids) < 3:
        return None, None

    ref = ids[0]
    x1, y1 = anchor_positions[ref]
    r1 = distances[ref]

    A = []
    b = []
    for aid in ids[1:]:
        xi, yi = anchor_positions[aid]
        ri = distances[aid]
        A.append([2*(xi-x1), 2*(yi-y1)])
        b.append((r1**2 - ri**2) - (x1**2 + y1**2) + (xi**2 + yi**2))

    A = np.array(A, dtype=float)
    b = np.array(b, dtype=float)

    try:
        sol, *_ = np.linalg.lstsq(A, b, rcond=None)
        return float(sol[0]), float(sol[1])
    except Exception:
        return None, None

def parse_line(line: str):
    """
    يرجّع:
      distances: dict A1..A4
      rssi: dict A1..A4
    """
    j = json.loads(line)
    anchors = j.get("anchors", {})
    if not isinstance(anchors, dict):
        return {}, {}

    d_out = {}
    r_out = {}

    for k in ANCHOR_KEYS:
        info = anchors.get(k, None)
        if not isinstance(info, dict):
            continue

        v = info.get(DIST_FIELD, None)
        if v is not None:
            try:
                d = float(v) * DIST_SCALE
                if valid_distance(d):
                    d_out[k] = d
            except Exception:
                pass

        rv = info.get("rssi", None)
        if rv is not None:
            try:
                r_out[k] = float(rv)
            except Exception:
                pass

    return d_out, r_out

def print_header():
    cols = [
        "X_cm", "Y_cm",
        "D1", "RSSI1", "D2", "RSSI2", "D3", "RSSI3", "D4", "RSSI4"
    ]
    print("\n" + (" | ".join(f"{c:>8}" for c in cols)))
    print("-" * (11 * len(cols)))

def fmt(v, width=8, nd=1):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return " " * (width-3) + "NA "
    if isinstance(v, float):
        s = f"{v:.{nd}f}"
    else:
        s = str(v)
    return f"{s:>{width}}"

def main():
    print(f"[TCP] Listening on {HOST}:{PORT}")
    print("[INFO] Data format: one JSON per line ending with \\n")
    print_header()

    buffer = ""
    line_count = 0

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen()

        while True:
            conn, addr = s.accept()
            print(f"\n[CONNECTED] {addr}")
            buffer = ""
            with conn:
                conn.settimeout(1.0)
                while True:
                    try:
                        data = conn.recv(4096)
                        if not data:
                            break
                        buffer += data.decode("utf-8", errors="ignore")

                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            line = line.strip()
                            if not line:
                                continue

                            try:
                                d, r = parse_line(line)
                                x, y = trilateration_linear(d)

                                # جهّز الأعمدة بنفس ترتيب A1..A4
                                out = [
                                    fmt(x, nd=1), fmt(y, nd=1),
                                    fmt(d.get("A1", np.nan), nd=1), fmt(r.get("A1", np.nan), nd=1),
                                    fmt(d.get("A2", np.nan), nd=1), fmt(r.get("A2", np.nan), nd=1),
                                    fmt(d.get("A3", np.nan), nd=1), fmt(r.get("A3", np.nan), nd=1),
                                    fmt(d.get("A4", np.nan), nd=1), fmt(r.get("A4", np.nan), nd=1),
                                ]

                                print(" | ".join(out))
                                line_count += 1
                                if line_count % PRINT_HEADER_EVERY == 0:
                                    print_header()

                            except Exception:
                                # تجاهل أي سطر خربان
                                continue

                    except socket.timeout:
                        continue
                    except (ConnectionResetError, OSError):
                        break

            print("[DISCONNECTED] client left")

if __name__ == "__main__":
    main()
