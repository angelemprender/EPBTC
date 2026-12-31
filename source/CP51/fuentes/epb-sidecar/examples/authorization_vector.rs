//! Public deterministic test seeds, never production credentials.
use epb_sidecar::{
    authorization::{Identity, Scope},
    consensus_candidate::{proposed_program, Context, Input, Output, Request},
};
fn main() {
    let id = Identity::from_test_seeds(&[42; 64]).unwrap();
    let public = id.public();
    let scope = Scope {
        genesis: [1; 32],
        policy: [2; 32],
        epoch: 1,
    };
    let ctx = Context {
        scope,
        tx_version: 2,
        lock_time: 42,
        selected_input: 0,
        inputs: vec![
            Input {
                txid: [3; 32],
                vout: 0,
                sequence: 0xfffffffe,
                amount: 1000,
                script: proposed_program(public.id()),
            },
            Input {
                txid: [4; 32],
                vout: 1,
                sequence: 0xffffffff,
                amount: 2000,
                script: vec![0x51],
            },
        ],
        outputs: vec![Output {
            amount: 2900,
            script: vec![0x51],
        }],
    };
    let hash = ctx.signing_digest().unwrap();
    let signature = id.sign(&hash).unwrap();
    let req = Request {
        format_version: 1,
        context: ctx,
        identity: public,
        signature,
    };
    println!("{}",serde_json::to_string_pretty(&serde_json::json!({"warning":"public test vector, no real funds", "digest":epb_sidecar::hex(&hash),"request":req})).unwrap());
}
