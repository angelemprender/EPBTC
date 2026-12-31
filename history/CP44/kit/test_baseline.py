"""Independent regtest compatibility test; NOT EPBTC consensus or public networking."""
import importlib.util,json,pathlib,subprocess,tempfile,socket,time,secrets,struct,sys
P=pathlib.Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('miner',P/'overlay/cp44.py');M=importlib.util.module_from_spec(sp);sp.loader.exec_module(M)
B=pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='cp44-regtest-') as d:
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    base=[str(B/'bitcoin-cli'),'-regtest','-datadir='+d,'-rpcconnect=127.0.0.1','-rpcport='+str(port)]
    def raw(*args):
        return subprocess.run(base+list(map(str,args)),check=True,text=True,capture_output=True,timeout=45).stdout.strip()
    def rpc(*args):
        x=raw(*args);return json.loads(x) if x else None
    q=subprocess.Popen([str(B/'bitcoind'),'-regtest','-datadir='+d,'-server=1','-listen=0','-connect=0','-rpcbind=127.0.0.1','-rpcport='+str(port),'-fallbackfee=0.0002','-printtoconsole=0'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:rpc('getblockchaininfo');break
            except subprocess.CalledProcessError:time.sleep(.2)
        else:raise RuntimeError('regtest did not start')
        rpc('createwallet','cp44-test')
        src=raw('getnewaddress','','bech32');dst=raw('getnewaddress','','bech32')
        rpc('generatetoaddress',101,src)
        txid=raw('sendtoaddress',dst,'1.25')
        t=rpc('getblocktemplate',json.dumps({'rules':['segwit','taproot']}))
        assert txid in [x['txid'] for x in t['transactions']] and any(x['hash']!=x['txid'] for x in t['transactions'])
        scripts={'miner':bytes.fromhex(rpc('getaddressinfo',src)['scriptPubKey']),'creator':b'\x51','custodian':b'\x52'}
        prefix,body,goal=M.make_block(t,scripts,secrets.token_bytes(8),False)
        assert rpc('getblocktemplate',json.dumps({'mode':'proposal','data':(prefix+bytes(4)+body).hex()})) is None
        n=M.run_nonce(prefix,goal,0,1000,2,P/'overlay/epb-genesis-mine');assert n is not None
        header=prefix+struct.pack('<I',n)
        assert raw('submitblock',(header+body).hex()) in ('','null')
        bh=M.h256(header)[::-1].hex()
        assert raw('getblockhash',102)==bh and txid in rpc('getblock',bh)['tx']
        print('PASS: witness transaction included, BIP22 checked, actual SHA256d nonce, Core accepted block 102')
        t=rpc('getblocktemplate',json.dumps({'rules':['segwit','taproot']}));assert t['transactions']==[]
        prefix,body,goal=M.make_block(t,scripts,secrets.token_bytes(8),False)
        assert rpc('getblocktemplate',json.dumps({'mode':'proposal','data':(prefix+bytes(4)+body).hex()})) is None
        print('PASS: empty template proposal')
    finally:
        try:raw('stop')
        except Exception:q.terminate()
        q.wait(timeout=30)
