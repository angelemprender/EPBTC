use bpqa_contracts::{KemProvider, SignatureProvider, SecretBytes, Error};
use bpqa_modules_pqc::{MlDsaProvider, MlKemProvider, SlhDsaProvider};
use serde_json::{Value,json};
use sha2::{Digest,Sha256};
#[path="../ml_dsa87.rs"]
mod ml_dsa87;
fn unhex(s:&str)->Vec<u8>{assert!(s.len()%2==0);(0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).unwrap()).collect()}
fn hex(v:&[u8])->String{v.iter().map(|b|format!("{:02x}",b)).collect()}
fn main(){
 let fixture=std::fs::read(std::env::args().nth(1).unwrap()).unwrap();
 let data:Value=serde_json::from_slice(&fixture).unwrap();
 let mut rows=vec![];
 let p65=MlDsaProvider::new();let p87=ml_dsa87::MlDsa87Provider::new();let pslh=SlhDsaProvider::new();let pkem=MlKemProvider::new();
 for case in data["signature_cases"].as_array().unwrap(){
  let alg=case["algorithm"].as_str().unwrap();
  let p:&dyn SignatureProvider=match alg{"ML-DSA-65"=>&p65,"ML-DSA-87"=>&p87,"SLH-DSA-SHAKE-128f"=>&pslh,_=>panic!("unsupported algorithm")};
  let msg=unhex(case["message"].as_str().unwrap());
  let pk=unhex(case["pk"].as_str().unwrap());
  let sig=unhex(case["signature"].as_str().unwrap());
  let expected=case["expected"].as_bool().unwrap();
  let result=p.verify(&pk,&msg,&sig);
  let (observed,error)=match result{Ok(())=>(Some(true),None),Err(Error::VerificationFailed)=>(Some(false),Some("verification_failed")),Err(Error::InvalidKey)=>(Some(false),Some("invalid_key")),Err(ref e)=>(None,Some(e.code()))};
  rows.push(json!({"origin":case["origin"],"algorithm":alg,"id":case["id"],"tgId":case["tgId"],"operation":"verify","provider":p.descriptor().provider_id,"expected":expected,"observed":observed,"error_code":error,"status":match observed{Some(v) if v==expected=>"PASS",Some(_)=>"FAIL",None=>"ERROR"}}));
 }
 for case in data["kem_cases"].as_array().unwrap(){
  assert_eq!(case["algorithm"],"ML-KEM-768");
  let seed=SecretBytes::new(unhex(case["seed"].as_str().unwrap())).unwrap();
  let ct=unhex(case["ciphertext"].as_str().unwrap());
  let expected=case["expected_shared_sha256"].as_str().unwrap();
  let result=pkem.decapsulate(&seed,&ct);
  let (observed,error)=match result{Ok(shared)=>(Some(hex(&Sha256::digest(shared.expose_secret()))),None),Err(ref e)=>(None,Some(e.code()))};
  rows.push(json!({"origin":case["origin"],"algorithm":case["algorithm"],"id":case["id"],"tgId":case["tgId"],"operation":"decapsulate","provider":pkem.descriptor().provider_id,"expected_shared_sha256":expected,"observed_shared_sha256":observed,"error_code":error,"status":match observed.as_deref(){Some(v) if v==expected=>"PASS",Some(_)=>"FAIL",None=>"ERROR"}}));
 }
 println!("{}",serde_json::to_string_pretty(&json!({"scope":"Original BPQA/EPBTC providers, NIST empty-context negative sigVer and independent OQS reverse interoperability fixtures","fixture_sha256":hex(&Sha256::digest(&fixture)),"nist_commit":data["nist_commit"],"datasets":data["datasets"],"signature_coverage":data["signature_coverage"],"cases":rows})).unwrap());
 if rows.iter().any(|c|c["status"]!="PASS"){std::process::exit(1);}
}
