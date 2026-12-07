#!/usr/bin/env python3
"""RTMP sink dummy — verifikasi FFmpeg beneran push RTMP."""
import socket, sys, time

HOST, PORT = "127.0.0.1", 1935
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind((HOST, PORT)); s.listen(1)
print(f"[sink] listening {HOST}:{PORT}", flush=True)
s.settimeout(20)
try:
    c, a = s.accept()
    print(f"[sink] KONEKSI dari {a}", flush=True)
    data = b""
    c.settimeout(5)
    try:
        while len(data) < 1537:
            chunk = c.recv(4096)
            if not chunk: break
            data += chunk
    except socket.timeout:
        pass
    print(f"[sink] TERIMA {len(data)} byte; C0={data[:1].hex()} ver={data[1:5].hex()}", flush=True)
    if len(data) >= 1:
        c.sendall(b"\x03" + data[1:1537] + data[1:1537])
        print("[sink] balas S0S1S2 OK", flush=True)
        # baca lanjutan (AMF connect) kalau ada
        try:
            more = c.recv(4096)
            print(f"[sink] lanjutan {len(more)} byte (AMF/RTMP payload)", flush=True)
        except Exception:
            pass
    time.sleep(6)
except socket.timeout:
    print("[sink] TIMEOUT — nol koneksi masuk", flush=True)
finally:
    s.close()
    print("[sink] selesai", flush=True)
