use bpqa_contracts::SignatureProvider;
use bpqa_modules_pqc::{MlDsaProvider, SlhDsaProvider};
use serde_json::{json,Value};
#[path="../ml_dsa87.rs"] mod ml_dsa87;
fn hex(x:&[u8])->String{x.iter().map(|b|format!("{b:02x}")).collect()}
fn from_hex(s:&str)->Vec<u8>{
    assert!(s.len()%2==0);
    (0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).unwrap()).collect()
}
fn provider(a:&str)->Box<dyn SignatureProvider>{
    match a {
        "ML-DSA-65"=>Box::new(MlDsaProvider::new()),
        "ML-DSA-87"=>Box::new(ml_dsa87::MlDsa87Provider::new()),
        "SLH-DSA-SHAKE-128f"=>Box::new(SlhDsaProvider::new()),
        _=>panic!("unsupported fixture algorithm"),
    }
}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    let mut rows=vec![];
    match args[1].as_str(){
        "emit"=>{
            for alg in ["ML-DSA-65","ML-DSA-87","SLH-DSA-SHAKE-128f"]{
                let p=provider(alg);
                let k=p.generate_keypair().unwrap();
                let msg=format!("CP50 disposable public compatibility test {alg}").into_bytes();
                let a=p.sign(&k.secret_key,&msg).unwrap();
                let b=p.sign(&k.secret_key,&msg).unwrap();
                rows.push(json!({"algorithm":alg,"public_key":hex(&k.public_key),"message":hex(&msg),
                    "signature_a":hex(&a),"signature_b":hex(&b),"same_message_signatures_differ":a!=b,
                    "public_key_len":k.public_key.len(),"signature_a_len":a.len(),"signature_b_len":b.len()}));
            }
        },
        "verify"=>{
            let fixtures:Value=serde_json::from_slice(&std::fs::read(&args[2]).unwrap()).unwrap();
            for f in fixtures["cases"].as_array().unwrap(){
                let alg=f["algorithm"].as_str().unwrap();
                let p=provider(alg);
                let pk=from_hex(f["public_key"].as_str().unwrap());
                let msg=from_hex(f["message"].as_str().unwrap());
                let a=from_hex(f["signature_a"].as_str().unwrap());
                let b=from_hex(f["signature_b"].as_str().unwrap());
                let mut altered=msg.clone();altered[0]^=1;
                let mut altered_sig=a.clone();altered_sig[0]^=1;
                rows.push(json!({"algorithm":alg,"valid_a":p.verify(&pk,&msg,&a).is_ok(),
                    "valid_b":p.verify(&pk,&msg,&b).is_ok(),
                    "altered_message_rejected":p.verify(&pk,&altered,&a).is_err(),
                    "altered_signature_rejected":p.verify(&pk,&msg,&altered_sig).is_err()}));
            }
        },
        _=>panic!("usage emit or verify fixture"),
    }
    println!("{}",serde_json::to_string_pretty(&json!({"cases":rows})).unwrap());
}
