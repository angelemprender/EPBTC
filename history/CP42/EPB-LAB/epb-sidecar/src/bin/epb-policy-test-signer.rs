//! Ephemeral regtest fixture signer for the public lab genesis only.
//! No wallet, file storage, RPC, network, or user-provided secrets.
//! Output keys and signatures are TEST ONLY.
use bpqa_contracts::{RawKeyPair, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use epb_sidecar::{
    parse_hash,
    policy_v2::{classify, program, Request, Suite, Witness, LAB_GENESIS, MAX_REQUEST},
    Error, Result,
};
use std::io::{BufRead, Write};
fn hex_bytes(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
fn decode(s: &str) -> Result<Vec<u8>> {
    if s.len() > 2 * MAX_REQUEST
        || !s.len().is_multiple_of(2)
        || !s.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return Err(Error::Invalid("fixture hex"));
    }
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).map_err(|_| Error::Invalid("fixture hex")))
        .collect()
}
struct Keys {
    suite: Suite,
    classical: RawKeyPair,
    pq: RawKeyPair,
}
impl Keys {
    fn new(suite: Suite) -> Result<Self> {
        Ok(Self {
            suite,
            classical: Ed25519Provider::new().generate_keypair()?,
            pq: suite.provider().generate_keypair()?,
        })
    }
    fn output(&self) -> Result<Vec<u8>> {
        program(self.suite, &self.classical.public_key, &self.pq.public_key)
    }
    fn sign(&self, req: &mut Request) -> Result<()> {
        let g = parse_hash(LAB_GENESIS)?;
        let selected = req
            .inputs
            .get(req.selected as usize)
            .ok_or(Error::Invalid("selected"))?;
        if selected.fact.script != self.output()? {
            return Err(Error::Auth);
        }
        let d = req.signing_digest(&g)?;
        req.witness = Witness {
            classical_key: self.classical.public_key.clone(),
            pq_key: self.pq.public_key.clone(),
            classical_sig: Ed25519Provider::new().sign(&self.classical.secret_key, &d)?,
            pq_sig: self.suite.provider().sign(&self.pq.secret_key, &d)?,
        };
        req.verify(&g)
    }
}
fn run() -> Result<()> {
    if std::env::args_os().len() != 1 {
        return Err(Error::Invalid("no arguments"));
    }
    let a = Keys::new(Suite::MlDsa)?;
    let b = Keys::new(Suite::SlhDsa)?;
    let c = Keys::new(Suite::MlDsa87)?;
    let mut out = std::io::stdout().lock();
    writeln!(
        out,
        "{}",
        serde_json::json!({"ml":hex_bytes(&a.output()?),"slh":hex_bytes(&b.output()?),"ml87":hex_bytes(&c.output()?),"warning":"ephemeral lab credentials; no value"})
    )?;
    out.flush()?;
    for line in std::io::stdin().lock().lines() {
        let line = line?;
        let answer = (|| -> Result<serde_json::Value> {
            let mut req = Request::decode(&decode(&line)?)?;
            let selected = req
                .inputs
                .get(req.selected as usize)
                .ok_or(Error::Invalid("selected"))?;
            let key = match classify(&selected.fact.script)? {
                Some(Suite::MlDsa) => &a,
                Some(Suite::SlhDsa) => &b,
                Some(Suite::MlDsa87) => &c,
                None => return Err(Error::Auth),
            };
            key.sign(&mut req)?;
            let w = req.witness;
            Ok(
                serde_json::json!({"witness":[hex_bytes(&w.classical_key),hex_bytes(&w.pq_key),hex_bytes(&w.classical_sig),hex_bytes(&w.pq_sig)]}),
            )
        })();
        match answer {
            Ok(v) => writeln!(out, "{v}")?,
            Err(_) => writeln!(out, "{{\"error\":\"fixture rejected\"}}")?,
        };
        out.flush()?;
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("test fixture signer: {e}");
        std::process::exit(1);
    }
}
