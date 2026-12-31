//! Public signed test vectors, generated fresh without exporting secret keys.
use bpqa_contracts::{RawKeyPair, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use epb_sidecar::{
    consensus_candidate::{Input, Output},
    hex, parse_hash,
    policy_v2::{program, Prevout, Request, Suite, Witness, LAB_GENESIS},
    Hash,
};
fn bytes_hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
struct Keys {
    classical: RawKeyPair,
    pq: RawKeyPair,
    suite: Suite,
}
impl Keys {
    fn new(suite: Suite) -> Self {
        Self {
            classical: Ed25519Provider::new().generate_keypair().unwrap(),
            pq: suite.provider().generate_keypair().unwrap(),
            suite,
        }
    }
    fn program(&self) -> Vec<u8> {
        program(self.suite, &self.classical.public_key, &self.pq.public_key).unwrap()
    }
    fn sign(&self, genesis: Hash, height: u32, created: u32, output: Vec<u8>, tag: u8) -> Request {
        let mut r = Request {
            genesis,
            height,
            tx_version: 2,
            lock_time: 0,
            selected: 0,
            inputs: vec![
                Prevout {
                    fact: Input {
                        txid: std::array::from_fn(|i| tag.wrapping_add(i as u8)),
                        vout: 0,
                        sequence: 0xffff_fffe,
                        amount: 100_000,
                        script: self.program(),
                    },
                    created,
                },
                Prevout {
                    fact: Input {
                        txid: std::array::from_fn(|i| tag.wrapping_add(1 + i as u8)),
                        vout: 1,
                        sequence: 0xffff_ffff,
                        amount: 50_000,
                        script: vec![0x51],
                    },
                    created: 1,
                },
            ],
            outputs: vec![Output {
                amount: 149_000,
                script: output,
            }],
            witness: Witness {
                classical_key: self.classical.public_key.clone(),
                pq_key: self.pq.public_key.clone(),
                classical_sig: vec![],
                pq_sig: vec![],
            },
        };
        let d = r.signing_digest(&genesis).unwrap();
        r.witness.classical_sig = Ed25519Provider::new()
            .sign(&self.classical.secret_key, &d)
            .unwrap();
        r.witness.pq_sig = self.suite.provider().sign(&self.pq.secret_key, &d).unwrap();
        r.verify(&genesis).unwrap();
        r
    }
}
fn main() {
    let g = parse_hash(LAB_GENESIS).unwrap();
    let a = Keys::new(Suite::MlDsa);
    let b = Keys::new(Suite::SlhDsa);
    let mut rows = vec![];
    for (name, request) in [
        ("ml_before_transition", a.sign(g, 110, 1, vec![0x51], 11)),
        ("ml_to_slh", a.sign(g, 125, 1, b.program(), 21)),
        (
            "ml_after_creation_retirement",
            a.sign(g, 145, 1, vec![0x51], 31),
        ),
        ("slh_after_transition", b.sign(g, 145, 125, vec![0x51], 41)),
    ] {
        rows.push(serde_json::json!({
            "name":name,
            "digest":hex(&request.signing_digest(&g).unwrap()),
            "wire":bytes_hex(&request.encode().unwrap()),
        }));
    }
    println!("{}",serde_json::to_string_pretty(&serde_json::json!({"warning":"synthetic public vectors, not chain transactions or keys for funds","vectors":rows})).unwrap());
}
