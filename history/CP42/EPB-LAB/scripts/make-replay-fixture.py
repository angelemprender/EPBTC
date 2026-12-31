#!/usr/bin/env python3
"""Generate a finite private regtest fixture ONLY on the existing local lab, never in Colab."""
import argparse, hashlib, json, pathlib, socket, subprocess, tempfile, time
ROOT=pathlib.Path(__file__).resolve().parents[1]
GENESIS=json.loads((ROOT/'evidence/epb-lab-genesis-vector.json').read_text())['genesis']
def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); return s.getsockname()[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise SystemExit('Refusing overwrite')
    binpath=ROOT/'.build/epb-core-lab/bin'
    daemon,cli=binpath/'bitcoind',binpath/'bitcoin-cli'
    with tempfile.TemporaryDirectory(prefix='epb-fixture-') as tmp:
        d=pathlib.Path(tmp); rpc=free_port(); log=d/'node.log'
        flags=['-regtest',f'-datadir={d}',f'-rpcport={rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-connect=0','-listen=0','-dnsseed=0','-fixedseeds=0','-listenonion=0','-discover=0','-natpmp=0','-disablewallet=1','-server=1','-printtoconsole=1']
        def call(method,*args,raw=False):
            r=subprocess.run([str(cli),'-regtest',f'-datadir={d}',f'-rpcport={rpc}','-rpcconnect=127.0.0.1','-rpcclienttimeout=5',method,*map(str,args)],capture_output=True,text=True,timeout=15)
            if r.returncode: raise RuntimeError(r.stderr.strip())
            x=r.stdout.strip();return x if raw else (json.loads(x) if x else None)
        with log.open('w') as f: proc=subprocess.Popen([str(daemon),*flags],stdout=f,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                if proc.poll() is not None:raise RuntimeError(log.read_text()[-4000:])
                try:
                    if call('getblockchaininfo')['blocks']==0:break
                except RuntimeError:time.sleep(.2)
            else:raise RuntimeError('startup timeout')
            assert call('getblockhash',0,raw=True)==GENESIS and call('getconnectioncount')==0
            def record(identifier):
                h=call('getblockheader',identifier)
                raw=bytes.fromhex(call('getblock',identifier,0,raw=True))
                assert hashlib.sha256(hashlib.sha256(raw[:80]).digest()).digest()[::-1].hex()==identifier
                return {'hash':identifier,'height':h['height'],'parent':h['previousblockhash'],'time':h['time'],'raw':raw.hex()}
            d1=call('getdescriptorinfo','raw(51)')['descriptor']
            a_ids=call('generatetodescriptor',3,d1)
            main=[record(i) for i in a_ids]
            call('invalidateblock',a_ids[1],raw=True)
            assert call('getbestblockhash',raw=True)==a_ids[0]
            d2=call('getdescriptorinfo','raw(52)')['descriptor']
            b_ids=call('generatetodescriptor',3,d2)
            fork=[record(i) for i in b_ids]
            assert fork[0]['parent']==main[0]['hash'] and fork[-1]['height']==4
            assert len(set(a_ids+b_ids))==6 and call('getconnectioncount')==0
            result={'format':1,'network':'EPB-private-regtest','genesis':GENESIS,'created_unix':int(time.time()),'local_fixture_only':True,'main':main,'fork':fork,'expected_ancestor':1,'expected_final_tip':fork[-1]['hash']}
            a.output.parent.mkdir(parents=True,exist_ok=True)
            a.output.write_text(json.dumps(result,indent=2)+'\n')
            print('Fixture generated locally: six blocks, two branches, common ancestor height 1; no peers or wallets.')
            print('SHA256',hashlib.sha256(a.output.read_bytes()).hexdigest())
        finally:
            if proc.poll() is None:
                try:call('stop',raw=True);proc.wait(timeout=20)
                except Exception:proc.terminate();proc.wait(timeout=10)
if __name__=='__main__':main()
