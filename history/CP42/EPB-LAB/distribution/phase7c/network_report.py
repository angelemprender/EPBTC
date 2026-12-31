#!/usr/bin/env python3
"""Read-only CP37 reference report; local own node only, no network discovery or probing."""
import argparse, hashlib, json, os, pathlib, re, stat, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'wallet'))
import epbtc_sdk as S
import wallet as W
SCHEMA='epbtc-rehearsal-network-report-v1'
HASH=re.compile(r'[0-9a-f]{64}\Z')
def need(ok,msg):
    if not ok:raise ValueError(msg)
def hash_ok(s):return isinstance(s,str) and HASH.fullmatch(s) is not None
def count(n,lo=0,hi=2**63-1):return type(n) is int and lo<=n<=hi
def path_owned(p):
    p=pathlib.Path(p).expanduser().absolute();need(p==p.resolve(),'use a canonical path without symbolic links');need(p!=ROOT and ROOT not in p.parents and p not in ROOT.parents,'separate software and data');W.private(p,True);return p
def rpc(node,method,*args,timeout=40):
    """Explicitly limited read-only local RPC; not a generic remote RPC endpoint."""
    need(method in {'getblockchaininfo','getblockhash','getblock','gettxoutsetinfo','getrawmempool','getpeerinfo'},'read-only RPC allowlist')
    n=path_owned(node);cfg=json.loads(W.private(n/'node.json').read_bytes())
    port=cfg.get('rpc_port');need(count(port,1024,65535),'invalid local RPC port')
    need(not W.private(n/'empty.conf').read_bytes(),'nonempty configuration refused')
    if method=='getblock':need(len(args)==2 and hash_ok(args[0]) and args[1]==1,'only block transaction list mode')
    if method=='getblockhash':need(len(args)==1 and count(args[0]),'invalid block height')
    if method not in ('getblock','getblockhash'):need(not args,'unexpected arguments')
    q=subprocess.run([str(ROOT/'node/bin/bitcoin-cli'),'-chain='+S.NETWORK,'-conf='+str(n/'empty.conf'),'-datadir='+str(n/'data'),'-rpcconnect=127.0.0.1','-rpcport='+str(port),'-rpcclienttimeout=30','-stdin',method],input=''.join(str(x)+'\n' for x in args),capture_output=True,text=True,timeout=timeout,check=True)
    out=q.stdout.strip()
    if method=='getblockhash':need(hash_ok(out),'invalid hash');return out
    import decimal
    return json.loads(out,parse_float=decimal.Decimal)
def transaction_list(values):
    need(len(values)<=12,'maximum 12 transaction checks')
    keys=set();out=[]
    for v in values:
        need(isinstance(v,str) and re.fullmatch(r'[0-9]{1,10}:[0-9a-f]{64}',v) is not None,'expected HEIGHT:TXID')
        h,t=v.split(':');h=int(h)
        need(h>0 and (h,t) not in keys,'duplicate or invalid transaction check')
        keys.add((h,t));out.append((h,t))
    return sorted(out)
def capture(node,queries=()):
    n=path_owned(node);before=rpc(n,'getblockchaininfo');gen=rpc(n,'getblockhash',0)
    need(before['chain']==S.NETWORK and gen==S.GEN,'incorrect rehearsal chain')
    h=before['blocks'];tip=before['bestblockhash'];need(count(h) and hash_ok(tip),'invalid node tip')
    u=rpc(n,'gettxoutsetinfo',timeout=120)
    need(u['bestblock']==tip and u['height']==h and hash_ok(u['hash_serialized_3']),'UTXO snapshot mismatch')
    proofs=[]
    for height,txid in transaction_list(list(queries)):
        need(height<=h,'requested height not in active chain')
        bh=rpc(n,'getblockhash',height);b=rpc(n,'getblock',bh,1)
        need(b['hash']==bh and b['height']==height and isinstance(b['tx'],list),'block lookup mismatch')
        proofs.append({'height':height,'txid':txid,'block_hash':bh,'included':txid in b['tx']})
    peer=rpc(n,'getpeerinfo')
    after=rpc(n,'getblockchaininfo')
    need(after['bestblockhash']==tip and after['blocks']==h,'chain moved; retry')
    p=n/'peer.pub.json';st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and not (st.st_mode&0o022),'invalid public credential file')
    pub=p.read_bytes()
    need(len(pub)<=16384 and set(json.loads(pub))=={'classical','pq'},'invalid public credential')
    cfg=json.loads(W.private(n/'node.json').read_bytes());need(type(cfg['public_rehearsal']) is bool,'invalid mode')
    report={'schema':SCHEMA,'scope':'rehearsal-only','genesis':gen,'profile':S.PROFILE,'peer_identity_sha256':hashlib.sha256(pub).hexdigest(),
            'height':h,'tip':tip,'utxo_commitment':u['hash_serialized_3'],'utxo_count':u['txouts'],'total_polym':S.polym(u['total_amount']),
            'connected_peers':sum(1 for p in peer if p.get('version',0)>0),'public_rehearsal_enabled':cfg['public_rehearsal'],
            'transactions':proofs}
    validate(report);return report
