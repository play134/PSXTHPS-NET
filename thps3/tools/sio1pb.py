#!/usr/bin/env python3
"""
sio1pb.py - PCSX-Redux SIO1 client (Protobuf mode) <-> plain serial byte stream over TCP.

PCSX-Redux's SIO1 *client* only speaks its Protobuf framing; its server mode would speak raw
bytes but listens on every network interface, so it is never used here. This adapter keeps
everything on this machine:

  pcsx-redux (SIO1 client) --> 127.0.0.1:LISTEN [sio1pb] --> 127.0.0.1:BRIDGE [netbridge --tcp-listen]

Wire format (pcsx-redux src/core/sio1.h / sio1.cc): each message is one length byte followed by
a protobuf SIOPayload { DataTransfer data_transfer = 1 { bytes data = 1 };
FlowControl flow_control = 2 { bool dxr = 1; bool xts = 2 } }. A message without data is a
flow-control update (peer DTR -> our DSR, peer RTS -> our CTS). The emulated console only
transmits while CTS is set, so the adapter asserts DTR+RTS towards the emulator once connected
(the far console's lines are not tunnelled; the link protocol does its own flow control).

Pacing: when the emulated SIO1 interrupt fires with more than 8 bytes queued, pcsx-redux
throws the whole receive queue away (SIO1::scheduledCallback, like a hardware FIFO overrun).
A real UART delivers one byte per ~87 us and the driver's ISR keeps up, but a TCP burst lands
at once; so bytes towards the emulator go out in chunks of --chunk bytes, --pace ms apart.

THPS 2 (credit mode, the default here): pacing by time still loses frames whenever the emulator
hitches and then takes a whole backlog in one poll. THPS2-NET's and THPS3-NET's drivers toggle DTR each time its
interrupt has drained the receive queue, and PCSX-Redux reports every SIO1 CTRL write to us; so
at most CREDIT (8) bytes are sent, in one write, and the next ones only after a DTR change. If
no change comes (an old image, a lost chunk) and the emulator has been running for REFILL since
our last byte, one more chunk goes (never during a host hitch, when the bytes are still queued).
--no-credit: the old timed pacing (THPS 1 images).

  python -I sio1pb.py --listen 6821 --bridge 6801
"""
import argparse, select, socket, sys, threading, time

HOST = "127.0.0.1"
DUMP = None
DUMP_TX = False                     # --dump-tx: the emulator's messages too (one per byte: slow)
MAXDATA = 1                         # one byte per message, like pcsx-redux itself
CHUNK = 2                           # bytes per burst towards the emulator (its queue holds 8)
PACE = 0.0005                       # seconds between bursts (about 4 KB/s)
CREDIT = 8                          # credit mode: bytes per DTR change (0 = timed pacing)
REFILL = 0.05                       # credit mode: emulator running this long with no DTR change


def varint(b, i):
    v = s = 0
    while True:
        c = b[i]; i += 1
        v |= (c & 0x7F) << s; s += 7
        if not c & 0x80:
            return v, i


def fields(b):
    """(field number, wire type, value) of a protobuf message (varint and length-delimited)."""
    i = 0
    while i < len(b):
        key, i = varint(b, i)
        fn, wt = key >> 3, key & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 2:
            n, i = varint(b, i)
            v = b[i:i + n]; i += n
        else:
            raise ValueError("wire type %d" % wt)
        yield fn, wt, v


def payload_flow(p):
    """(dtr, rts) of a flow-control SIOPayload (absent fields are false), or None."""
    for fn, wt, v in fields(p):
        if fn == 2 and wt == 2:
            f = {fn2: val for fn2, wt2, val in fields(v) if wt2 == 0}
            return bool(f.get(1)), bool(f.get(2))
    return None


def payload_data(p):
    """Data bytes of an SIOPayload, or None for a flow-control message."""
    for fn, wt, v in fields(p):
        if fn == 1 and wt == 2:
            for fn2, wt2, d in fields(v):
                if fn2 == 1 and wt2 == 2 and d:
                    return bytes(d)
    return None


def msg(p):
    assert len(p) < 256
    return bytes([len(p)]) + p


def data_msg(d):
    inner = b"\x0a" + bytes([len(d)]) + d
    return msg(b"\x0a" + bytes([len(inner)]) + inner)


FLOW_ON = msg(b"\x12\x04\x08\x01\x10\x01")      # flow_control { dxr: true, xts: true }


