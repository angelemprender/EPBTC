#!/usr/bin/env python3
"""Offline three-language cross-checks of synthetic EPB phase-3A authorization.
No public network, real UTXOs, wallets or mining. Does not exercise Bitcoin consensus.
"""
import argparse
import hashlib
import json
import pathlib
import struct
import subprocess
import time
import statistics
import tempfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
def p32(n): return struct.pack('>I',n)
def p64(n): return struct.pack('>q',n)
def blob(v): return p32(len(v))+v
def dh(domain,*parts):
    return hashlib.sha256(b''.join(struct.pack('>Q',len(v))+v for v in (domain,*parts))).digest()
def policy(i):
    alg,pk,sig={1:(b'ml-dsa-65',1952,3309),2:(b'slh-dsa-shake-128f',32,17088)}[i]
    return dh(b'EPB/phase3/suite/v1',bytes([i]),b'ed25519',alg,p32(32),p32(64),p32(pk),p32(sig))
def unpack(w):
    pos=0
    def take(n):
        nonlocal pos
        b=w[pos:pos+n]; assert len(b)==n
        pos+=n;return b
    def u():return struct.unpack('>I',take(4))[0]
    def a():return struct.unpack('>q',take(8))[0]
    def b():return take(u())
    assert take(5)==b'EPB3\x01'
    g=take(32);height=u();version=struct.unpack('>i',take(4))[0];lock=u();sel=u()
    inputs=[(take(32),u(),u(),a(),u(),b()) for _ in range(u())]
    outputs=[(a(),b()) for _ in range(u())]
    witness=[b() for _ in range(4)]
    assert pos==len(w)
    return {'genesis':g,'height':height,'version':version,'lock':lock,'selected':sel,'inputs':inputs,'outputs':outputs,'witness':witness}
def pack(r):
    return (b'EPB3\x01'+r['genesis']+p32(r['height'])+struct.pack('>i',r['version'])+p32(r['lock'])+p32(r['selected'])+
            p32(len(r['inputs']))+b''.join(txid+p32(vout)+p32(seq)+p64(amount)+p32(created)+blob(script) for txid,vout,seq,amount,created,script in r['inputs'])+
            p32(len(r['outputs']))+b''.join(p64(a)+blob(s) for a,s in r['outputs'])+b''.join(blob(v) for v in r['witness']))
def reference(r):
    suite=r['inputs'][r['selected']][5][2]
    w=r['witness']
    suite_id=policy(suite)
    assert r['inputs'][r['selected']][5]==bytes([0x52,0x21,suite])+dh(b'EPB/phase3/identity/v1',suite_id,w[0],w[1])
    scope=dh(b'EPB/scope/v1',r['genesis'],suite_id,p32(suite))
    p=(struct.pack('>i',r['version'])+p32(r['lock'])+p32(r['selected'])+p32(len(r['inputs']))+
        b''.join(t+p32(v)+p32(s)+p64(a)+blob(sc) for t,v,s,a,_,sc in r['inputs'])+
        p32(len(r['outputs']))+b''.join(p64(a)+blob(s) for a,s in r['outputs']))
    return dh(b'EPB/phase3/spend/v1',dh(b'EPB/proposed-witness-spend/v1',scope,p))
def cpp_tokens(r):
    args=[r['genesis'],r['height'],r['version'],r['lock'],r['selected'],len(r['inputs'])]
    for i in r['inputs']:args.extend(i)
    args.append(len(r['outputs']))
    for o in r['outputs']:args.extend(o)
    args+=r['witness']
    return (' '.join((a.hex() or '-') if isinstance(a,bytes) else str(a) for a in args)+'\n').encode()
def compact(n):
    if n<253:return bytes([n])
    if n<=65535:return b'\xfd'+struct.pack('<H',n)
    return b'\xfe'+struct.pack('<I',n)
