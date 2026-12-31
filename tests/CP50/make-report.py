import json, pathlib, hashlib, datetime, re, shutil, tomllib, zipfile
P=pathlib.Path
base=P('.cp50-baseline')
cand=P('.cp50-hardening')
dest=P('.cp50-deliverable')
prev=P('/mnt/data/EPBTC_CP49_EVALUACION_COMPLEMENTARIA.json')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_text())
c={x['algorithm']:x for x in read(cand/'public-fixtures.json')['cases']}
b={x['algorithm']:x for x in read(base/'public-fixtures.json')['cases']}
o={x['algorithm']:x for x in read(cand/'old-verifies-new.json')['cases']}
n={x['algorithm']:x for x in read(cand/'new-verifies-old.json')['cases']}
bpqa_log=(cand/'bpqa-entropy.log').read_text()
sidecar_log=(cand/'sidecar-entropy.log').read_text()
entropy={'ML-DSA-65':'test ml_dsa::cp50_entropy_tests::cp50_entropy_failure_returns_error ... ok' in bpqa_log,
'ML-DSA-87':'test ml_dsa87::cp50_entropy_tests::cp50_entropy_failure_returns_error ... ok' in sidecar_log,
'SLH-DSA-SHAKE-128f':'test slh_dsa::cp50_entropy_tests::cp50_entropy_failure_returns_error ... ok' in bpqa_log}
algorithms=[]
for alg,pk,sig in [('ML-DSA-65',1952,3309),('ML-DSA-87',2592,4627),('SLH-DSA-SHAKE-128f',32,17088)]:
  a,old,ov,nv=c[alg],b[alg],o[alg],n[alg]
  assert not old['same_message_signatures_differ'], alg
  controls={
    'fresh_randomness_observed_same_key_message':a['same_message_signatures_differ'],
    'public_key_and_signature_lengths_preserved': all(x['public_key_len']==pk and x['signature_a_len']==sig and x['signature_b_len']==sig for x in [a,old]),
    'old_verifier_accepts_both_new_signatures':ov['valid_a'] and ov['valid_b'],
    'new_verifier_accepts_old_signature':nv['valid_a'] and nv['valid_b'],
    'cross_version_rejects_altered_message_and_signature_in_both_directions':all(x['altered_message_rejected'] and x['altered_signature_rejected'] for x in [ov,nv]),
    'synthetic_entropy_failure_returns_error_no_signature':entropy[alg],
  }
  algorithms.append({'algorithm':alg,'public_key_bytes':pk,'signature_bytes':sig,'baseline_control_same_key_message_equal':not old['same_message_signatures_differ'],'checks':{k:'PASS' if v else 'FAIL' for k,v in controls.items()},'raw_old_verifies_new':ov,'raw_new_verifies_old':nv})
count=sum(1 for a in algorithms for s in a['checks'].values() if s=='PASS')
assert count==18,(count,algorithms)
e=dest/'evidence'; e.mkdir(exist_ok=True)
for src,out in [(base/'build.log','baseline-build.log'),(cand/'build.log','candidate-build.log'),(cand/'bpqa-entropy.log','bpqa-entropy.log'),(cand/'sidecar-entropy.log','sidecar-entropy.log'),(base/'public-fixtures.json','baseline-public-fixtures.json'),(cand/'public-fixtures.json','candidate-public-fixtures.json'),(cand/'old-verifies-new.json','old-verifies-new.json'),(cand/'new-verifies-old.json','new-verifies-old.json')]:
  shutil.copyfile(src,e/out)