def feeder(emu, pend, cv, state):
    """Bridge -> emulator at a steady pace (own thread: time.sleep is high resolution)."""
    nxt = time.perf_counter()
    while not state["done"]:
        with cv:
            while not state["done"]:
                if pend and (not CREDIT or state["credit"]):
                    break
                if CREDIT and pend and state["live_t"] is not None \
                        and time.perf_counter() - state["live_t"] > REFILL:
                    state["credit"] = CREDIT          # no word from the driver: one more chunk
                    state["refills"] += 1
                    break
                cv.wait(REFILL / 2 if CREDIT else 0.5)
                nxt = time.perf_counter()
            if CREDIT:
                d = bytes(pend[:CREDIT]); del pend[:CREDIT]
                state["credit"], state["live_t"] = 0, None
            else:
                d = bytes(pend[:CHUNK]); del pend[:CHUNK]
        if not d:
            continue
        try:
            emu.sendall(b"".join(data_msg(d[i:i + MAXDATA]) for i in range(0, len(d), MAXDATA)))
        except OSError:
            state["done"] = True
            return
        if CREDIT:
            continue
        nxt += PACE
        dt = nxt - time.perf_counter()
        if dt > 0:
            time.sleep(dt)
        else:
            nxt = time.perf_counter()


def serve(emu, bridge, stats):
    emu.sendall(FLOW_ON)
    buf = bytearray()
    pend = bytearray()                  # bridge -> emulator, waiting for its turn
    cv = threading.Condition()
    state = {"done": False, "credit": CREDIT, "dtr": None, "live_t": None, "refills": 0}
    th = threading.Thread(target=feeder, args=(emu, pend, cv, state), daemon=True)
    th.start()
    try:
        while not state["done"]:
            r, _, _ = select.select([emu, bridge], [], [], 0.5)
            if emu in r:
                d = emu.recv(65536)
                if not d:
                    return "emulator closed"
                buf += d
                out = bytearray()
                while buf and len(buf) > buf[0]:
                    n = buf[0]
                    p = bytes(buf[1:1 + n]); del buf[:1 + n]
                    if DUMP and DUMP_TX:
                        DUMP.write("E> %s\n" % p.hex(" ")); DUMP.flush()
                    data = payload_data(p)
                    if CREDIT:
                        with cv:
                            if state["live_t"] is None:
                                state["live_t"] = time.perf_counter()
                            fl = payload_flow(p) if data is None else None
                            if fl is not None and state["dtr"] is not None and fl[0] != state["dtr"]:
                                state["credit"] = CREDIT        # the driver drained its queue
                                state["live_t"] = None
                                cv.notify()
                            if fl is not None:
                                state["dtr"] = fl[0]
                    if data is None:
                        stats["flow"] += 1
                    else:
                        out += data
                if out:
                    stats["tx"] += len(out)
                    bridge.sendall(out)
            if bridge in r:
                d = bridge.recv(65536)
                if not d:
                    return "bridge closed"
                stats["rx"] += len(d)
                if DUMP:
                    DUMP.write("B> %s\n" % d.hex(" "))
                with cv:
                    pend += d
                    if len(pend) > 1 << 20:
                        return "emulator not reading"
                    cv.notify()
        return "emulator write failed"
    finally:
        stats["refills"] = state["refills"]
        state["done"] = True
        with cv:
            cv.notify()


def main():
    global DUMP, CHUNK, PACE, CREDIT, DUMP_TX
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", type=int, required=True, help="port for the emulator (127.0.0.1)")
    ap.add_argument("--bridge", type=int, required=True, help="netbridge --tcp-listen port (127.0.0.1)")
    ap.add_argument("--dump", help="log every message to this file (debugging)")
    ap.add_argument("--chunk", type=int, default=CHUNK, help="bytes per burst to the emulator (<= 8)")
    ap.add_argument("--pace", type=float, default=PACE * 1000, help="ms between bursts")
    ap.add_argument("--dump-tx", action="store_true", help="--dump: the emulator's side too")
    ap.add_argument("--no-credit", action="store_true", help="timed pacing (THPS 1 images)")
    a = ap.parse_args()
    DUMP_TX = a.dump_tx
    if a.no_credit:
        CREDIT = 0
    CHUNK, PACE = max(1, min(8, a.chunk)), a.pace / 1000.0
    if a.dump:
        DUMP = open(a.dump, "w", buffering=1)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind((HOST, a.listen))
    srv.listen(1)
    print("sio1pb: waiting for the emulator on %s:%d" % (HOST, a.listen), flush=True)
    while True:
        emu, addr = srv.accept()
        if addr[0] != HOST:
            emu.close(); continue
        emu.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            bridge = socket.create_connection((HOST, a.bridge), timeout=10)
        except OSError as e:
            print("sio1pb: bridge %d: %s" % (a.bridge, e), flush=True)
            emu.close(); time.sleep(1); continue
        bridge.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        bridge.settimeout(None)
        stats = {"tx": 0, "rx": 0, "flow": 0, "refills": 0}
        print("sio1pb: emulator %s:%d <-> bridge %d" % (addr[0], addr[1], a.bridge), flush=True)
        try:
            why = serve(emu, bridge, stats)
        except (OSError, ValueError, IndexError) as e:
            why = str(e)
        print("sio1pb: session ended (%s) %s" % (why, stats), flush=True)
        emu.close(); bridge.close()


if __name__ == "__main__":
    sys.exit(main())