def btc_blob(v):return compact(len(v))+v
def bitcoin_tx(r, *, script_sig=b'', witness=None):
    w=r['witness'] if witness is None else witness
    # Bitcoin serialization uses little-endian txids internally; EPB wire uses display order.
    return (struct.pack('<i',r['version'])+b'\x00\x01'+compact(len(r['inputs']))+
            b''.join(t[::-1]+struct.pack('<I',v)+btc_blob(script_sig if k==r['selected'] else b'')+struct.pack('<I',seq)
                     for k,(t,v,seq,*_) in enumerate(r['inputs']))+
            compact(len(r['outputs']))+b''.join(struct.pack('<q',a)+btc_blob(s) for a,s in r['outputs'])+
            b''.join(compact(len(w))+b''.join(btc_blob(x) for x in w) if k==r['selected'] else b'\x00'
                     for k in range(len(r['inputs'])))+struct.pack('<I',r['lock']))
def adapter_tokens(r, *, tx=None, coins=None):
    if tx is None: tx=bitcoin_tx(r)
    if coins is None: coins=r['inputs']
    args=[r['genesis'],r['height'],r['selected'],tx,len(coins)]
    for t,v,_,amount,created,script in coins:args.extend([t,v,amount,created,script])
    return (' '.join((v.hex() or '-') if isinstance(v,bytes) else str(v) for v in args)+'\n').encode()
