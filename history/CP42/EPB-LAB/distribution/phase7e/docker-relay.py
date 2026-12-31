#!/usr/bin/env python3
"""Two fixed rehearsal-only TCP relays inside an internal Docker bridge.
They carry opaque BPQA records; no cryptographic termination or public listening.
"""
import ipaddress, select, socket, socketserver, sys, threading
if len(sys.argv)!=3 or sys.argv[1] not in ('A','B'):raise SystemExit('invalid rehearsal relay mode')
mode=sys.argv[1];ip=ipaddress.IPv4Address(sys.argv[2])
if not any(ip in ipaddress.IPv4Network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):raise SystemExit('private Docker subnet required')
listen=('127.0.0.1',39655) if mode=='A' else (str(ip),39656)
target=(str(ip),39656) if mode=='A' else ('127.0.0.1',39655)
slots=threading.BoundedSemaphore(8)
class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        if not slots.acquire(blocking=False):return
        try:
            with socket.create_connection(target,timeout=5) as other:
                self.request.settimeout(10);other.settimeout(10)
                while True:
                    ready,_,_=select.select([self.request,other],[],[],90)
                    if not ready:return
                    for s in ready:
                        payload=s.recv(65536)
                        if not payload:return
                        (other if s is self.request else self.request).sendall(payload)
        except OSError:pass
        finally:slots.release()
class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=True;daemon_threads=True
with Server(listen,Relay) as server:server.serve_forever()
