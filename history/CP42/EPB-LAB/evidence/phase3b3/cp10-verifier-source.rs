//! Strict local, one-request verifier; no sockets, no shared state, no secrets.
use epb_sidecar::{
    parse_hash,
    policy_v2::{Request, LAB_GENESIS, MAX_REQUEST},
    Error,
};
use std::io::Read;
fn verdict() -> (&'static str, i32) {
    if std::env::args_os().len() != 1 {
        return ("UNAVAILABLE", 1);
    }
    let mut input = Vec::new();
    if std::io::stdin()
        .take((MAX_REQUEST + 1) as u64)
        .read_to_end(&mut input)
        .is_err()
    {
        return ("UNAVAILABLE", 1);
    }
    let Ok(req) = Request::decode(&input) else {
        return ("UNAVAILABLE", 1);
    };
    let Ok(genesis) = parse_hash(LAB_GENESIS) else {
        return ("UNAVAILABLE", 1);
    };
    match req.verify(&genesis) {
        Ok(()) => ("VALID", 0),
        Err(
            Error::Auth
            | Error::Invalid(_)
            | Error::Scope
            | Error::Bpqa(
                bpqa_contracts::Error::InvalidKey | bpqa_contracts::Error::VerificationFailed,
            ),
        ) => ("INVALID", 2),
        Err(_) => ("UNAVAILABLE", 1),
    }
}
fn main() {
    let (v, code) = verdict();
    println!("{v}");
    std::process::exit(code);
}
