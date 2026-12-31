//! Standalone private fixture worker. Not wired into the running node.
#[path = "../../../reference/phase4/carrier.rs"]
#[allow(dead_code)]
mod carrier;
#[path = "../../../reference/phase4/succession.rs"]
#[allow(dead_code)]
mod succession;
use epb_sidecar::Error;
use std::io::Read;
fn verdict() -> (&'static str, i32) {
    if std::env::args_os().len() != 1 {
        return ("UNAVAILABLE", 1);
    }
    let mut input = Vec::new();
    if std::io::stdin()
        .take((carrier::MAX_REQUEST + 1) as u64)
        .read_to_end(&mut input)
        .is_err()
    {
        return ("UNAVAILABLE", 1);
    }
    let Ok(request) = carrier::Request::decode(&input) else {
        return ("UNAVAILABLE", 1);
    };
    match request.verify() {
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
    let (msg, code) = verdict();
    println!("{msg}");
    std::process::exit(code);
}
