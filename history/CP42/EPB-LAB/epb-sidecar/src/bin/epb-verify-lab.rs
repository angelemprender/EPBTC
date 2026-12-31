//! Bounded deterministic verifier contract, not called by Bitcoin Core yet.
use epb_sidecar::{authorization::Scope, consensus_candidate::Request, parse_hash, Error, Result};
use std::io::Read;
fn verify() -> Result<()> {
    let a: Vec<_> = std::env::args().collect();
    if a.len() != 4 {
        return Err(Error::Invalid("expected genesis, policy hash and epoch"));
    }
    let scope = Scope {
        genesis: parse_hash(&a[1])?,
        policy: parse_hash(&a[2])?,
        epoch: a[3].parse().map_err(|_| Error::Invalid("epoch"))?,
    };
    let mut input = Vec::new();
    std::io::stdin()
        .take(2 * 1024 * 1024 + 1)
        .read_to_end(&mut input)?;
    if input.len() > 2 * 1024 * 1024 {
        return Err(Error::Invalid("request too large"));
    }
    let req: Request = serde_json::from_slice(&input)?;
    req.verify(&scope)
}
fn main() {
    match verify() {
        Ok(()) => println!("VALID"),
        Err(
            Error::Auth
            | Error::Invalid(_)
            | Error::Scope
            | Error::Json(_)
            | Error::Bpqa(
                bpqa_contracts::Error::InvalidKey | bpqa_contracts::Error::VerificationFailed,
            ),
        ) => {
            println!("INVALID");
            std::process::exit(2);
        }
        Err(_) => {
            println!("UNAVAILABLE");
            std::process::exit(1);
        }
    }
}
