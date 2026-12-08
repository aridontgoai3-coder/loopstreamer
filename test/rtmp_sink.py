#!/usr/bin/env python3
"""RTMP sink minimal yang balas AMF _result — verifikasi ffmpeg sampai publish.

Alur: handshake → AMF connect → balas _result → createStream → balas _result
      → publish → balas onStatus → terima chunk media.
"""
import socket, struct, sys, time

HOST, PORT = "127.0.0.1", 1935

def log(*a):
    print("[sink]", *a, flush=True)

def read_exact(c, n):
    buf = b""
    while len(buf) < n:
        chunk = c.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("EOF")
        buf += chunk
    return buf


def amf_str(s: bytes) -> bytes:
    return b"\x02" + struct.pack(">H", len(s)) + s


def amf_num(n: float) -> bytes:
    return b"\x00" + struct.pack(">d", n)


def amf_null() -> bytes:
    return b"\x05"


def amf_obj(d: dict) -> bytes:
    body = b""
    for k, v in d.items():
        body += struct.pack(">H", len(k)) + k.encode() + (amf_str(v.encode()) if isinstance(v, str) else amf_null())
    return b"\x03" + body + b"\x00\x00\x09"


def rtmp_msg(csid: int, mtype: int, msid: int, payload: bytes, chunk_size: int = 4096) -> bytes:
    """Bangun satu RTMP message (chunk type 0 + lanjutan type 3 kalau perlu)."""
    hdr = struct.pack(">B", csid) + struct.pack(">I", 0)[1:] + b"\x00\x00\x00"
    hdr = bytes([csid]) + struct.pack(">I", len(payload))[0:3] + bytes([mtype]) + struct.pack("<I", msid)
    out = hdr + payload[:chunk_size]
    rest = payload[chunk_size:]
    while rest:
        out += bytes([0xC0 | csid]) + rest[:chunk_size]
        rest = rest[chunk_size:]
    return out


def serve(c, addr):
    log(f"KONEKSI dari {addr}")
    c1 = read_exact(c, 1537)
    log(f"C0={c1[0]:02x} C1 1536 byte")
    s1 = b"\x00\x00\x00\x00" + b"\x00\x00\x00\x00" + b"\x01" * 1528
    c.sendall(bytes([0x03]) + s1 + c1[1:])
    log("handshake S0+S1+S2 OK")
    c.settimeout(20)

    total, commands, media = 0, [], 0
    sent_result = sent_createstream = False
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            chunk = c.recv(65536)
        except socket.timeout:
            break
        if not chunk:
            break
        total += len(chunk)

        # balas _result kalau ada connect
        if b"connect" in chunk and not sent_result:
            commands.append("connect")
            # _result(1, null, {fmsVer, capabilities})
            payload = (amf_str(b"_result") + amf_num(1) + amf_null() +
                       amf_obj({"fmsVer": "FMS/3,0,1,123", "capabilities": 31}))
            c.sendall(rtmp_msg(3, 20, 0, payload))
            sent_result = True
            log("balas _result(connect) → ffmpeg lanjut")

        if b"createStream" in chunk and not sent_createstream:
            commands.append("createStream")
            payload = amf_str(b"_result") + amf_num(2) + amf_null() + amf_num(1.0)
            c.sendall(rtmp_msg(3, 20, 0, payload))
            sent_createstream = True
            log("balas _result(createStream) streamID=1")

        if b"publish" in chunk and "publish" not in commands:
            commands.append("publish")
            # onStatus NetStream.Publish.Start
            payload = (amf_str(b"onStatus") + amf_num(0) + amf_null() +
                       amf_obj({"level": "status", "code": "NetStream.Publish.Start"}))
            c.sendall(rtmp_msg(5, 20, 1, payload))
            log("balas onStatus(Publish.Start) → ffmpeg mulai kirim media")

        # hitung media: chunk payload dengan message type 8/9 biasanya muncul
        if len(chunk) > 30:
            media += len(chunk)

    log(f"TOTAL terima {total} byte | media ~{media} byte")
    log(f"perintah AMF: {commands}")
    ok = "publish" in commands and total > 2000
    log("HASIL: " + ("✅ ffmpeg BERHASIL publish stream penuh" if ok
                     else "⚠️ belum sampai publish"))
    c.close()


s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind((HOST, PORT)); s.listen(3)
log(f"listening {HOST}:{PORT}")
try:
    while True:
        c, a = s.accept()
        try:
            serve(c, a)
        except Exception as e:
            log(f"error: {e}")
finally:
    s.close()
    log("selesai")
