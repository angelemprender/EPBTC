#!/usr/bin/env python3
"""Offline acceptance review of the two Mint 3C result archives; no nodes or network."""
import argparse
import collections
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'reference'))
sys.path.insert(0,str(ROOT/'scripts'))
from monetary import allocate
from phase3c_native import has_transition
spec=importlib.util.spec_from_file_location('observer_reference',ROOT/'scripts/test-epb-replay.py')
obsref=importlib.util.module_from_spec(spec);spec.loader.exec_module(obsref)
EXPECTED_PREFLIGHT={'integridad_paquete','plataforma','espacio_disponible','compatibilidad_binaria','pyzmq','UNIX','NETLINK','TCPv4','TCPv6'}
EXPECTED_CHECKS={
'three_independent_nodes_two_authenticated_links_three_read_only_observers',
'native_unix_0600_and_both_zmq_transports_configured_on_each_node',
'three_observers_reconcile_without_adapter_and_mature_history',
'natural_three_node_reorg_crosses_suite3_activation_observers_agree',
'original_migration_parent_child_reconfirmed_after_height_change',
'native_tcp_and_unix_zmq_order_across_both_reorgs',
'natural_reorg_crosses_retirement_evicts_old_creation_and_descendant_all_nodes',
'real_zmq_adapter_triggers_unix_refresh_before_poll_fallback',
'three_suite_mixed_payment_miner_C_no_observer_dependency_then_observer_catches_up',
'canonical_full_chain_monetary_audit_every_reward_fee_and_utxo_amount',
'original_bitcoin_private_regtest_distinct_genesis_and_bidirectional_block_rejection',
'independent_final_proofs_journals_and_verifychain_all_three_nodes',
'clean_shutdown_all_nodes_observers_and_no_external_peers',
}
def sha(b):return hashlib.sha256(b).hexdigest()
def verify_zip(path, prefix=''):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        assert len(names)==len(set(names)) and z.testzip() is None
        assert all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts and not n.endswith('/') for n in names)
        manifest=prefix+'SHA256SUMS'
        seen=set()
        for row in z.read(manifest).decode().splitlines():
            h,name=row.split('  ',1);name=prefix+name
            assert name not in seen and sha(z.read(name))==h,name
            seen.add(name)
        assert seen==set(names)-{manifest}
        return {n.removeprefix(prefix):z.read(n) for n in names},len(seen)
