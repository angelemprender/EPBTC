#!/usr/bin/env python3
"""Check wrong chain, prune prohibition, private-only startup. Local-only processes."""
import importlib.util,json,pathlib,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('regtest',ROOT/'scripts/test-phase4b3b-regtest.py')
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
E=m.E
out=[]
def passed(name,**kw):
 out.append({'check':name,'status':'PASS',**kw});print(json.dumps(out[-1]),flush=True)
with tempfile.TemporaryDirectory(prefix='epb21-isolation-') as t:
 t=pathlib.Path(t)
 # Not regtest and no public network: explicit no-listen/no-connect.
 non=t/'non';non.mkdir()
 p=subprocess.run([m.BIN/'bitcoind',f'-datadir={non}','-connect=0','-listen=0','-dnsseed=0','-fixedseeds=0','-discover=0','-printtoconsole=1'],capture_output=True,text=True,timeout=20)
 log=p.stdout+p.stderr;(E/'isolation-non-regtest.log').write_text(log)
 assert p.returncode!=0 and ('CP21 is private regtest only' in log or 'EPB LAB does not support public Bitcoin chains' in log),log
 passed('non_regtest_start_rejected')
 n=m.Node(t,'prune')
 try:
  assert not n.start(extra=('-prune=550',),expect_fail=True)
  log=(E/'prune-1.log').read_text();assert 'pruning disabled' in log,log
  passed('pruning_rejected_parent_blocks_required')
 finally:n.stop()
 old=m.Node(t,'old');newbin=old.bin
 try:
  old.bin=ROOT/'.build/phase4b3b/cp16-bin'
  if not old.bin.is_dir():old.bin=ROOT/'.build/epb-core-lab/bin'
  assert old.start()
  old_gen=old.tip();assert old_gen=='3a82df62667c5478fc77a9c6a606a9eaa065079cd1330e68ece082d36e5c9af9'
  old.stop();old.bin=newbin
  assert not old.start(expect_fail=True)
  log=(E/'old-2.log').read_text()
  assert 'Invalid network magic number' in log,log
  passed('cp21_rejects_cp16_datadir_network_magic',cp16_genesis=old_gen,cp21_genesis=m.GEN)
  # Only inside the disposable fixture directory, move the peer cache aside
  # to independently exercise the blockchain identity guard.
  for peer in old.dir.rglob('peers.dat'):peer.rename(peer.with_suffix('.cp16-test'))
  assert not old.start(expect_fail=True)
  log=(E/'old-3.log').read_text()
  assert 'genesis' in log.lower() and ('incorrect' in log.lower() or 'mismatch' in log.lower()),log
  passed('cp21_rejects_cp16_block_index_genesis')
 finally:old.stop()
(E/'isolation-results.json').write_text(json.dumps({'status':'PASS','checks':out},indent=2)+'\n')
