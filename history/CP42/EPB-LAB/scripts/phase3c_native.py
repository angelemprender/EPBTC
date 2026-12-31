"""Native observation helpers for the private 3C acceptance harness only."""
import json
import socket
import struct
import time

MAX = 128 * 1024

def _read_exact(sock, count):
    data = bytearray()
    while len(data) < count:
        chunk = sock.recv(count - len(data))
        if not chunk:
            raise EOFError("truncated local IPC frame")
        data.extend(chunk)
    return bytes(data)

def ipc_query(path, request):
    data = json.dumps(request, separators=(",", ":")).encode()
    if not 0 < len(data) <= MAX:
        raise ValueError("invalid request size")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(90)
        s.connect(str(path))
        s.sendall(struct.pack(">I", len(data)) + data)
        n = struct.unpack(">I", _read_exact(s, 4))[0]
        if not 0 < n <= MAX:
            raise ValueError("invalid response size")
        response = json.loads(_read_exact(s, n))
    if response["version"] != request["version"] or response["id"] != request["id"] or response["ok"] is not True:
        raise ValueError(f"invalid IPC response: {response}")
    return response["result"]

def parse_event(frames):
    if len(frames) != 3:
        raise ValueError("invalid ZMQ frame count")
    topic, payload, sequence = frames
    if len(sequence) != 4:
        raise ValueError("invalid ZMQ sequence counter")
    event = {"topic": topic.decode(), "hash": payload[:32].hex(), "sequence": struct.unpack("<I", sequence)[0]}
    if topic == b"hashblock":
        if len(payload) != 32:
            raise ValueError("invalid hashblock size")
    elif topic == b"sequence":
        kind = payload[32:33]
        if not ((kind in (b"C", b"D") and len(payload) == 33) or
                (kind in (b"A", b"R") and len(payload) == 41)):
            raise ValueError("invalid sequence payload")
        event["kind"] = kind.decode()
        if kind in (b"A", b"R"):
            event["mempool_sequence"] = struct.unpack("<Q", payload[33:])[0]
    else:
        raise ValueError("unexpected ZMQ topic")
    return event

def has_transition(events, expected, final_tip):
    """Check contiguous block disconnect/connect order; ignore mempool events."""
    block_events = [(e["hash"], e["kind"]) for e in events if e.get("kind") in ("C", "D")]
    return (bool(expected) and any(block_events[i:i + len(expected)] == expected for i in range(len(block_events) - len(expected) + 1))
            and any(e["topic"] == "hashblock" and e["hash"] == final_tip for e in events))

class Notifications:
    def __init__(self, log):
        import zmq
        self.zmq = zmq
        self.ctx = zmq.Context()
        self.sockets = {}
        self.events = {}
        self.log = log

    def connect(self, node, transport, endpoint):
        k = (node, transport)
        assert k not in self.sockets
        sock = self.ctx.socket(self.zmq.SUB)
        try:
            sock.setsockopt(self.zmq.LINGER, 0)
            sock.setsockopt(self.zmq.RCVHWM, 10000)
            sock.setsockopt(self.zmq.MAXMSGSIZE, 1024)
            sock.setsockopt(self.zmq.SUBSCRIBE, b"hashblock")
            sock.setsockopt(self.zmq.SUBSCRIBE, b"sequence")
            sock.connect(endpoint)
        except Exception:
            sock.close()
            raise
        self.sockets[k] = sock
        self.events[k] = []

    def expect(self, node, transport, expected, tip, timeout=45):
        k = (node, transport)
        sock, events = self.sockets[k], self.events[k]
        deadline = time.monotonic() + timeout
        while not has_transition(events, expected, tip):
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not sock.poll(max(1, int(remaining * 1000))):
                raise RuntimeError(f"missing native {node}/{transport} transition {expected}")
            e = parse_event(sock.recv_multipart())
            events.append(e)
            with self.log.open("a") as out:
                out.write(json.dumps({"node": node, "transport": transport, **e}) + "\n")
            if len(events) > 10000:
                raise RuntimeError("notification count exceeds finite lab bound")
        return {"node": node, "transport": transport, "expected": expected, "tip": tip,
                "records_received": len(events)}

    def close(self):
        for sock in self.sockets.values():
            sock.close()
        self.sockets.clear()
        self.ctx.term()
