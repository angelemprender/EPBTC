//! CP38: isolated, disposable cryptographic fixtures only. No wallet or node.
use bpqa_contracts::{KemProvider, SignatureProvider};
use bpqa_modules_classical::{DhKemProvider, Ed25519Provider};
use bpqa_modules_pqc::MlKemProvider;
use epb_sidecar::policy_v2::Suite;
use serde_json::{json, Value};
use std::time::Instant;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
fn ns(t: Instant) -> u64 {
    t.elapsed().as_nanos().min(u64::MAX as u128) as u64
}
fn stats(mut a: Vec<u64>) -> Value {
    a.sort_unstable();
    let n = a.len();
    json!({"samples":n,"min_ns":a[0],"median_ns":a[(n-1)/2],
           "p95_ns":a[(n*95).div_ceil(100)-1],"max_ns":a[n-1],"raw_ns":a})
}
fn signature(p: &dyn SignatureProvider, label: &str, n: usize) -> Result<Value, String> {
    let mut keygen = vec![];
    let mut sign = vec![];
    let mut verify = vec![];
    let mut fixture = Value::Null;
    let mut sizes = (0, 0);
    // Warm-up excluded. Each sample uses a new disposable keypair.
    for i in 0..=n {
        let msg = format!("EPBTC/CP38/DISPOSABLE/signature/{label}/{i}");
        let t = Instant::now();
        let k = p.generate_keypair().map_err(|_| "signature keygen")?;
        let a = ns(t);
        let t = Instant::now();
        let sig = p.sign(&k.secret_key, msg.as_bytes()).map_err(|_| "sign")?;
        let b = ns(t);
        let t = Instant::now();
        p.verify(&k.public_key, msg.as_bytes(), &sig)
            .map_err(|_| "verify")?;
        let c = ns(t);
        if i > 0 {
            keygen.push(a);
            sign.push(b);
            verify.push(c);
        }
        if i == n {
            let mut changed = msg.as_bytes().to_vec();
            changed[0] ^= 1;
            if p.verify(&k.public_key, &changed, &sig).is_ok() {
                return Err("changed message accepted".into());
            }
            let mut changed_sig = sig.clone();
            changed_sig[0] ^= 1;
            if p.verify(&k.public_key, msg.as_bytes(), &changed_sig)
                .is_ok()
            {
                return Err("changed signature accepted".into());
            }
            sizes = (k.public_key.len(), sig.len());
            fixture = json!({"public_key_hex":hex(&k.public_key),"message_hex":hex(msg.as_bytes()),
                             "signature_hex":hex(&sig)});
        }
    }
    Ok(
        json!({"algorithm":label,"keygen":stats(keygen),"sign":stats(sign),"verify":stats(verify),
        "public_key_bytes":sizes.0,"signature_bytes":sizes.1,
        "altered_message_rejected":true,"altered_signature_rejected":true,"public_fixture":fixture}),
    )
}
fn kem(p: &dyn KemProvider, label: &str, n: usize) -> Result<Value, String> {
    let mut keygen = vec![];
    let mut enc = vec![];
    let mut dec = vec![];
    let mut sizes = (0, 0, 0);
    for i in 0..=n {
        let t = Instant::now();
        let k = p.generate_keypair().map_err(|_| "KEM keygen")?;
        let a = ns(t);
        let t = Instant::now();
        let e = p.encapsulate(&k.public_key).map_err(|_| "encapsulation")?;
        let b = ns(t);
        let t = Instant::now();
        let d = p
            .decapsulate(&k.secret_key, &e.ciphertext)
            .map_err(|_| "decapsulation")?;
        let c = ns(t);
        if e.shared_secret.expose_secret() != d.expose_secret() {
            return Err("KEM roundtrip mismatch".into());
        }
        if i > 0 {
            keygen.push(a);
            enc.push(b);
            dec.push(c);
        }
        sizes = (
            k.public_key.len(),
            e.ciphertext.len(),
            d.expose_secret().len(),
        );
    }
    Ok(
        json!({"algorithm":label,"keygen":stats(keygen),"encapsulate":stats(enc),"decapsulate":stats(dec),
        "public_key_bytes":sizes.0,"ciphertext_bytes":sizes.1,"shared_secret_bytes":sizes.2,
        "all_roundtrips_match":true}),
    )
}
fn run() -> Result<Value, String> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let n = match args.as_slice() {
        [] => 20,
        [x] => x.parse::<usize>().map_err(|_| "sample count")?,
        _ => return Err("usage: epb-crypto-benchmark-rehearsal [samples 3..100]".into()),
    };
    if !(3..=100).contains(&n) {
        return Err("sample count outside 3..100".into());
    }
    let mut signatures = vec![signature(&Ed25519Provider::new(), "Ed25519", n)?];
    for (s, label) in [
        (Suite::MlDsa, "ML-DSA-65"),
        (Suite::SlhDsa, "SLH-DSA-SHAKE-128f"),
        (Suite::MlDsa87, "ML-DSA-87"),
    ] {
        let row = signature(s.provider().as_ref(), label, n)?;
        let (pk, sig) = s.lengths();
        if row["public_key_bytes"] != json!(pk) || row["signature_bytes"] != json!(sig) {
            return Err("signature lengths disagree with registry".into());
        }
        signatures.push(row);
    }
    let kems = vec![
        kem(&DhKemProvider::new(), "X25519/DH-KEM", n)?,
        kem(&MlKemProvider::new(), "ML-KEM-768", n)?,
    ];
    Ok(
        json!({"status":"PASS","scope":"disposable provider-level local operations; not quantum attack or certification",
        "clock":"monotonic wall-clock nanoseconds","warmup_per_algorithm":1,"samples_per_algorithm":n,
        "signatures":signatures,"kems":kems}),
    )
}
fn main() {
    match run() {
        Ok(v) => println!("{}", v),
        Err(e) => {
            eprintln!("CP38: {e}");
            std::process::exit(1);
        }
    }
}
