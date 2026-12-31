#!/usr/bin/env python3
"""EPBTC CP34 public-capable rehearsal node; no privileged install, no real assets."""
import argparse,fcntl,hashlib,ipaddress,json,os,pathlib,re,signal,socket,stat,subprocess,sys,time
from contextlib import contextmanager
R=pathlib.Path(__file__).resolve().parent; B=R/'bin'
GEN='4151cf472324d641ce1b33e1ceb727384dbc839f7c53d62f5d20b612d7f47bb4'
PROFILE='05b4e77242089d448573a272a9651e7dfb9030fe6067292933fd3b1da27c5fa3'
P2P_PORT=39654
RPC_PORT=39653
SELECTOR='epbtc-candidate'
FILES={'bitcoind','bitcoin-cli','epb-peer-lab','epb-tunnel-lab','epb-policy-verify-lab','epb-succession-verify-lab','epb-policy-verify-lab.sha256','epb-succession-verify-lab.sha256','epb-profile-probe'}
def fail(s):raise ValueError(s)
def verify():
    p=json.loads((R/'public/profile.json').read_text())
    g=json.loads((R/'public/genesis.json').read_text())
    ph=hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
    if p.get('purpose')!='rehearsal' or p.get('public_launch') is not False or p.get('value') is not False or ph!=PROFILE or g.get('genesis')!=GEN or g.get('profile')!=PROFILE:fail('public rehearsal identity mismatch')
    d={}
    for l in (B/'SHA256SUMS').read_text().splitlines():
        h,n=l.split(maxsplit=1)
        if n not in FILES or n in d or not re.fullmatch('[0-9a-f]{64}',h):fail('manifest invalid')
        p=B/n
        if p.is_symlink() or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:fail('integrity failed '+n)
        d[n]=h
    if set(d)!=FILES:fail('manifest incomplete')
    for n in ('epb-policy-verify-lab','epb-succession-verify-lab'):
        if (B/(n+'.sha256')).read_text().strip()!=d[n]:fail('worker hash mismatch')
def path(s):
    p=pathlib.Path(s).expanduser().absolute()
    if len(os.fsencode(p/'p.sock'))>100 or '=' in str(p) or '\n' in str(p):fail('choose shorter directory without = or newline')
    if p.exists() and (p.is_symlink() or not p.is_dir() or p.stat().st_uid!=os.getuid() or stat.S_IMODE(p.stat().st_mode)!=0o700):fail('directory must be yours, mode 0700')
    return p
