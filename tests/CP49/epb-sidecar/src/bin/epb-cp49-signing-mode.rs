#![forbid(unsafe_code)]
use bpqa_contracts::SignatureProvider;
use bpqa_modules_pqc::{MlDsaProvider,SlhDsaProvider};
use serde_json::json;
#[path="../ml_dsa87.rs"]
mod ml_dsa87;
fn classify(p:&dyn SignatureProvider, label:&str)->serde_json::Value {
    // Only synthetic freshly generated test identity; neither keys nor signatures saved.
    let k=p.generate_keypair().expect("synthetic key generation");
    let msg=b"EPBTC CP49 signing mode observation, disposable laboratory fixture";
    let s1=p.sign(&k.secret_key,msg).expect("signing observation");
    let s2=p.sign(&k.secret_key,msg).expect("signing observation");
    json!({"algorithm":label,"same_message_same_disposable_key_equal_signatures":s1==s2,
       "observation":if s1==s2 {"DETERMINISTIC_BEHAVIOR"}else{"VARIATION_OBSERVED"},
       "scope":"behavior classification, not security pass/fail; source review required"})
}
fn main(){
    let p65=MlDsaProvider::new(); let p87=ml_dsa87::MlDsa87Provider::new(); let slh=SlhDsaProvider::new();
    let r=vec![classify(&p65,"ML-DSA-65"),classify(&p87,"ML-DSA-87"),classify(&slh,"SLH-DSA-SHAKE-128f")];
    println!("{}",serde_json::to_string_pretty(&json!({"cases":r})).unwrap());
}
