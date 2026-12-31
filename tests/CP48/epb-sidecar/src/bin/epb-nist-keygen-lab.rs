use bpqa_contracts::{KemProvider, SignatureProvider, SecretBytes};
use bpqa_modules_pqc::{MlDsaProvider, MlKemProvider};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
#[path = "../ml_dsa87.rs"]
mod ml_dsa87;
fn unhex(s: &str) -> Vec<u8> {
    assert!(s.len()%2==0);
    (0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).unwrap()).collect()
}
fn hex(v: &[u8]) -> String {v.iter().map(|b|format!("{:02x}",b)).collect()}
fn main() {
    let mut args=std::env::args();
    args.next();
    let fixture=std::fs::read(args.next().unwrap()).unwrap();
    let data: Value=serde_json::from_slice(&fixture).unwrap();
    let mut cases=vec![];
    let p65=MlDsaProvider::new(); let p87=ml_dsa87::MlDsa87Provider::new(); let pkem=MlKemProvider::new();
    let mut seen=std::collections::HashSet::new();
    for case in data["keygen"].as_array().unwrap() {
        let alg=case["algorithm"].as_str().unwrap();
        let tg=case["tgId"].as_u64().unwrap(); let tc=case["tcId"].as_u64().unwrap();
        assert!(seen.insert((alg,tg,tc)));
        let seed=SecretBytes::new(unhex(case["seed"].as_str().unwrap())).unwrap();
        let (result,provider)=match alg {
            "ML-DSA-65"=>(p65.public_key(&seed),p65.descriptor()),
            "ML-DSA-87"=>(p87.public_key(&seed),p87.descriptor()),
            "ML-KEM-768"=>(pkem.public_key(&seed),pkem.descriptor()),
            _=>panic!("unsupported")
        };
        let expected=case["public_key_sha256"].as_str().unwrap();
        let expected_len=case["public_key_len"].as_u64().unwrap() as usize;
        let row=match result {
            Ok(pk)=>{
                let digest=hex(&Sha256::digest(&pk));
                let valid=match alg {"ML-DSA-65"=>p65.validate_public_key(&pk),"ML-DSA-87"=>p87.validate_public_key(&pk),"ML-KEM-768"=>pkem.validate_public_key(&pk),_=>unreachable!()};
                json!({"algorithm":alg,"tgId":tg,"tcId":tc,"provider":provider.provider_id,"version":provider.implementation_version,"expected_public_key_sha256":expected,"observed_public_key_sha256":digest,"expected_len":expected_len,"observed_len":pk.len(),"public_key_validation":valid.is_ok(),"status":if digest==expected && pk.len()==expected_len && valid.is_ok(){"PASS"}else{"FAIL"}})
            },
            Err(e)=>json!({"algorithm":alg,"tgId":tg,"tcId":tc,"provider":provider.provider_id,"status":"ERROR","error":e.to_string()})
        };
        cases.push(row);
    }
    println!("{}",serde_json::to_string_pretty(&json!({"scope":"CP48: original BPQA provider public-key derivation against public NIST keyGen vectors; SHA-256 comparison of exact public key encodings; not full keyGen validation","fixture_sha256":hex(&Sha256::digest(&fixture)),"nist_commit":data["nist_commit"],"datasets":data["datasets"],"cases":cases})).unwrap());
    if cases.iter().any(|c|c["status"]!="PASS") {std::process::exit(1)}
}