def dump(p,d):
    q=p.with_name(p.name+'.tmp')
    fd=os.open(q,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:json.dump(d,f,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(q,p)
@contextmanager
def lock(n):
    fd=os.open(n/'run.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);yield
    finally:os.close(fd)
def wire(s,public,binding=False):
    host,port=s.rsplit(':',1);ip=ipaddress.IPv4Address(host)
    a,b,c,_=ip.packed
    globally_routable=not (a in (0,10,127) or a>=224 or a==100 and 64<=b<=127 or a==169 and b==254 or a==172 and 16<=b<=31 or a==192 and (b==168 or b==0 and c in (0,2) or b==88 and c==99) or a==198 and (b in (18,19) or b==51 and c==100) or a==203 and b==0 and c==113)
    private=any(ip in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
    if not 1024<=int(port)<=65535 or not (ip.is_loopback or public and (globally_routable or binding and private)):fail('wire must use loopback or explicitly enabled public IPv4; local private bind allowed')
def config(n):
    d=json.loads((n/'node.json').read_text())
    if set(d)!={'rpc_port','public_rehearsal','peers'} or type(d['rpc_port']) is not int or not 1024<=d['rpc_port']<=65535 or type(d['public_rehearsal']) is not bool or not isinstance(d['peers'],list) or len(d['peers'])>8:fail('invalid config')
    seen=set()
    for p in d['peers']:
        if set(p)!={'label','public_key','mode','wire'} or not re.fullmatch(r'epb-[a-z0-9-]{1,32}\.invalid',p['label']) or p['label'] in seen or p['mode'] not in ('dial','accept'):fail('invalid peer')
        seen.add(p['label']);wire(p['wire'],d['public_rehearsal'],p['mode']=='accept')
        q=pathlib.Path(p['public_key'])
        if q!=n/(p['label']+'.pub.json') or q.is_symlink() or not q.is_file():fail('invalid peer pin path')
    return d
def init(n,rpc,lan):
    if n.exists() or not 1024<=rpc<=65535:fail('existing directory or invalid RPC port')
    n.mkdir(mode=0o700)
    for d in ('data','logs'):(n/d).mkdir(mode=0o700)
    r=subprocess.run([B/'epb-tunnel-lab','keygen',n/'peer.key'],capture_output=True,text=True,check=True)
    (n/'peer.pub.json').write_text(r.stdout)
    (n/'empty.conf').touch(mode=0o600,exist_ok=False)
    dump(n/'node.json',{'rpc_port':rpc,'public_rehearsal':lan,'peers':[]})
    print('Public credential SHA256:',hashlib.sha256((n/'peer.pub.json').read_bytes()).hexdigest())
def add(n,label,key,mode,endpoint):
    if not re.fullmatch('[a-z0-9-]{1,32}',label):fail('label invalid')
    label='epb-'+label+'.invalid'
    with lock(n):
        d=config(n);wire(endpoint,d['public_rehearsal'],mode=='accept')
        if len(d['peers'])>=8 or any(x['label']==label for x in d['peers']):fail('duplicate/too many peers')
        data=key.read_bytes()
        if len(data)>16384 or set(json.loads(data))!={'classical','pq'}:fail('public key file required')
        q=n/(label+'.pub.json')
        fd=os.open(q,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'wb') as f:f.write(data)
        d['peers'].append({'label':label,'public_key':str(q),'mode':mode,'wire':endpoint});dump(n/'node.json',d)
        print('Pinned public key SHA256:',hashlib.sha256(data).hexdigest())
def rpc(n,d,m,*args,bin=B,timeout=20):
    return subprocess.run([bin/'bitcoin-cli','-chain='+SELECTOR,'-conf='+str(n/'empty.conf'),'-datadir='+str(n/'data'),'-rpcconnect=127.0.0.1','-rpcport='+str(d['rpc_port']),'-rpcclienttimeout=8','-stdin',m],input=''.join(str(x)+'\n' for x in args),text=True,capture_output=True,check=True,timeout=timeout).stdout.strip()
def core_args(n,d,bin=B,proxy=None):
    return [bin/'bitcoind','-chain='+SELECTOR,'-conf='+str(n/'empty.conf'),'-datadir='+str(n/'data'),'-settings=0','-server=1','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-rpcport='+str(d['rpc_port']),'-proxy='+(proxy or 'unix:'+str(n/'p.sock')),'-onlynet=ipv4','-listen=0','-dns=0','-dnsseed=0','-fixedseeds=0','-discover=0','-listenonion=0','-natpmp=0','-onion=0','-i2pacceptincoming=0','-proxyrandomize=0','-v2transport=0','-privatebroadcast=0','-maxconnections=16','-par=2','-persistmempool=0','-assumevalid=0','-printtoconsole=1']+(['-connect='+x['label']+':'+str(P2P_PORT) for x in d['peers']] or ['-connect=0'])
def clean_socket(p):
    if p.exists() or p.is_symlink():
        s=p.lstat()
        if not stat.S_ISSOCK(s.st_mode) or s.st_uid!=os.getuid():fail('refusing to remove non-owned/non-socket path')
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as q:
            q.settimeout(.3)
            try:q.connect(str(p))
            except ConnectionRefusedError:pass
            except FileNotFoundError:return
            else:fail('proxy still running')
        p.unlink()
def stop(p):
    if p and p.poll() is None:
        p.terminate()
        try:p.wait(10)
        except subprocess.TimeoutExpired:p.kill();p.wait()
def wait(fn,ps,sec):
    end=time.monotonic()+sec
    while time.monotonic()<end:
        if any(p.poll() is not None for p in ps):fail('child exited; inspect logs')
        try:
            if fn():return
        except (OSError,subprocess.SubprocessError):pass
        time.sleep(.1)
    fail('startup timeout')
def run(n):
    d=config(n)
    if (n/'empty.conf').read_bytes():fail('empty.conf must remain empty')
    with lock(n):
        clean_socket(n/'p.sock')
        dump(n/'proxy.json',{'socket':str(n/'p.sock'),'local_key':str(n/'peer.key'),'public_rehearsal':d['public_rehearsal'],'peers':d['peers']})
        halted=False
        def halt(*_):
            nonlocal halted
            halted=True
        signal.signal(signal.SIGTERM,halt);signal.signal(signal.SIGINT,halt)
        proxy=core=None
        with (n/'logs'/'proxy.log').open('a') as lp,(n/'logs'/'core.log').open('a') as lc:
            try:
                proxy=subprocess.Popen([R.parent/'public-net/epb-peer-public-rehearsal',n/'proxy.json'],stdout=lp,stderr=subprocess.STDOUT)
                wait(lambda:(n/'p.sock').is_socket() and stat.S_IMODE((n/'p.sock').stat().st_mode)==0o600,[proxy],15)
                core=subprocess.Popen(core_args(n,d),stdout=lc,stderr=subprocess.STDOUT)
                wait(lambda:rpc(n,d,'getblockhash',0)==GEN,[proxy,core],30)
                print('READY CP34 REHEARSAL',flush=True)
                while not halted:
                    if proxy.poll() is not None or core.poll() is not None:fail('child stopped; closing both')
                    time.sleep(.2)
            finally:
                if core and core.poll() is None:
                    try:rpc(n,d,'stop',timeout=5);core.wait(15)
                    except (OSError,subprocess.SubprocessError):stop(core)
                stop(proxy);clean_socket(n/'p.sock')
def main():
    p=argparse.ArgumentParser(description='EPBTC public-capable TEST node, NO VALUE');sub=p.add_subparsers(dest='cmd',required=True)
    for c in ('verify','init','peer-add','public','run','status','peers','block','mine'):
        q=sub.add_parser(c)
        if c!='verify':q.add_argument('directory')
        if c=='init':q.add_argument('--rpc-port',type=int,default=RPC_PORT);q.add_argument('--public-rehearsal',action='store_true')
        if c=='peer-add':q.add_argument('label');q.add_argument('public_key',type=pathlib.Path);q.add_argument('mode',choices=['dial','accept']);q.add_argument('wire')
        if c=='block':q.add_argument('height',type=int)
        if c=='mine':q.add_argument('count',type=int)
    a=p.parse_args();verify()
    if a.cmd=='verify':print('Binary integrity OK');return
    n=path(a.directory)
    if a.cmd=='init':init(n,a.rpc_port,a.public_rehearsal);return
    if a.cmd=='peer-add':add(n,a.label,a.public_key,a.mode,a.wire);return
    if a.cmd=='public':print((n/'peer.pub.json').read_text(),end='');return
    if a.cmd=='run':run(n);return
    d=config(n)
    if a.cmd=='status':print(rpc(n,d,'getblockchaininfo'))
    elif a.cmd=='peers':print(rpc(n,d,'getpeerinfo'))
    elif a.cmd=='block':
        if a.height<0:fail('invalid height')
        print(rpc(n,d,'getblock',rpc(n,d,'getblockhash',a.height),2))
    elif a.cmd=='mine':
        if not 1<=a.count<=100:fail('1..100 test blocks only')
        print(rpc(n,d,'generatetodescriptor',a.count,json.loads(rpc(n,d,'getdescriptorinfo','raw(51)'))['descriptor']))
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,subprocess.SubprocessError,KeyError,TypeError) as e:print('EPBTC lab:',e,file=sys.stderr);sys.exit(1)
