#!/usr/bin/env python3
"""Independent Python schedule and public historical-vector comparison."""
import argparse
import json
import pathlib
import subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cpp',type=pathlib.Path,default=ROOT/'.build/phase3b6-registry-probe')
    p.add_argument('--rust',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release/epb-policy-registry-lab')
    p.add_argument('--old-worker',type=pathlib.Path,default=ROOT/'.build/cp13-baseline/epb-policy-verify-lab')
    p.add_argument('--new-worker',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release/epb-policy-verify-lab')
    p.add_argument('--output',type=pathlib.Path,required=True)
    a=p.parse_args()
    c=subprocess.run([str(a.cpp.resolve())],capture_output=True,text=True,check=True)
    r=subprocess.run([str(a.rust.resolve())],capture_output=True,text=True,check=True)
    assert c.stdout==r.stdout and r.stderr==''
    # Intentionally explicit independent expected schedule, not generated
    # by the table generator, so a mis-specified table does not self-approve.
    def allowed(h,i):return (1<=h<140 if i==1 else 120<=h<270 if i==2 else h>=250 if i==3 else False)
    dims={1:(1952,3309),2:(32,17088),3:(2592,4627)}
    count=0;size_count=0
    for line in c.stdout.splitlines():
        f=line.split(',')
        if f[0]=='size':
            i,pk,sig=map(int,f[1:]);assert dims[i]==(pk,sig);size_count+=1
        else:
            h,i,flag=map(int,f);assert flag==int(allowed(h,i));count+=1
    assert count==281*6+256 and size_count==3
    transitions=[]
    for line in c.stderr.splitlines():
        h,flag=map(int,line.split(','))
        assert flag==int(any(allowed(h-1,i)!=allowed(h,i) for i in dims))
        if flag:transitions.append(h)
    assert transitions==[1,120,140,250,270] and len(c.stderr.splitlines())==280
    old_vectors=json.loads((ROOT/'evidence/phase3a/vectors.json').read_text())
    if isinstance(old_vectors,dict):old_vectors=old_vectors['vectors']
    results=[]
    for v in old_vectors:
        req=bytes.fromhex(v['wire'])
        for worker in (a.old_worker,a.new_worker):
            x=subprocess.run([str(worker.resolve())],input=req,capture_output=True,timeout=15)
            assert (x.returncode,x.stdout)==(0,b'VALID\n'),(v['name'],x.returncode,x.stdout,x.stderr)
        results.append(v['name'])
    result={'status':'PASS','creation_comparisons':count,'dimension_comparisons':size_count,'transition_comparisons':280,'transition_heights':transitions,'historical_vectors_old_and_new_worker':results}
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
if __name__=='__main__':run()
