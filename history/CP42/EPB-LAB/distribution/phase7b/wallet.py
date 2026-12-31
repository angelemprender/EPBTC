#!/usr/bin/env python3
"""Local reference wallet, rehearsal only. No plaintext key files."""
import argparse,contextlib,getpass,json,os,pathlib,shutil,stat,subprocess,sys,tempfile
import epbtc_sdk as S
def private(p,directory=False):
    p=pathlib.Path(p)
    st=p.lstat()
    S.need((stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)) and st.st_uid==os.getuid() and not (st.st_mode&0o077),'wallet must be owner-only and not a symlink')
    return p
def pub(root):
    root=private(root,True);p=private(root/'public.json')
    S.need(p.stat().st_size<=65536,'public file limit')
    d=json.loads(p.read_bytes());S.public_script(d);return d
@contextlib.contextmanager
def home():
    S.need(shutil.which('gpg') and shutil.which('gpgconf'),'GnuPG required')
    with tempfile.TemporaryDirectory(prefix='epb7b-gpg-') as t:
        try:yield t
        finally:
            try:subprocess.run(['gpgconf','--homedir',t,'--kill','gpg-agent'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            except (OSError,subprocess.TimeoutExpired):pass
@contextlib.contextmanager
def password_fd(p):
    b=p.encode();S.need(16<=len(b)<=1024 and b'\r' not in b and b'\n' not in b,'password must be 16–1024 bytes without newline')
    r,w=os.pipe()
    try:
        with os.fdopen(w,'wb') as f:f.write(b+b'\n')
        yield r
    finally:os.close(r)
def gpg(t,fd):return ['gpg','--no-options','--homedir',t,'--batch','--no-tty','--pinentry-mode','loopback','--no-symkey-cache','--passphrase-fd',str(fd)]
def stop(p):
    if p is not None and p.poll() is None:p.kill();p.wait()
def unlock(root,password,req=None):
    root=private(root,True);doc=pub(root);vault=private(root/'vault.gpg');p=q=None
    with tempfile.TemporaryDirectory(prefix='epb7b-req-') as temp,home() as t,password_fd(password) as fd:
        args=[str(S.SIGNER),'verify-vault-pipe' if req is None else 'sign-pipe',str(root/'public.json')]
        if req is not None:
            S.need(len(req)<=2*1024*1024,'request size');path=pathlib.Path(temp)/'request'
            path.write_bytes(req);path.chmod(0o600);args.append(str(path))
        try:
            p=subprocess.Popen(gpg(t,fd)+['--decrypt',str(vault)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=(fd,))
            q=subprocess.Popen(args,stdin=p.stdout,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            p.stdout.close();out,_=q.communicate(timeout=90);p.wait(timeout=15)
            S.need(p.returncode==q.returncode==0,'unlock or signing rejected')
            d=json.loads(out)
            if req is None:
                S.need(S.public_script(d)==S.public_script(doc),'vault mismatch');return d
            return [bytes.fromhex(x) for x in d]
        finally:stop(q);stop(p)
def create(root,suite,password):
    S.integer(suite,1,3);root=pathlib.Path(root);root.mkdir(mode=0o700);p=q=None
    try:
        with home() as t,password_fd(password) as fd:
            p=subprocess.Popen([str(S.SIGNER),'generate-pipe',str(suite),str(root/'public.json')],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            try:
                q=subprocess.Popen(gpg(t,fd)+['--symmetric','--cipher-algo','AES256','--s2k-mode','3','--s2k-digest-algo','SHA512','--s2k-count','65011712','--compress-algo','none','--output',str(root/'vault.gpg')],stdin=p.stdout,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,pass_fds=(fd,))
                p.stdout.close();q.wait(timeout=90);p.wait(timeout=15);S.need(p.returncode==q.returncode==0,'encryption failed')
            finally:stop(q);stop(p)
        (root/'vault.gpg').chmod(0o600);unlock(root,password);return pub(root)
    except BaseException:
        shutil.rmtree(root);raise
def import_role(root,public,vault,password):
    root=pathlib.Path(root);root.mkdir(mode=0o700)
    try:
        # Copies only encrypted economic role material; no authority envelope.
        d=json.loads(pathlib.Path(public).read_bytes());S.need(d.get('role') in (1,2),'economic role required');S.public_script(d)
        for src,dest in [(public,'public.json'),(vault,'vault.gpg')]:
            p=root/dest;shutil.copyfile(src,p);p.chmod(0o600)
        unlock(root,password);return pub(root)
    except BaseException:shutil.rmtree(root);raise
def password(confirm=False):
    S.need(sys.stdin.isatty(),'interactive terminal required')
    p=getpass.getpass('Contraseña de la billetera de ensayo: ')
    if confirm:S.need(p==getpass.getpass('Repetir: '),'password mismatch')
    return p
def sign(root,plan,p):return S.sign_plan(plan,lambda req:unlock(root,p,req))
def dump(v):print(json.dumps(v,indent=2,default=str))
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description='EPBTC billetera local de ENSAYO, sin valor');sub=p.add_subparsers(dest='op',required=True)
    for op in ('create','address','recover-check','import-role','balance','send','mine','history'):
        z=sub.add_parser(op)
        if op!='mine':z.add_argument('--wallet',required=True,type=pathlib.Path)
        if op in ('balance','send','mine'):z.add_argument('--node',required=True,type=pathlib.Path)
        if op=='create':z.add_argument('--suite',type=int,choices=[1,2,3],default=3)
        if op=='import-role':z.add_argument('--public',required=True);z.add_argument('--vault',required=True)
        if op in ('send','mine'):z.add_argument('--to',required=True)
        if op=='send':z.add_argument('--amount-polym',type=int,required=True);z.add_argument('--fee-polym',type=int,required=True)
        if op=='mine':z.add_argument('--count',type=int,default=1)
        if op=='history':z.add_argument('--db',required=True,type=pathlib.Path)
    a=p.parse_args();op=a.op
    if op!='mine':
        a.wallet=a.wallet.expanduser().absolute()
        r=a.wallet.resolve();S.need(r!=S.ROOT and S.ROOT not in r.parents and r not in S.ROOT.parents,'wallet directory must be separate from installation')
    if op=='create':dump({'address':S.address(S.public_script(create(a.wallet,a.suite,password(True))))});return
    if op=='import-role':dump({'address':S.address(S.public_script(import_role(a.wallet,a.public,a.vault,password())))});return
    if op=='mine':dump(S.Node(a.node).mine(a.to,a.count));return
    d=pub(a.wallet);addr=S.address(S.public_script(d))
    if op=='address':dump({'address':addr,'suite':d['suite'],'network':S.NETWORK});return
    if op=='recover-check':unlock(a.wallet,password());dump({'verified':True,'address':addr});return
    if op=='history':
        sys.path.insert(0,str(S.ROOT/'explorer'));import explorer
        with contextlib.closing(explorer.ro(a.db)) as c:
            c.execute('BEGIN');dump({'snapshot':explorer.query(c,['status']),'history':explorer.query(c,['address',addr])})
        return
    node=S.Node(a.node)
    if op=='balance':dump(node.balance(d));return
    plan=node.plan(d,a.to,a.amount_polym,a.fee_polym);dump(plan)
    S.need(sys.stdin.isatty() and input('Escribe FIRMAR para autorizar: ')=='FIRMAR','cancelled')
    signed=sign(a.wallet,plan,password());node.test(plan,signed)
    dump({k:v for k,v in signed.items() if k!='raw'})
    if input('Escribe ENVIAR para transmitir al nodo de ensayo: ')=='ENVIAR':dump({'txid':node.broadcast(plan,signed,approved=True)})
    else:print('No transmitida.')
if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:print('EPBTC ensayo:',type(e).__name__,str(e),file=sys.stderr);sys.exit(1)