def main():
    if not __debug__:raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('preflight','run','package','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    pre,pn=verify_zip(a.preflight);run,rn=verify_zip(a.run);pkg,bn=verify_zip(a.package,'EPBTC_MINT_3C/')
    report={'status':'PASS','checks':[],'received_archives':{x.name:sha(x.read_bytes()) for x in (a.preflight,a.run)},'mint_package_sha256':sha(a.package.read_bytes())}
    def passed(name,**details):
        report['checks'].append({'name':name,'status':'PASS',**details});print(name,'PASS',details,flush=True)
    passed('zip_crc_complete_sha256_manifests',preflight_entries=pn,run_entries=rn,package_entries=bn)
    j=lambda name:json.loads(run[name])
    preflight=json.loads(pre['RESUMEN.json']);summary=j('RESUMEN.json')
    for x,mode,status in ((preflight,'preflight','PREFLIGHT_PASS'),(summary,'run','PASS')):
        assert x['phase']=='3C' and x['source_checkpoint']==15 and x['mode']==mode and x['status']==status
        assert x['platform']=='Linux' and x['arch']=='x86_64'
        assert len(x['preflight'])==9 and {v['check'] for v in x['preflight']}==EXPECTED_PREFLIGHT and all(v['status']=='PASS' for v in x['preflight'])
        assert next(v['detail'] for v in x['preflight'] if v['check']=='integridad_paquete')==f'{bn} archivos verificados'
    assert preflight['preflight']==summary['preflight'] and summary['offline_default_route_check'] is True
    assert {(v['name'],v['exit']) for v in summary['tests']}=={('helper-tests',0),('native',0)}
    assert 'Ran 6 tests' in run['helper-tests.log'].decode() and run['helper-tests.log'].decode().strip().endswith('OK')
    passed('mint_native_preflight_and_helper_checks',preflight_passed=9,helper_tests=6,platform=summary['platform'],python=summary['python'],libc=summary['libc'])
    result=j('native/result.json');d=result['details']
    assert result['status']=='PASS' and result['not_production'] is True
    assert len(result['checks'])==13 and {v['name'] for v in result['checks']}==EXPECTED_CHECKS and all(v['status']=='PASS' for v in result['checks'])
    assert [json.loads(x) for x in run['native.log'].decode().splitlines()]==result['checks']
    assert summary['acceptance']['checks']==13 and summary['acceptance']['native_event_paths']==20 and summary['acceptance']['binaries']==d['binaries']
    assert d['observer_transport']=='native UNIX IPC, ZMQ TCP and UNIX, real notification adapter'
    assert d['live_nodes']==3 and d['authenticated_link_pairs']==2 and d['no_public_peers'] is True and d['node_and_bridge_pids_unchanged'] is True
    passed('native_13_checks_match_raw_execution_log',native_checks=13,nodes=3,tunnel_pairs=2)
    inventory=json.loads(pkg['EPB-LAB/evidence/phase3c-preparation/binary-inventory.json'])
    hashes={v['path']:sha(pkg['EPB-LAB/'+v['path']]) for v in inventory['binaries']}
    assert len(hashes)==8 and all(hashes[v['path']]==v['sha256'] for v in inventory['binaries'])
    expected={
       'node':'.build/epb-core-lab/bin/bitcoind',
       'worker':'.build/epb-sidecar-target/release/epb-policy-verify-lab',
       'tunnel':'.build/epb-sidecar-target/release/epb-tunnel-lab',
       'observer_native':'.build/epb-sidecar-target/release/epb-sidecar',
       'signer':'.build/epb-sidecar-target/release/epb-policy-test-signer',
       'original_bitcoin':'.build/bitcoin-baseline/bin/bitcoind',
    }
    assert {k:hashes[v] for k,v in expected.items()}==d['binaries']
    # CP15 provenance: validate every original file inside the delivered package.
    cp15=pkg['EPB-LAB/CHECKPOINT_SHA256SUMS'].decode().splitlines()
    for line in cp15:
        h,rel=line.split('  ',1)
        assert sha(pkg['EPB-LAB/'+rel.removeprefix('./')])==h
    passed('exact_cp15_and_binary_provenance',cp15_files=len(cp15),package_binaries=len(hashes),execution_binary_hashes=len(expected))
    audit=j('native/monetary-audit.json');blocks=audit['blocks']
    assert audit['status']=='PASS' and [v['height'] for v in blocks]==list(range(1,273)) and len({v['block'] for v in blocks})==272
    sums=collections.Counter()
    for r in blocks:
        expected=allocate(r['height'],r['fees'])
        assert r['creator']==expected.creator_periodic and r['custodian']==expected.custodian and r['initial']==expected.creator_initial
        assert r['miner_total']==expected.miner_total and r['issuance']==expected.issuance
        for k in ('creator','custodian','initial','fees','miner_total','issuance'):sums[k]+=r[k]
    assert dict(sums)==audit['totals_polym']==d['monetary_totals_polym']
    assert sums['issuance']==audit['utxo_amount_polym']==d['utxo_amount_polym']==2408640000000
    assert sums['fees']==100000 and sums['miner_total']-sums['fees']+sums['creator']+sums['custodian']+sums['initial']==sums['issuance']
    assert audit['utxos']==d['utxos']==834 and d['final_height']==272 and d['final_tip']==blocks[-1]['block']
    assert summary['acceptance']['utxos']==834 and summary['acceptance']['final_height']==272
    passed('recalculated_272_reward_rows',totals_polym=dict(sums),utxos=audit['utxos'])
    event_paths=collections.defaultdict(list)
    for line in run['native/zmq-events.jsonl'].splitlines():
        event=json.loads(line);key=(event.pop('node'),event.pop('transport'));event_paths[key].append(event)
    assert set(event_paths)=={(n,t) for n in ('A','B','C') for t in ('tcp','unix')}
    # Reconstruct the whole chain along each path, not just event subsequences.
    chain=[v['block'] for v in blocks];path_details=[]
    for key,events in sorted(event_paths.items()):
        stack=[];connects=disconnects=0
        for e in events:
            if e.get('kind')=='C':stack.append(e['hash']);connects+=1
            if e.get('kind')=='D':assert stack.pop()==e['hash'];disconnects+=1
        assert stack==chain
        path_details.append({'node':key[0],'transport':key[1],'records':len(events),'connects':connects,'disconnects':disconnects,'canonical_blocks':len(stack)})
    for n in ('A','B','C'):assert event_paths[n,'tcp']==event_paths[n,'unix']
    labels={'initial_history':6,'activation_reorg':4,'retirement_reorg':4,'last_block':6}
    ver=d['native_event_verification'];assert set(ver)==set(labels)
    for label,count in labels.items():
        rows=ver[label];assert len(rows)==count and len({(x['node'],x['transport']) for x in rows})==count
        for row in rows:
            expected=[tuple(p) for p in row['expected']]
            assert [x[1] for x in expected]==(['D','D','C','C','C'] if label.endswith('_reorg') else ['C'])
            records=event_paths[row['node'],row['transport']][:row['records_received']]
            assert has_transition(records,expected,row['tip'])
            if label=='activation_reorg':
                assert expected[2:]==[(x,'C') for x in chain[249:252]]
            if label=='retirement_reorg':
                assert expected[2:]==[(x,'C') for x in chain[268:271]]
    passed('reconstructed_canonical_chain_from_all_six_zmq_paths',records=sum(map(len,event_paths.values())),stage_path_checks=sum(labels.values()),paths=path_details)
    assert d['activation_reorg']['ancestor']==249 and d['retirement_reorg']['ancestor']==268
    assert all(d['activation_reorg'][x] and all(d['activation_reorg'][x].values()) and len(d['activation_reorg'][x])==2 for x in ('resurrected_A','resurrected_B'))
    seq=j('native/observations.json');by_label={x['label']:{v['node']:v for v in x['nodes']} for x in seq}
    assert len(seq)==10==len(by_label)
    genesis=d['separate_network']['epb_genesis'];count=0
    for item in seq:
        roots=set()
        for node in item['nodes']:
            proof=node['proof'];assert obsref.verify_proof(proof)==node['root']
            assert bytes(proof['genesis']).hex()==genesis and bytes(proof['header']['hash']).hex()==node['tip'] and proof['header']['height']==node['height']
            roots.add(node['root']);count+=1
        assert len(roots)==1
    assert count==24
    for n in ('A','B','C'):
        last=by_label['after_observer_restart'][n]
        assert last['height']==272 and last['tip']==d['final_tip'] and last['root']==d['observer_root']
    assert all(by_label['after_activation_reorg'][n]['tip']==chain[251] for n in ('A','B','C'))
    assert all(by_label['after_retirement_reorg'][n]['tip']==chain[270] for n in ('A','B','C'))
    for n in ('A','B'):
        assert by_label['after_activation_reorg'][n]['change']['known_ancestor']==249
        assert by_label['after_retirement_reorg'][n]['change']['known_ancestor']==268
    assert d['proof_count_final']==summary['acceptance']['proofs']==24
    passed('archived_observation_merkle_proofs',snapshot_proofs_rechecked=count,final_proofs_reported_by_runtime=24,final_root=d['observer_root'])
    with tempfile.TemporaryDirectory(prefix='epb-review-') as temp:
        for n in ('A','B','C'):
            pth=Path(temp)/(n+'.jsonl');pth.write_bytes(run[f'native/audit-{n}.jsonl'])
            assert obsref.verify_journal(pth,genesis,d['final_tip'],d['observer_root'])==d['journal_details'][n]
    passed('journal_hash_chains_recomputed',entries={n:x['entries'] for n,x in d['journal_details'].items()})
    ad=d['native_adapter'];adrows=[json.loads(x) for x in run['native/adapter-B.log'].splitlines()]
    assert ad['result'] in adrows and ad['result']['changed'] is True and ad['result']['known_ancestor']==271
    assert bytes(ad['result']['previous_tip']).hex()==chain[270] and bytes(ad['result']['tip']).hex()==chain[271]
    assert 0<=ad['elapsed_since_before_payment_seconds']<100<ad['fallback_seconds']==120
    passed('actual_adapter_log_matches_event_observation',scenario_seconds=ad['elapsed_since_before_payment_seconds'],fallback_seconds=120)
    for n in ('A','B','C'):
        log=run[f'native/{n}-1.log'].decode()
        last=re.findall(r'UpdateTip: new best=([0-9a-f]{64}) height=(\d+)',log)[-1]
        assert last==(d['final_tip'],'272') and 'Verification: checked last 272 blocks at level 4' in log
        assert 'Verification: no coin database inconsistencies' in log and log.rstrip().endswith('Shutdown done')
    stock=run['native/D-stock-bitcoin-offline-1.log'].decode()
    assert 'prev-blk-not-found' in stock and 'prev-blk-not-found' in run['native/A-1.log'].decode()
    assert stock.rstrip().endswith('Shutdown done') and d['separate_network']['stock_genesis']!=genesis
    assert d['separate_network']['stock_reject_epb_block']==d['separate_network']['epb_reject_stock_block']=='prev-blk-not-found'
    for n in ('a','c'):
        for side in ('initiator','responder'):
            log=run[f'native/bridge-{n}-{side}.log'].decode()
            assert log.count('authenticated session established')==log.count('authenticated session closed')==(1 if n=='a' else 3)
    passed('node_logs_confirm_final_tip_verifychain_and_shutdown',epb_nodes=3,isolated_original_bitcoin=1,bridge_processes=4)
    report['scope']='Offline validation of returned evidence; not an independent recreation of the Mint run, not a public-network/security audit. Final 24 proofs are runtime reports; 24 milestone proofs were separately archived and rechecked.'
    a.output.write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
