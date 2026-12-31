#!/usr/bin/env python3
"""Compilación offline del candidato verificado. No acepta credenciales, no inicia nodo."""
import argparse, datetime, hashlib, importlib.util, json, os, pathlib, platform, re, sys, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.dont_write_bytecode=True
os.umask(0o077)
sys.path.insert(0,str(ROOT/'distribution/phase5b'))
import genesis as G
from final_genesis import match_candidate
spec=importlib.util.spec_from_file_location('cp41_builder',ROOT/'distribution/phase7e/run-7e.py')
R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
def need(ok,msg):
    if not ok:raise ValueError(msg)
def validate_public(pub):
    need(pub.is_dir() and not pub.is_symlink() and {p.name for p in pub.iterdir()}==G.PUBLIC_FILES,'Se requiere directorio público exacto, sin bóvedas.')
    need(all(not p.is_symlink() and p.is_file() for p in pub.iterdir()),'Solo archivos públicos regulares.')
    p,g=G.verify_directory(pub);match_candidate(p)
    return p,g
def verify_native(probe,p,g):
    data=R.verify_probe(probe,p,g)
    raw=subprocess.run([str(probe)],capture_output=True,text=True,timeout=45,check=True).stdout
    d=dict(x.split('=',1) for x in raw.splitlines() if '=' in x)
    n=p['network_parameters']
    for k,v in {'pow_limit':p['consensus']['pow_limit'],'rpc_port':str(n['rpc_port']),'p2p_port':str(n['p2p_port']),'datadir':n['datadir'],'selector':p['core_chain_selector'],'base58_pubkey':str(n['base58_pubkey']),'base58_script':str(n['base58_script']),'base58_secret':str(n['base58_secret']),'ext_pub':n['ext_pub'],'ext_secret':n['ext_secret'],'dns_seeds':'0','fixed_seeds':'0','snapshots':'0','spacing':'600','timespan':'1209600','interval':'2016','no_retarget':'0','minimum_exception':'0','halving':'210000','epb_lab':'1','mockable':'0'}.items():
        need(d.get(k)==v,'Parámetro candidato distinto: '+k)
    return data
