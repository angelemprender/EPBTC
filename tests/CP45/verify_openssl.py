#!/usr/bin/env python3
"""Independently verify public lab signature fixtures with OpenSSL 3.5."""
import json, pathlib, subprocess, sys, tempfile
OID = {'Ed25519':'2b6570','ML-DSA-65':'608648016503040312','ML-DSA-87':'608648016503040313','SLH-DSA-SHAKE-128f':'60864801650304031b'}
def tlv(tag,b):
    n=len(b)
    l=bytes([n]) if n<128 else bytes([128+(n.bit_length()+7)//8])+n.to_bytes((n.bit_length()+7)//8,'big')
    return bytes([tag])+l+b
def spki(alg,pk):
    return tlv(48,tlv(48,tlv(6,bytes.fromhex(OID[alg])))+tlv(3,b'\0'+pk))
def run(*args):
    p=subprocess.run(['openssl',*args],capture_output=True,text=True)
    return {'returncode':p.returncode,'stdout':p.stdout.strip(),'stderr':p.stderr.strip()}
def mutate(x):
    return bytes([x[0]^1])+x[1:]
def main():
    data=json.load(open(sys.argv[1]))
    results={'openssl':run('version','-a'),'scope':'public synthetic fixtures; one valid and two rejection cases per algorithm; not ACVP','checks':[]}
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d)
        for r in data['crypto']['provider']['signatures']:
            a=r['algorithm']; f=r['public_fixture']; pk,msg,sig=(bytes.fromhex(f[k]) for k in ('public_key_hex','message_hex','signature_hex'))
            (p/'pk.der').write_bytes(spki(a,pk))
            row={'algorithm':a,'cases':[]}
            for label,m,s,expect in [('valid',msg,sig,0),('changed_message',mutate(msg),sig,1),('changed_signature',msg,mutate(sig),1)]:
                (p/'message').write_bytes(m); (p/'signature').write_bytes(s)
                res=run('pkeyutl','-verify','-pubin','-keyform','DER','-inkey',str(p/'pk.der'),'-rawin','-in',str(p/'message'),'-sigfile',str(p/'signature'))
                passed=(res['returncode']==expect)
                row['cases'].append({'case':label,'expected_returncode':expect,'status':'PASS' if passed else 'FAIL',**res})
            row['status']='PASS' if all(c['status']=='PASS' for c in row['cases']) else 'FAIL'
            results['checks'].append(row)
    results['status']='PASS' if all(r['status']=='PASS' for r in results['checks']) else 'FAIL'
    print(json.dumps(results,indent=2)); return 0 if results['status']=='PASS' else 1
if __name__=='__main__': sys.exit(main())