# Exclude the laboratory harness from product patch; explicit source hash separately.
paths=re.findall(r'^--- a/(.+)$',(dest/'CP50.patch').read_text(),re.M)
report={
 'checkpoint':'CP50',
 'project':'EPBTC / BPQA 0.2.0',
 'completed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'verdict':'PASS_TARGETED_SIGNING_HARDENING_LAB_ONLY',
 'prior':{'CP49_report_sha256':sha(prev),'CP46_CP48_successful_functional_cases':180,'CP49_product_controls_pass':19,'note':'Historical observations and tests are separate; do not treat them as a full retest of CP50.'},
 'scope':'Independent offline builds, disposable synthetic keys and messages, targeted signing interoperability and failure handling; no production keys, mining, live node, public network or consensus modifications.',
 'environment':{'toolchain':'Rust 1.100.1','build':'release; --offline --locked','reference_source_hashes_match_CP49':True,'package_identities_unchanged':{'BPQA_workspace':93,'sidecar':75},'cloud_upload':False,'production_changes':False},
 'implementation':{'ML-DSA-65_and_87':'ml-dsa 0.1.3 expanded_key().sign_randomized with getrandom::SysRng; original empty context; errors propagated as CryptoFailure','SLH-DSA-SHAKE-128f':'slh-dsa 0.2.0 try_sign_with_context with 16-byte system randomizer stored in application-owned Zeroizing buffer; original empty context; entropy failure returns Randomness','deterministic_fallback':False,'unchanged':'verification, key derivation, keygen, KEM, transport, consensus, genesis, wallet and node state. No new dependency versions.'},
 'algorithms':algorithms,
 'counts':{'targeted_grouped_checks_pass':count,'targeted_grouped_checks_fail':18-count,'baseline_classification_controls_not_scored':3,'note':'6 grouped checks per algorithm; two distinct candidate signatures verified by each old verifier; repeated identical baseline signatures count once per algorithm; negative tests grouped; no inflation by per-assertion counts.'},
 'source_patch_verification':{'status':'PASS','modified_paths':len(paths),'patch_applied_to_pristine_copy_byte_identical_to_candidate':True,'before_after_sha256':{f:{'baseline':sha(base/f),'candidate':sha(cand/f)} for f in paths}},
 'evidence_sha256':{str(p.relative_to(dest)):sha(p) for p in sorted([*e.iterdir(),dest/'CP50.patch',dest/'epb-cp50-compat.rs'])},
 'binary_sha256':{'baseline_lab':sha(base/'target/release/epb-cp50-compat'),'candidate_lab':sha(cand/'target/release/epb-cp50-compat')},
 'limitations':['Hedged signing is a defense-in-depth choice and the previous deterministic mode is permitted, not evidence of a proven exploit.','No FIPS certification, physical side-channel testing, validated RBG or quantum resource estimate.','Injected failure is synthetic and applies to signing, not an actual OS failure or to key generation or encapsulation.','Complete cleanup of dependency intermediates and short-lived RNG state in unchanged routes remains unverified.','Targeted provider-level compatibility does not establish full node/wallet integration or production readiness of CP50. No rollout performed.','Public-network deployment testing deferred by operator.'],
 'references':[{'name':'NIST FIPS 204, section 3.4','url':'https://csrc.nist.gov/pubs/fips/204/final'},{'name':'NIST FIPS 205, section 9.2','url':'https://csrc.nist.gov/pubs/fips/205/final'}]
}
out=P('/mnt/data/EPBTC_CP50_RESULTADOS.json')
out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
shutil.copyfile(out,dest/out.name)
# No report generator in release archive, only harness and evidence.
items=[p for p in sorted(dest.rglob('*')) if p.is_file() and p.name not in ['make-report.py','SHA256SUMS']]
(dest/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(dest)}\n' for p in items))
zipname=P('/mnt/data/EPBTC_CP50_ENDURECIMIENTO.zip')
with zipfile.ZipFile(zipname,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in [*items,dest/'SHA256SUMS']:
  z.write(p,arcname=str(p.relative_to(dest)))
with zipfile.ZipFile(zipname) as z:
 assert z.testzip() is None
 for line in z.read('SHA256SUMS').decode().splitlines():
  s,f=line.split('  ',1);assert hashlib.sha256(z.read(f)).hexdigest()==s
print('Verified deliverables:',out,zipname,zipname.stat().st_size)
print(json.dumps(report['counts']))