def assemble(w,pub,p,g,build,target,probe):
    # This is staged software, not an activation. No rehearsal test runners included.
    r=w/'runtime-candidate';r.mkdir(mode=0o700)
    n=p['network_parameters'];A=ROOT/'distribution/phase7a';B=ROOT/'distribution/phase7b';Gui=ROOT/'distribution/phase7b-gui'
    for src,dst in [(ROOT/'distribution/phase7e/epb-node-fixed.py','node/epb-node.py'),(B/'epbtc_sdk.py','wallet/epbtc_sdk.py'),(A/'explorer.py','explorer/explorer.py')]:
        R.transform(src,r/dst,g['genesis'],g['profile'],n['bech32_hrp'])
    # Explicit correct identity and ports. No opening P2P or sending transaction.
    q=r/'node/epb-node.py';s=q.read_text().replace("p.get('purpose')!='rehearsal'","p.get('purpose')!='deployment-candidate'").replace('P2P_PORT=39654','P2P_PORT='+str(n['p2p_port'])).replace('RPC_PORT=39653','RPC_PORT='+str(n['rpc_port']))
    s=s.replace('    a=p.parse_args();verify()','    a=p.parse_args();verify()\n    if a.cmd!=\'verify\':fail(\'Candidato compilado: arranque bloqueado hasta validar despliegue\')')
    need('arranque bloqueado' in s,'No se pudo instalar bloqueo de arranque.')
    compile(s,str(q),'exec');q.write_text(s)
    for src,dst in [(B/'wallet.py','wallet/wallet.py'),(B/'segwit_addr.py','wallet/segwit_addr.py'),(B/'SDK.md','wallet/SDK.md'),(Gui/'wallet_model.py','wallet/wallet_model.py'),(Gui/'wallet_gui.py','wallet/wallet_gui.py')]:R.cp(src,r/dst)
    for k in ('bitcoind','bitcoin-cli'):R.cp(build/'bin'/k,r/'node/bin'/k,True)
    for k in (x for x in R.BINS if x!='epb-crypto-benchmark-rehearsal'):
        group='wallet/bin' if k=='epb-wallet-rehearsal' else 'public-net' if 'public-rehearsal' in k else 'node/bin'
        R.cp(target/'release'/k,r/group/k,True)
    R.cp(probe,r/'node/bin/epb-profile-probe',True)
    f=r/'node/bin/epb-policy-verify-lab';(f.parent/(f.name+'.sha256')).write_text(R.h(f)+'\n')
    R.manifest(r/'node/bin')
    for k in G.PUBLIC_FILES:R.cp(pub/k,r/'node/public'/k)
    R.manifest(r/'node/public')
    for f in (ROOT/'distribution/phase5c/licenses').iterdir():R.cp(f,r/'node/licenses'/f.name)
    # No ordinary wallet command or run operation before the candidate-build result is checked.
    # The shell launcher may only verify the manifest and linked node identity.
    q=r/'epbtc';old=(ROOT/'distribution/phase7d/epbtc').read_text()
    a=old.index('    args=sys.argv[1:]')
    b=old.index('if __name__==',a)
    s=old[:a]+'''    if sys.argv[1:] not in ([],['verify']):raise ValueError("Candidato compilado: arranque y wallet bloqueados hasta validar despliegue")
    os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'node/epb-node.py'),'verify'])
'''+old[b:]
    compile(s,str(q),'exec');q.write_text(s);q.chmod(0o700)
    (r/'LEEME.txt').write_text('CANDIDATO COMPILADO, NO ACTIVADO. epbtc verify únicamente. No importar claves definitivas ni iniciar bitcoind directamente mientras este bloqueo siga vigente. Se verificará primero la identidad y los parámetros. No publicar como red activa.\n')
    R.manifest(r);R.run([str(q),'verify'],timeout=90)
    return r
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--public',type=pathlib.Path,required=True);a.add_argument('--workspace',type=pathlib.Path,default=pathlib.Path.home()/('epb42-build-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')))
    a.add_argument('--jobs',type=int,choices=range(1,9),default=3);x=a.add_mutually_exclusive_group(required=True);x.add_argument('--build-depends',action='store_true');x.add_argument('--depends-toolchain',type=pathlib.Path)
    z=a.parse_args();w=R.new_workspace(z.workspace);log=w/'build.log';r={'schema':'epbtc-cp42-candidate-build-v1','status':'FAIL','stage':'preflight','public_launch':False,'node_started':False,'credentials_used':False,'checks':[]}
    try:
        R.read_manifest(ROOT,'CHECKPOINT_SHA256SUMS');r['environment']=R.preflight(z)
        pub=z.public.expanduser().resolve();p,g=validate_public(pub);r.update(genesis=g['genesis'],profile=g['profile']);R.mark(r,'public_candidate_pow_and_both_possession_proofs_valid')
        r['stage']='candidate_native_build';src=R.prepare_sources(w,pub,log,candidate=True);build,target,probe=R.compile_all(w,src,z,log,candidate=True)
        R.mark(r,'native_candidate_identity_and_consensus_parameters',probe=verify_native(probe,p,g));R.mark(r,'native_fixed_reward_probe_pass')
        r['stage']='candidate_runtime_assembly';runtime=assemble(w,pub,p,g,build,target,probe)
        R.mark(r,'candidate_runtime_manifest_verified_launch_locked')
        r['status']='PASS';r['stage']='candidate_compiled_no_activation'
        print('CANDIDATO COMPILADO (NO INICIADO):',runtime,flush=True)
    except (Exception,KeyboardInterrupt) as e:
        r['error_type']=type(e).__name__;r['error']=str(e).replace(str(w),'<WORKSPACE>').replace(str(pathlib.Path.home()),'<HOME>')[:300]
        print('ETAPA NO COMPLETADA:',r['stage'],r['error'],flush=True)
    finally:
        # No local keys, cookies, logs or chain datadir in this report.
        dst=pathlib.Path.home()/('EPBTC_CP42_BUILD_'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
        G.write(dst,r);print('ENVÍA ÚNICAMENTE:',dst,flush=True)
    return 0 if r['status']=='PASS' else 1
if __name__=='__main__':sys.exit(main())
