//! EPB research prototype. Not a production transport, validator or consensus implementation.
#![forbid(unsafe_code)]
pub mod audit;
pub mod authorization;
pub mod chain;
pub mod consensus_candidate;
pub mod ipc;
pub mod merkle;
pub mod policy_v2;
pub mod rpc;
pub mod transport;
use sha2::{Digest, Sha256};

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("invalid input: {0}")]
    Invalid(&'static str),
    #[error("authentication failed")]
    Auth,
    #[error("unavailable or inconsistent data source")]
    Source,
    #[error("incompatible protocol version, network or policy")]
    Scope,
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
    #[error("JSON error: {0}")]
    Json(#[from] serde_json::Error),
    #[error("BPQA error: {0}")]
    Bpqa(#[from] bpqa_contracts::Error),
}
pub type Result<T> = std::result::Result<T, Error>;
pub type Hash = [u8; 32];
pub const MAX_FRAME: usize = 128 * 1024;

/// Each part is length-prefixed. Domain and length are not ambiguous.
pub fn digest(domain: &[u8], parts: &[&[u8]]) -> Hash {
    let mut h = Sha256::new();
    h.update((domain.len() as u64).to_be_bytes());
    h.update(domain);
    for p in parts {
        h.update((p.len() as u64).to_be_bytes());
        h.update(p);
    }
    h.finalize().into()
}
pub fn hex(h: &Hash) -> String {
    h.iter().map(|b| format!("{b:02x}")).collect()
}
pub fn parse_hash(s: &str) -> Result<Hash> {
    if s.len() != 64
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(Error::Invalid("hash encoding"));
    }
    let mut h = [0; 32];
    for (i, b) in h.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16)
            .map_err(|_| Error::Invalid("hash encoding"))?;
    }
    Ok(h)
}

// Build-selected identities are isolated between rehearsal and candidate.
#[cfg(all(feature = "epb5-rehearsal",feature = "epb6-candidate"))]
compile_error!("choose exactly one generated identity");
#[cfg(all(feature = "epb4-testnet", not(any(feature = "epb5-rehearsal",feature = "epb6-candidate"))))]
pub const CANDIDATE_GENESIS: &str = include!("../../reference/phase4/testnet_genesis_string.in");
#[cfg(feature = "epb5-rehearsal")]
pub const CANDIDATE_GENESIS: &str = include!("../../reference/phase5/genesis_string.in");
#[cfg(all(feature = "epb4-testnet", not(any(feature = "epb5-rehearsal",feature = "epb6-candidate"))))]
pub const CANDIDATE_PROFILE: &str = include!("../../reference/phase4/testnet_profile_string.in");
#[cfg(feature = "epb5-rehearsal")]
pub const CANDIDATE_PROFILE: &str = include!("../../reference/phase5/profile_string.in");

#[cfg(not(any(feature = "epb5-rehearsal",feature = "epb6-candidate")))]
pub const CANDIDATE_P2P_PORT: u16 = 29644;
#[cfg(feature = "epb5-rehearsal")]
pub const CANDIDATE_P2P_PORT: u16 = include!("../../reference/phase5/p2p_port.in");

#[cfg(feature = "epb6-candidate")]
pub const CANDIDATE_GENESIS: &str = include!("../../reference/phase6-candidate/genesis_string.in");
#[cfg(feature = "epb6-candidate")]
pub const CANDIDATE_PROFILE: &str = include!("../../reference/phase6-candidate/profile_string.in");
#[cfg(feature = "epb6-candidate")]
pub const CANDIDATE_P2P_PORT: u16 = include!("../../reference/phase6-candidate/p2p_port.in");

mod ml_dsa87;
mod suite_registry;
