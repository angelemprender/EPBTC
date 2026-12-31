#!/usr/bin/env python3
"""Read-only notification adapter. ZMQ is a wakeup, not a source of consensus truth."""
import argparse,json,socket,struct,time
import zmq
MAX=128*1024

def recv_exact(sock,n):
    result=bytearray()
    while len(result)<n:
        data=sock.recv(n-len(result))
        if not data:raise EOFError('truncated IPC frame')
        result.extend(data)
    return bytes(result)

def refresh(path):
    data=json.dumps({'version':1,'id':1,'command':{'op':'refresh'}},separators=(',',':')).encode()
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.settimeout(30);s.connect(path);s.sendall(struct.pack('>I',len(data))+data)
        n=struct.unpack('>I',recv_exact(s,4))[0]
        if not 0<n<=MAX:raise ValueError('invalid IPC size')
        result=json.loads(recv_exact(s,n))
    if result.get('version')!=1 or result.get('id')!=1 or not result.get('ok'):raise ValueError('observation unavailable')
    return result['result']

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--socket',required=True);p.add_argument('--port',required=True,type=int);p.add_argument('--poll-seconds',type=int,default=10);p.add_argument('--once',action='store_true');args=p.parse_args()
    if not 1<=args.port<=65535 or not 1<=args.poll_seconds<=300:p.error('invalid local port or poll interval')
    with zmq.Context() as ctx,ctx.socket(zmq.SUB) as sub:
        sub.setsockopt(zmq.LINGER,0);sub.setsockopt(zmq.RCVHWM,1000);sub.setsockopt(zmq.MAXMSGSIZE,1024);sub.setsockopt(zmq.SUBSCRIBE,b'hashblock');sub.setsockopt(zmq.SUBSCRIBE,b'sequence');sub.connect(f'tcp://127.0.0.1:{args.port}')
        last={}
        while True:
            try:
                print(json.dumps(refresh(args.socket)),flush=True)
            except (OSError,ValueError,EOFError) as exc:
                print(json.dumps({'state':'unavailable','error':type(exc).__name__}),flush=True)
                if args.once:raise
            if args.once:return
            # Periodic refresh even if messages are dropped. No event data modifies observer state.
            if sub.poll(args.poll_seconds*1000):
                frames=sub.recv_multipart()
                if len(frames)==3 and frames[0] in (b'hashblock',b'sequence') and len(frames[2])==4:
                    seq=struct.unpack('<I',frames[2])[0];old=last.get(frames[0]);last[frames[0]]=seq
                    if old is not None and seq!=((old+1)&0xffffffff):print(json.dumps({'state':'notification_gap','topic':frames[0].decode()}),flush=True)
                time.sleep(.25) # bounded wake-up rate
if __name__=='__main__':main()