def invoke(exe,data,args=()):
    return subprocess.run([str(exe),*args],input=data,capture_output=True,timeout=15)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--verifier',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release/epb-policy-verify-lab')
    ap.add_argument('--cpp',type=pathlib.Path,default=ROOT/'.build/phase3-wire-demo')
    ap.add_argument('--adapter',type=pathlib.Path,default=ROOT/'.build/phase3-bitcoin-adapter')
    ap.add_argument('--worker',type=pathlib.Path,default=ROOT/'.build/phase3-worker-demo')
    ap.add_argument('--vectors',type=pathlib.Path,default=ROOT/'evidence/phase3a/vectors.json')
    ap.add_argument('--output',type=pathlib.Path,default=ROOT/'evidence/phase3a/cross-language.json')
    a=ap.parse_args();results=[];timing={}
    def result(name,fn):
        fn();results.append({'check':name,'status':'PASS'});print('PASS',name,flush=True)
    def verdict(w,code):
        r=invoke(a.verifier,w)
        expected={0:b'VALID\n',1:b'UNAVAILABLE\n',2:b'INVALID\n'}[code]
        assert (r.returncode,r.stdout)==(code,expected),(r.returncode,r.stdout,r.stderr)
    try:
        vectors=json.loads(a.vectors.read_text())['vectors']
        data={}
        for v in vectors:
            n=v['name'];w=bytes.fromhex(v['wire']);r=unpack(w);data[n]=(w,r)
            def compare():
                assert pack(r)==w
                assert reference(r).hex()==v['digest']
                c=invoke(a.cpp,cpp_tokens(r));assert c.returncode==0 and c.stdout==w,c.stderr
            result('canonical_cpp_python_rust_'+n,compare)
            result('separate_process_verifies_'+n,lambda:verdict(w,0))
            def actual_core():
                assert r['inputs'][0][0] != r['inputs'][0][0][::-1], 'endian test vector must be asymmetric'
                c=invoke(a.adapter,adapter_tokens(r));assert c.returncode==0 and c.stdout==w,(c.returncode,c.stderr)
                verdict(c.stdout,0)
            result('bitcoin_primitives_coin_adapter_'+n,actual_core)
            def direct_core_worker():
                c=invoke(a.adapter,adapter_tokens(r),('--verify',str(a.verifier.resolve())))
                assert (c.returncode,c.stdout)==(0,b'VALID\n'),(c.returncode,c.stderr,c.stdout)
            result('bitcoin_primitives_cpp_invokes_rust_'+n,direct_core_worker)
            # Coarse process startup + verification latency, not migration savings.
            measured=[]
            for _ in range(7):
                t=time.perf_counter_ns();verdict(w,0);measured.append((time.perf_counter_ns()-t)/1e6)
            timing[n]={'samples_ms':measured,'median_ms':statistics.median(measured),'scope':'process startup plus one verification'}
        def schedule():
            c=invoke(a.cpp,b'',('schedule',))
            assert c.returncode==0
            rows=[tuple(map(int,l.split())) for l in c.stdout.decode().splitlines()]
            assert len(rows)==603
            for h,i,allow in rows: assert bool(allow)==(1<=h<140 if i==1 else h>=120 if i==2 else False)
        result('603_cpp_activation_comparisons',schedule)
        def adapter_reject(r, *,tx=None,coins=None):
            c=invoke(a.adapter,adapter_tokens(r,tx=tx,coins=coins));assert c.returncode==2 and not c.stdout,c
        _,r=data['slh_after_transition']
        result('bitcoin_adapter_missing_coin_rejected',lambda:adapter_reject(r,coins=r['inputs'][:1]))
        result('bitcoin_adapter_nonempty_scriptsig_rejected',lambda:adapter_reject(r,tx=bitcoin_tx(r,script_sig=b'\x51')))
        result('bitcoin_adapter_missing_witness_item_rejected',lambda:adapter_reject(r,tx=bitcoin_tx(r,witness=r['witness'][:3])))
        result('bitcoin_adapter_wrong_witness_item_length_rejected',lambda:adapter_reject(r,tx=bitcoin_tx(r,witness=[r['witness'][0],r['witness'][1],r['witness'][2],r['witness'][3][:-1]])))
        # Work only with public synthetic vectors from this repository.
        _,m=data['ml_to_slh']
        _,old=data['ml_after_creation_retirement']
        _,new=data['slh_after_transition']
        def patch(r,**kwargs): return pack(dict(r,**kwargs))
        def at(r,h):return patch(r,height=h)
        result('migration_rejected_before_activation',lambda:verdict(at(m,119),2))
        result('migration_accepted_at_activation',lambda:verdict(at(m,120),0))
        result('migration_remains_valid_at_retirement',lambda:verdict(at(m,140),0))
        result('old_spend_still_valid_after_retirement',lambda:verdict(at(old,200),0))
        result('slh_spend_before_utxo_creation_rejected',lambda:verdict(at(new,124),2))
        result('slh_spend_at_utxo_creation_height',lambda:verdict(at(new,125),0))
        # A valid old signature cannot create retired old-suite output.
        def old_output():
            o=[(old['outputs'][0][0],old['inputs'][0][5])]
            verdict(patch(old,outputs=o),2)
        result('retired_creation_rejected',old_output)
        def mutate_sig(r,index):
            w=r['witness'].copy();w[index]=bytes([w[index][0]^1])+w[index][1:]
            verdict(patch(r,witness=w),2)
        for n,r in [('ml',old),('slh',new)]:
            for index,label in [(2,'classical'),(3,'postquantum')]:
                result(f'{n}_{label}_signature_rejected_if_changed',lambda r=r,index=index:mutate_sig(r,index))
            for index,label in [(0,'classical'),(1,'postquantum')]:
                result(f'{n}_{label}_key_rejected_if_changed',lambda r=r,index=index:mutate_sig(r,index))
        result('wrong_genesis_rejected',lambda:verdict(patch(old,genesis=b'\x01'*32),2))
        result('wrong_selected_input_rejected',lambda:verdict(patch(old,selected=1),2))
        result('changed_version_rejected',lambda:verdict(patch(old,version=3),2))
        result('changed_locktime_rejected',lambda:verdict(patch(old,lock=1),2))
        result('changed_output_amount_rejected',lambda:verdict(patch(old,outputs=[(148999,b'\x51')]),2))
        result('changed_output_script_rejected',lambda:verdict(patch(old,outputs=[(149000,b'\x52')]),2))
        def input_change(index,value):
            inp=list(old['inputs']);row=list(inp[1]);row[index]=value;inp[1]=tuple(row);verdict(patch(old,inputs=inp),2)
        for ix,name,value in [(0,'txid',b'\x99'*32),(1,'vout',9),(2,'sequence',9),(3,'amount',50001),(5,'script',b'\x52')]:
            result('other_input_'+name+'_bound',lambda ix=ix,value=value:input_change(ix,value))
        result('duplicate_prevout_rejected',lambda:verdict(patch(old,inputs=[old['inputs'][0],old['inputs'][0]]),2))
        result('amount_conservation_rejected',lambda:verdict(patch(old,outputs=[(200000,b'\x51')]),2))
        def invalid_program():
            i=list(old['inputs']);p=list(i[0]);sc=bytearray(p[5]);sc[2]=255;p[5]=bytes(sc);i[0]=tuple(p);verdict(patch(old,inputs=i),2)
        result('unknown_suite_rejected',invalid_program)
        def invalid_legacy():
            i=list(old['inputs']);p=list(i[0]);p[5]=b'\x52\x20'+b'\x00'*32;i[0]=tuple(p);verdict(patch(old,inputs=i),2)
        result('legacy_candidate_rejected',invalid_legacy)
        wire=pack(old)
        for n,b in [('truncated',wire[:-1]),('trailing',wire+b'x'),('wrong_wire_version',wire[:4]+b'\x02'+wire[5:]),('oversized',b'\x00'*(2*1024*1024+1)),('empty',b'')]:
            result('local_wire_'+n+'_unavailable_not_invalid',lambda b=b:verdict(b,1))
        def wrong_args():
            q=invoke(a.verifier,b'',('unexpected',))
            assert (q.returncode,q.stdout)==(1,b'UNAVAILABLE\n')
        result('wrong_cli_args_unavailable',wrong_args)
        def worker_verdict(path,code,data=wire):
            q=invoke(a.worker,data,(str(path),))
            assert (q.returncode,q.stdout)==(code,{0:b'VALID\n',1:b'UNAVAILABLE\n',2:b'INVALID\n'}[code]),(q.returncode,q.stdout,q.stderr)
        result('worker_valid_exit_and_reply',lambda:worker_verdict(a.verifier.resolve(),0))
        altered=patch(old,lock=2)
        result('worker_invalid_exit_and_reply',lambda:worker_verdict(a.verifier.resolve(),2,altered))
        result('worker_wire_unavailable',lambda:worker_verdict(a.verifier.resolve(),1,b''))
        with tempfile.TemporaryDirectory(prefix='epb-worker-test-') as d:
            d=pathlib.Path(d)
            result('worker_missing_unavailable',lambda:worker_verdict(d/'missing',1))
            for name,body in {
                'exit_mismatch':"printf 'VALID\n'; exit 2",
                'malformed':"printf 'INVALID\nextra'; exit 2",
                'long_output':"printf 'xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'; exit 0",
                'crash':"kill -TERM $$",
                'timeout':"exec /bin/sleep 5",
            }.items():
                mock=d/name;mock.write_text('#!/bin/sh\n'+body+'\n');mock.chmod(0o700)
                result('worker_'+name+'_unavailable',lambda mock=mock:worker_verdict(mock,1))
        result('worker_relative_path_unavailable',lambda:worker_verdict(pathlib.Path('epb-policy-verify-lab'),1))
    except Exception as e:
        results.append({'check':'suite','status':'FAIL','error':repr(e)})
        raise
    finally:
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(json.dumps({'results':results,'timing':timing,'status':'PASS' if results and all(r['status']=='PASS' for r in results) else 'FAIL','scope':'synthetic test vectors; not real node consensus; no mining'},indent=2)+'\n')
    print(f'{len(results)}/{len(results)} checks passed')
if __name__=='__main__':main()