FIELDS={'schema','scope','genesis','profile','peer_identity_sha256','height','tip','utxo_commitment','utxo_count','total_polym','connected_peers','public_rehearsal_enabled','transactions'}
def validate(r):
    need(isinstance(r,dict) and set(r)==FIELDS,'invalid report schema')
    need(r['schema']==SCHEMA and r['scope']=='rehearsal-only' and r['genesis']==S.GEN and r['profile']==S.PROFILE,'wrong identity')
    for k in ('peer_identity_sha256','tip','utxo_commitment'):need(hash_ok(r[k]),'invalid commitment')
    need(count(r['height']) and count(r['utxo_count']) and count(r['total_polym'],0,S.MAX) and count(r['connected_peers'],0,1000) and type(r['public_rehearsal_enabled']) is bool,'invalid report quantities')
    need(isinstance(r['transactions'],list) and len(r['transactions'])<=12,'invalid transaction list')
    seen=set()
    for t in r['transactions']:
        need(isinstance(t,dict) and set(t)=={'height','txid','block_hash','included'} and count(t['height'],1,r['height']) and hash_ok(t['txid']) and hash_ok(t['block_hash']) and type(t['included']) is bool,'invalid inclusion report')
        k=(t['height'],t['txid']);need(k not in seen,'duplicate transaction');seen.add(k)
    return r
def compare(reports):
    need(2<=len(reports)<=8,'two to eight independently captured reports required')
    for r in reports:validate(r)
    need(len({r['peer_identity_sha256'] for r in reports})==len(reports),'distinct node identities required')
    keys=('genesis','profile','height','tip','utxo_commitment','utxo_count','total_polym')
    base=reports[0]
    need(all(all(r[k]==base[k] for k in keys) for r in reports),'nodes disagree on chain tip or UTXO state')
    def txset(r):return sorted((t['height'],t['txid'],t['block_hash'],t['included']) for t in r['transactions'])
    need(all(txset(r)==txset(base) for r in reports),'transaction inclusion evidence differs')
    need(all(t['included'] for t in base['transactions']),'requested transaction missing')
    return {'status':'MATCH','nodes':len(reports),'height':base['height'],'tip':base['tip'],'utxo_commitment':base['utxo_commitment'],'utxo_count':base['utxo_count'],'total_polym':base['total_polym'],'checked_transactions':len(base['transactions']),'scope':'rehearsal; self-reported local observations, not proof of Internet transport or independent physical hosts'}
def write_new(path,data):
    p=pathlib.Path(path).expanduser().absolute()
    need(p==p.resolve() and p!=ROOT and ROOT not in p.parents and p not in ROOT.parents,'output must be external canonical path')
    need(p.parent.is_dir() and p.parent.stat().st_uid==os.getuid() and not (p.parent.stat().st_mode&0o022),'output parent must be private to operator')
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:json.dump(data,f,indent=2);f.write('\n')
def read_report(p):
    p=pathlib.Path(p);need(p.is_file() and not p.is_symlink() and p.stat().st_size<=65536,'invalid report file')
    return validate(json.loads(p.read_bytes()))
def main():
    p=argparse.ArgumentParser(description='EPBTC test network: local read-only evidence, no real funds')
    sub=p.add_subparsers(dest='mode',required=True)
    s=sub.add_parser('snapshot');s.add_argument('--node',required=True);s.add_argument('--tx',action='append',default=[]);s.add_argument('--out',required=True)
    c=sub.add_parser('compare');c.add_argument('reports',nargs='+');c.add_argument('--out')
    a=p.parse_args();os.umask(0o077)
    if a.mode=='snapshot':
        data=capture(a.node,a.tx);write_new(a.out,data)
        print(json.dumps({'status':'CAPTURED','height':data['height'],'transactions':len(data['transactions'])}))
    else:
        data=compare([read_report(x) for x in a.reports])
        if a.out:write_new(a.out,data)
        print(json.dumps(data,indent=2))
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as e:print('EPBTC report:',type(e).__name__,str(e)[:250],file=sys.stderr);sys.exit(1)
