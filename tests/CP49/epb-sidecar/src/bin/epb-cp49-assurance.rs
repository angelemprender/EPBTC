// CP49: compile-time secret-handling contracts and redaction, synthetic values only.
#![forbid(unsafe_code)]
use bpqa_contracts::{SecretBytes, RawKeyPair, RawEncapsulation, Encapsulation, KemEnvelope};
use epb_sidecar::transport::Session;
use serde::Serialize;
use zeroize::{ZeroizeOnDrop, Zeroizing};
use serde_json::json;

macro_rules! assert_not_impl {
    ($ty:ty, $bound:path) => {
        const _: fn() = || {
            trait Ambiguous<A> { fn check() {} }
            impl<T: ?Sized> Ambiguous<()> for T {}
            struct Marker;
            impl<T: ?Sized + $bound> Ambiguous<Marker> for T {}
            let _ = <$ty as Ambiguous<_>>::check;
        };
    };
}
assert_not_impl!(SecretBytes, Clone);
assert_not_impl!(SecretBytes, Serialize);
assert_not_impl!(RawKeyPair, Clone);
assert_not_impl!(RawKeyPair, Serialize);
assert_not_impl!(RawEncapsulation, Clone);
assert_not_impl!(RawEncapsulation, Serialize);
assert_not_impl!(Encapsulation, Clone);
assert_not_impl!(Encapsulation, Serialize);
assert_not_impl!(Session, Clone);
assert_not_impl!(Session, Serialize);

fn requires_zeroize<T: ZeroizeOnDrop>() {}
fn main() {
    requires_zeroize::<ml_dsa::SigningKey<ml_dsa::MlDsa65>>();
    requires_zeroize::<ml_dsa::SigningKey<ml_dsa::MlDsa87>>();
    requires_zeroize::<slh_dsa::SigningKey<slh_dsa::Shake128f>>();
    requires_zeroize::<ml_kem::DecapsulationKey768>();
    requires_zeroize::<Zeroizing<Vec<u8>>>();
    requires_zeroize::<Zeroizing<[u8;32]>>();
    let mut rows = vec![];
    for t in ["SecretBytes","RawKeyPair","RawEncapsulation","Encapsulation","Session"] {
        for b in ["Clone","Serialize"] {
            rows.push(json!({"case":format!("{t}: not {b}"),"kind":"compile-time negative trait assertion","status":"PASS"}));
        }
    }
    for t in ["ML-DSA-65 signing key","ML-DSA-87 signing key","SLH-DSA-SHAKE-128f signing key","ML-KEM-768 decapsulation key","Zeroizing<Vec<u8>>","Zeroizing<[u8;32]>"] {
        rows.push(json!({"case":t,"kind":"compile-time ZeroizeOnDrop trait assertion","status":"PASS"}));
    }
    let kp = RawKeyPair {public_key:vec![1,2,3],secret_key:SecretBytes::new(vec![211;32]).unwrap()};
    let raw = RawEncapsulation {ciphertext:vec![4,5,6],shared_secret:SecretBytes::new(vec![212;32]).unwrap()};
    let enc = Encapsulation {envelope:KemEnvelope {format:"bpqa-kem".into(),version:1,profile:"test".into(),algorithm:"ml-kem-768".into(),recipient_key_id:"synthetic-test-only".into(),ciphertext:vec![7,8,9]},shared_secret:SecretBytes::new(vec![213;32]).unwrap()};
    for (label,dbg,canary) in [("RawKeyPair",format!("{:?}",kp),"211, 211"),("RawEncapsulation",format!("{:?}",raw),"212, 212"),("Encapsulation",format!("{:?}",enc),"213, 213")] {
        let pass = dbg.contains("SecretBytes([REDACTED])") && !dbg.contains(canary);
        rows.push(json!({"case":label,"kind":"nested debug redaction (synthetic bytes, no dump retained)","status":if pass {"PASS"}else{"FAIL"}}));
    }
    println!("{}",serde_json::to_string_pretty(&json!({"scope":"compile-time traits and nested debug redaction, not physical memory inspection or side-channel proof","cases":rows})).unwrap());
    if rows.iter().any(|r| r["status"]!="PASS") {std::process::exit(1)}
}
