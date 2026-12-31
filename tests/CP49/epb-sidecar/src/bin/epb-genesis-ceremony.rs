//! Phase 5B: offline role credentials and exact genesis possession signatures.
//! Secret envelopes are intended exclusively for a local encryption/decryption pipe.
use bpqa_contracts::{SecretBytes, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use epb_sidecar::{
    digest, hex, parse_hash,
    policy_v2::{program, Suite},
    Error, Hash, Result,
};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    fs::{File, OpenOptions},
    io::{IsTerminal, Read, Write},
    os::unix::fs::OpenOptionsExt,
    path::Path,
};
use zeroize::Zeroizing;

const RAT: &str = "7c34cc1f747807ed55dfe8922a24f0ecddfd4a1ef3b246d4c63b88226ca12d6a";
const DOMAIN: &[u8] = b"EPB/5A/role-possession/v1";
const MAGIC: &[u8; 8] = b"EPB5ROLE";
const ENVELOPE: usize = 106;
const MAX_PUBLIC: u64 = 32 * 1024;
const SUITE: Suite = Suite::MlDsa87;
#[derive(Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Public {
    format: String,
    role: u8,
    ceremony: String,
    ratification_sha256: String,
    suite: u8,
    classical_public: String,
    pq_public: String,
    reward_script: Option<String>,
    classical_proof: String,
    pq_proof: String,
}
struct Keys {
    role: u8,
    ceremony: Hash,
    classical: SecretBytes,
    pq: SecretBytes,
}
fn encode(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
fn decode(s: &str, n: usize) -> Result<Vec<u8>> {
    if s.len() != 2 * n
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(Error::Invalid("canonical hex"));
    }
    (0..n)
        .map(|i| u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(|_| Error::Invalid("hex")))
        .collect()
}
fn role(s: &str) -> Result<u8> {
    match s {
        "01" => Ok(1),
        "02" => Ok(2),
        _ => Err(Error::Invalid("role")),
    }
}
fn scope(r: u8, c: &Hash) -> Result<()> {
    if !(1..=2).contains(&r) || *c == [0; 32] {
        return Err(Error::Scope);
    }
    Ok(())
}
fn message(role: u8, ceremony: &Hash, c: &[u8], p: &[u8], script: &[u8]) -> Result<Hash> {
    scope(role, ceremony)?;
    Ok(digest(
        DOMAIN,
        &[
            &parse_hash(RAT)?,
            ceremony,
            &[role],
            &SUITE.policy_id(),
            c,
            p,
            script,
        ],
    ))
}
fn reward(role: u8, c: &[u8], p: &[u8]) -> Result<Option<Vec<u8>>> {
    if role == 3 {
        Ok(None)
    } else {
        Ok(Some(program(SUITE, c, p)?))
    }
}
impl Keys {
    fn create(role: u8, ceremony: Hash) -> Result<Self> {
        scope(role, &ceremony)?;
        Ok(Self {
            role,
            ceremony,
            classical: Ed25519Provider::new().generate_keypair()?.secret_key,
            pq: SUITE.provider().generate_keypair()?.secret_key,
        })
    }
    fn public(&self) -> Result<Public> {
        let c = Ed25519Provider::new().public_key(&self.classical)?;
        let p = SUITE.provider().public_key(&self.pq)?;
        let scr = reward(self.role, &c, &p)?;
        let m = message(
            self.role,
            &self.ceremony,
            &c,
            &p,
            scr.as_deref().unwrap_or(&[]),
        )?;
        Ok(Public {
            format: "epbtc-role-public-v1".into(),
            role: self.role,
            ceremony: hex(&self.ceremony),
            ratification_sha256: RAT.into(),
            suite: 3,
            classical_public: encode(&c),
            pq_public: encode(&p),
            reward_script: scr.as_ref().map(|s| encode(s)),
            classical_proof: encode(&Ed25519Provider::new().sign(&self.classical, &m)?),
            pq_proof: encode(&SUITE.provider().sign(&self.pq, &m)?),
        })
    }
    fn write_secret(&self, mut w: impl Write) -> Result<()> {
        w.write_all(MAGIC)?;
        w.write_all(&[1, self.role])?;
        w.write_all(&self.ceremony)?;
        w.write_all(self.classical.expose_secret())?;
        w.write_all(self.pq.expose_secret())?;
        w.flush()?;
        Ok(())
    }
    fn read_secret(r: impl Read) -> Result<Self> {
        let mut v = Zeroizing::new(Vec::with_capacity(ENVELOPE + 1));
        r.take((ENVELOPE + 1) as u64).read_to_end(&mut v)?;
        if v.len() != ENVELOPE || &v[..8] != MAGIC || v[8] != 1 {
            return Err(Error::Invalid("secret envelope"));
        }
        let role = v[9];
        let ceremony: Hash = v[10..42].try_into().map_err(|_| Error::Scope)?;
        scope(role, &ceremony)?;
        Ok(Self {
            role,
            ceremony,
            classical: SecretBytes::new(v[42..74].to_vec())?,
            pq: SecretBytes::new(v[74..106].to_vec())?,
        })
    }
    fn check(&self, d: &Public) -> Result<()> {
        d.verify()?;
        let c = Ed25519Provider::new().public_key(&self.classical)?;
        let p = SUITE.provider().public_key(&self.pq)?;
        if d.role != self.role
            || d.ceremony != hex(&self.ceremony)
            || d.classical_public != encode(&c)
            || d.pq_public != encode(&p)
        {
            return Err(Error::Auth);
        }
        Ok(())
    }
}
impl Public {
    fn verify(&self) -> Result<()> {
        if self.format != "epbtc-role-public-v1"
            || self.ratification_sha256 != RAT
            || self.suite != 3
        {
            return Err(Error::Scope);
        }
        let ceremony = parse_hash(&self.ceremony)?;
        scope(self.role, &ceremony)?;
        let c = decode(&self.classical_public, 32)?;
        let p = decode(&self.pq_public, 2592)?;
        let scr = reward(self.role, &c, &p)?;
        if self.reward_script != scr.as_ref().map(|s| encode(s)) {
            return Err(Error::Auth);
        }
        let m = message(self.role, &ceremony, &c, &p, scr.as_deref().unwrap_or(&[]))?;
        Ed25519Provider::new().verify(&c, &m, &decode(&self.classical_proof, 64)?)?;
        SUITE
            .provider()
            .verify(&p, &m, &decode(&self.pq_proof, 4627)?)?;
        Ok(())
    }
    fn load(path: &str) -> Result<Self> {
        let mut v = Vec::new();
        File::open(path)?.take(MAX_PUBLIC + 1).read_to_end(&mut v)?;
        if v.len() as u64 > MAX_PUBLIC {
            return Err(Error::Invalid("public document size"));
        }
        let d: Self = serde_json::from_slice(&v)?;
        d.verify()?;
        Ok(d)
    }
}
fn verify_set(docs: &[Public; 2]) -> Result<()> {
    for (i, d) in docs.iter().enumerate() {
        d.verify()?;
        if d.role != i as u8 + 1 || d.ceremony != docs[0].ceremony {
            return Err(Error::Scope);
        }
    }
    for i in 0..2 {
        for j in i + 1..2 {
            if docs[i].classical_public == docs[j].classical_public
                || docs[i].pq_public == docs[j].pq_public
            {
                return Err(Error::Auth);
            }
        }
    }
    Ok(())
}
fn sha(b: &[u8]) -> Hash {
    Sha256::digest(b).into()
}
fn load_docs(a: &str, b: &str) -> Result<[Public; 2]> {
    let docs = [Public::load(a)?, Public::load(b)?];
    verify_set(&docs)?;
    Ok(docs)
}
fn genesis_state(docs: &[Public; 2]) -> Result<Vec<u8>> {
    verify_set(docs)?;
    let mut state = b"EPBS\x02".to_vec();
    for d in docs {
        state.extend_from_slice(&decode(d.reward_script.as_deref().ok_or(Error::Scope)?,35)?);
    }
    if state.len()!=75 || state[5..40]==state[40..75] { return Err(Error::Scope); }
    Ok(state)
}
struct Plan {
    hash: Hash,
    state: Vec<u8>,
}
fn bounded(path: &str, max: u64) -> Result<Vec<u8>> {
    let mut b = Vec::new();
    File::open(path)?.take(max + 1).read_to_end(&mut b)?;
    if b.len() as u64 > max {
        return Err(Error::Invalid("document too large"));
    }
    Ok(b)
}
fn plan(path: &str, docs: &[Public; 2]) -> Result<Plan> {
    let state = genesis_state(docs)?;
    let raw = bounded(path, 64 * 1024)?;
    let raw = raw.strip_suffix(b"\n").unwrap_or(&raw);
    let p: serde_json::Value = serde_json::from_slice(raw)?;
    if serde_json::to_vec(&p)? != raw {
        return Err(Error::Invalid("noncanonical profile"));
    }
    let rat: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../../../spec/phase4-economic-ratification.json"
    ))?;
    if sha(include_bytes!(
        "../../../spec/phase4-economic-ratification.json"
    )) != parse_hash(RAT)?
        || p["schema"] != "epbtc-genesis-profile-v2"
        || p["economics"] != rat["economic"]
        || p["policy_ratification_sha256"] != RAT
        || p["ratified_option_sha256"] != rat["draft_option_sha256"]
        || p["ceremony"] != docs[0].ceremony
        || p["initial_state_sha256"] != hex(&sha(&state))
        || p["public_launch"] != false
        || p["value"] != false
        || p["genesis"]["reward_polym"] != 0
        || p["genesis"]["version"] != 1
        || p["genesis"]["timestamp_prefix"] != "EPBTC GENESIS "
        || p["genesis"]["time"]
            .as_u64()
            .is_none_or(|v| v == 0 || v > u32::MAX as u64)
        || p["authorization"]["initial_identity_suite"] != 3
        || p["authorization"]["payout_destinations"] != "immutable-genesis"
        || p["authorization"]["succession"] != false
        || p["consensus"]["target_spacing_seconds"] != 600
        || p["consensus"]["retarget_interval"] != 2016
        || p["consensus"]["target_timespan_seconds"] != 1209600
        || p["consensus"]["pow"] != "sha256d"
        || p["consensus"]["maturity_blocks"] != 100
        || p["consensus"]["no_retarget"] != false
        || p["consensus"]["allow_min_difficulty_exception"] != false
        || p["transport"]["epoch"] != 1
        || p["transport"]["suite"] != 1
        || p["transport"]["negotiation_fallback"] != false
        || !matches!(
            p["purpose"].as_str(),
            Some("rehearsal" | "deployment-candidate")
        )
    {
        return Err(Error::Scope);
    }
    Ok(Plan {
        hash: sha(raw),
        state,
    })
}
fn genesis_message(p: &Plan, r: u8) -> Hash {
    digest(b"EPB/CP41/genesis-possession/v2", &[&p.hash, &p.state, &[r]])
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct GenesisProof {
    role: u8,
    classical: String,
    pq: String,
    classical_sig: String,
    pq_sig: String,
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct GenesisProofs {
    profile: String,
    state: String,
    proofs: [GenesisProof; 2],
}
fn sign_genesis(k: &Keys, p: &Plan, docs: &[Public; 2]) -> Result<GenesisProof> {
    let d = &docs[(k.role - 1) as usize];
    k.check(d)?;
    let m = genesis_message(p, k.role);
    Ok(GenesisProof {
        role: k.role,
        classical: d.classical_public.clone(),
        pq: d.pq_public.clone(),
        classical_sig: encode(&Ed25519Provider::new().sign(&k.classical, &m)?),
        pq_sig: encode(&SUITE.provider().sign(&k.pq, &m)?),
    })
}
fn check_proofs(p: &Plan, docs: &[Public; 2], b: &GenesisProofs) -> Result<()> {
    if b.profile != hex(&p.hash) || b.state != encode(&p.state) {
        return Err(Error::Scope);
    }
    for (i, proof) in b.proofs.iter().enumerate() {
        let d = &docs[i];
        if proof.role != i as u8 + 1
            || proof.classical != d.classical_public
            || proof.pq != d.pq_public
        {
            return Err(Error::Auth);
        }
        let m = genesis_message(p, proof.role);
        Ed25519Provider::new().verify(
            &decode(&proof.classical, 32)?,
            &m,
            &decode(&proof.classical_sig, 64)?,
        )?;
        SUITE
            .provider()
            .verify(&decode(&proof.pq, 2592)?, &m, &decode(&proof.pq_sig, 4627)?)?;
    }
    Ok(())
}

fn run() -> Result<()> {
    let a: Vec<_> = std::env::args().skip(1).collect();
    match a.as_slice() {
        [cmd, r, ceremony, path] if cmd == "generate-pipe" => {
            if std::io::stdout().is_terminal() {
                return Err(Error::Invalid("secret output requires encryption pipe"));
            }
            let keys = Keys::create(role(r)?, parse_hash(ceremony)?)?;
            let public = keys.public()?;
            public.verify()?;
            let mut f = OpenOptions::new()
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(Path::new(path))?;
            serde_json::to_writer_pretty(&mut f, &public)?;
            f.write_all(b"\n")?;
            f.sync_all()?;
            keys.write_secret(std::io::stdout().lock())?;
        }
        [cmd, path] if cmd == "verify-public" => {
            Public::load(path)?;
            println!("VALID");
        }
        [cmd, path] if cmd == "verify-vault-pipe" => {
            if std::io::stdin().is_terminal() {
                return Err(Error::Invalid("secret input requires decryption pipe"));
            }
            let keys = Keys::read_secret(std::io::stdin().lock())?;
            keys.check(&Public::load(path)?)?;
            println!("VALID");
        }
        [cmd, a, b] if cmd == "verify-set" => {
            verify_set(&[Public::load(a)?, Public::load(b)?])?;
            println!("VALID");
        }
        [cmd, a, b] if cmd == "genesis-state" => {
            let docs = load_docs(a, b)?;
            println!("{}", encode(&genesis_state(&docs)?));
        }
        [cmd, profile, a, b] if cmd == "genesis-sign-pipe" => {
            if std::io::stdin().is_terminal() {
                return Err(Error::Invalid("secret input requires decryption pipe"));
            }
            let docs = load_docs(a, b)?;
            let p = plan(profile, &docs)?;
            let k = Keys::read_secret(std::io::stdin().lock())?;
            println!("{}", serde_json::to_string(&sign_genesis(&k, &p, &docs)?)?);
        }
        [cmd, profile, a, b, proofs] if cmd == "genesis-verify" => {
            let docs = load_docs(a, b)?;
            let p = plan(profile, &docs)?;
            let proof: GenesisProofs = serde_json::from_slice(&bounded(proofs, 128 * 1024)?)?;
            check_proofs(&p, &docs, &proof)?;
            println!("VALID");
        }
        _ => return Err(Error::Invalid("use the offline ceremony wrapper")),
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("EPBTC ceremony: {e}");
        std::process::exit(1);
    }
}
