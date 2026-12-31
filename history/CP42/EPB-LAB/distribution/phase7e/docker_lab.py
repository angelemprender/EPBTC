#!/usr/bin/env python3
"""Two disposable Docker containers, one private INTERNAL bridge, no port publishing.
User-selected locally installed image; no automatic pull/build, no host network.
"""
import hashlib, ipaddress, json, os, pathlib, secrets, shutil, subprocess, tempfile, time
ROOT=pathlib.Path(__file__).resolve().parent
def run(runtime,image,work):
    if os.getuid()==0:raise RuntimeError('run as ordinary Docker-authorized operator')
    tag='epb7e-'+secrets.token_hex(5);net=tag+'-net';names=[tag+'-a',tag+'-b'];checks=[]
    def ck(ok,label,**kw):
        if not ok:raise RuntimeError(label)
        checks.append({'check':label,'status':'PASS',**kw});print('Docker:',label,flush=True)
    def cmd(*args,timeout=60):
        q=subprocess.run(['docker',*map(str,args)],capture_output=True,text=True,check=True,timeout=timeout)
        return q.stdout.strip()
    def ex(i,*args,detach=False,timeout=90):
        return cmd('exec',*(['-d'] if detach else []),names[i],*args,timeout=timeout)
    def ep(i,*args,detach=False,timeout=90):
        return ex(i,'/app/epbtc',*args,detach=detach,timeout=timeout)
    def waits(f,secs=155):
        end=time.monotonic()+secs
        while time.monotonic()<end:
            try:
                if f():return
            except (ValueError,KeyError,subprocess.SubprocessError):pass
            time.sleep(.6)
        raise RuntimeError('container convergence timeout')
    made_net=False;created=[]
    temporary=None
    try:
        cmd('image','inspect',image)
        temporary=pathlib.Path(tempfile.mkdtemp(dir=work,prefix='docker-'))
        if temporary:
            base=temporary;dirs=[base/'a',base/'b']
            for p in dirs:p.mkdir(mode=0o700)
            cmd('network','create','--internal','--driver','bridge',net);made_net=True
            ck(json.loads(cmd('network','inspect',net))[0]['Internal'] is True,'internal_bridge_no_external_route')
            for i,name in enumerate(names):
                cmd('run','-d','--pull=never','--name',name,'--network',net,'--cap-drop','ALL','--security-opt','no-new-privileges','--user',f'{os.getuid()}:{os.getgid()}',
                    '--mount',f'type=bind,source={runtime},target=/app,readonly','--mount',f'type=bind,source={dirs[i]},target=/state',
                    '--mount',f'type=bind,source={ROOT/"docker-relay.py"},target=/relay.py,readonly',image,'python3','-c','import time; time.sleep(86400)')
                created.append(name)
            infos=[json.loads(cmd('inspect',n))[0] for n in names]
            ips=[x['NetworkSettings']['Networks'][net]['IPAddress'] for x in infos]
            ck(len(set(ips))==2 and all(ipaddress.IPv4Address(x).is_private for x in ips) and all(not x['HostConfig']['PortBindings'] for x in infos),'two_container_private_ip_namespaces_no_published_ports')
            for i in range(2):ep(i,'init','/state/node')
            for i in range(2):
                path=dirs[i]/'peer-pin.json';path.write_bytes((dirs[1-i]/'node/peer.pub.json').read_bytes());path.chmod(0o600)
            ck(hashlib.sha256((dirs[0]/'node/peer.pub.json').read_bytes()).digest()!=hashlib.sha256((dirs[1]/'node/peer.pub.json').read_bytes()).digest(),'distinct_peer_credentials')
            ep(0,'peer-add','/state/node','b','/state/peer-pin.json','dial','127.0.0.1:39655')
            ep(1,'peer-add','/state/node','a','/state/peer-pin.json','accept','127.0.0.1:39655')
            # CP37 refuses private outbound IPs. Fixed relays bridge only this private test network;
            # end-to-end BPQA authentication and encryption still terminate in the two actual nodes.
            ex(1,'python3','/relay.py','B',ips[1],detach=True)
            ex(0,'python3','/relay.py','A',ips[1],detach=True)
            ep(1,'run','/state/node',detach=True);ep(0,'run','/state/node',detach=True)
            def state(i):return json.loads(ep(i,'status','/state/node'))
            def count(i):return sum(1 for p in json.loads(ep(i,'peers','/state/node')) if p.get('version',0)>0)
            waits(lambda:count(0)==count(1)==1)
            ck(True,'actual_core_hybrid_peers_connected_through_internal_bridge')
            ep(0,'mine','/state/node',2,timeout=180)
            waits(lambda:state(0)['blocks']==state(1)['blocks']==2 and state(0)['bestblockhash']==state(1)['bestblockhash'])
            ck(True,'two_blocks_a_to_b')
            ep(1,'mine','/state/node',1,timeout=180)
            waits(lambda:state(0)['blocks']==state(1)['blocks']==3 and state(0)['bestblockhash']==state(1)['bestblockhash'])
            ck(True,'block_b_to_a')
            for i in range(2):ep(i,'network-report','snapshot','--node','/state/node','--out','/state/report.json')
            reports=[json.loads((p/'report.json').read_text()) for p in dirs]
            keys=('height','tip','utxo_commitment','utxo_count','total_polym','genesis','profile')
            ck(all(reports[0][k]==reports[1][k] for k in keys),'independent_utxo_and_tip_match',height=3)
            return {'status':'PASS','checks':checks,'comparison':{k:reports[0][k] for k in keys},'scope':'distinct Docker containers on one physical host, encapsulated loopback via private TCP relays; not Internet'}
    finally:
        cleanup_ok=True
        for n in reversed(created):
            try:cmd('rm','-f',n)
            except Exception:cleanup_ok=False
        if made_net:
            try:cmd('network','rm',net)
            except Exception:cleanup_ok=False
        if cleanup_ok and temporary is not None:shutil.rmtree(temporary)
        if not cleanup_ok:raise RuntimeError('Docker cleanup incomplete; preserved private temporary test directory and named resources')
