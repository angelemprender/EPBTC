//! CP35 rehearsal-only local signer; no network, no production secrets.
//! Role envelope format is reused only for financial roles. Never authorize succession.
use bpqa_contracts::{SecretBytes, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use epb_sidecar::{
    parse_hash,
    policy_v2::{self, Request, Suite, Witness, LAB_GENESIS},
    Error, Result,
};
use serde::{Deserialize, Serialize};
use std::{
    fs::{File, OpenOptions},
    io::{IsTerminal, Read, Write},
    os::unix::fs::OpenOptionsExt,
};
use zeroize::Zeroizing;
const MAGIC: &[u8; 8] = b"EPBWAL01";
const ROLE_MAGIC: &[u8; 8] = b"EPB5ROLE";
const MAX_SECRET: usize = 1024;
fn enc(b: &[u8]) -> String {
    b.iter().map(|v| format!("{v:02x}")).collect()
}
fn dec(s: &str, n: usize) -> Result<Vec<u8>> {
    if s.len() != n * 2
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(Error::Invalid("canonical hex"));
    }
    (0..n)
        .map(|i| u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(|_| Error::Auth))
        .collect()
}
fn read_file(path: &str, max: usize) -> Result<Vec<u8>> {
    let mut v = Vec::new();
    File::open(path)?
        .take((max + 1) as u64)
        .read_to_end(&mut v)?;
    if v.len() > max {
        return Err(Error::Invalid("file limit"));
    }
    Ok(v)
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Public {
    format: String,
    genesis: String,
    profile: String,
    suite: u8,
    classical_public: String,
    pq_public: String,
    script: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Role {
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
    suite: Suite,
    c: SecretBytes,
    p: SecretBytes,
    role: Option<(u8, [u8; 32])>,
}
impl Keys {
    fn create(suite: Suite) -> Result<Self> {
        Ok(Self {
            suite,
            c: Ed25519Provider::new().generate_keypair()?.secret_key,
            p: suite.provider().generate_keypair()?.secret_key,
            role: None,
        })
    }
    fn pubdoc(&self) -> Result<Public> {
        let c = Ed25519Provider::new().public_key(&self.c)?;
        let p = self.suite.provider().public_key(&self.p)?;
        Ok(Public {
            format: "epbtc-wallet-public-v1".into(),
            genesis: LAB_GENESIS.into(),
            profile: epb_sidecar::CANDIDATE_PROFILE.into(),
            suite: self.suite as u8,
            classical_public: enc(&c),
            pq_public: enc(&p),
            script: enc(&policy_v2::program(self.suite, &c, &p)?),
        })
    }
    fn write(&self, mut w: impl Write) -> Result<()> {
        w.write_all(MAGIC)?;
        w.write_all(&[self.suite as u8])?;
        w.write_all(&parse_hash(LAB_GENESIS)?)?;
        w.write_all(&parse_hash(epb_sidecar::CANDIDATE_PROFILE)?)?;
        w.write_all(self.c.expose_secret())?;
        w.write_all(self.p.expose_secret())?;
        w.flush()?;
        Ok(())
    }
    fn read(r: impl Read) -> Result<Self> {
        let mut v = Zeroizing::new(Vec::new());
        r.take((MAX_SECRET + 1) as u64).read_to_end(&mut v)?;
        if v.len() == 106 && &v[..8] == ROLE_MAGIC && v[8] == 1 && matches!(v[9], 1 | 2) {
            let ch = v[10..42].try_into().map_err(|_| Error::Scope)?;
            return Ok(Self {
                suite: Suite::MlDsa87,
                c: SecretBytes::new(v[42..74].to_vec())?,
                p: SecretBytes::new(v[74..].to_vec())?,
                role: Some((v[9], ch)),
            });
        }
        if v.len() < 105
            || &v[..8] != MAGIC
            || v[9..41] != parse_hash(LAB_GENESIS)?
            || v[41..73] != parse_hash(epb_sidecar::CANDIDATE_PROFILE)?
        {
            return Err(Error::Scope);
        }
        let suite = Suite::parse(v[8])?;
        let len = suite.provider().descriptor().algorithm.secret_key_len;
        if v.len() != 105 + len {
            return Err(Error::Invalid("secret length"));
        }
        Ok(Self {
            suite,
            c: SecretBytes::new(v[73..105].to_vec())?,
            p: SecretBytes::new(v[105..].to_vec())?,
            role: None,
        })
    }
    fn check(&self, path: &str) -> Result<Public> {
        let own = self.pubdoc()?;
        let v = read_file(path, 64 * 1024)?;
        if let Some((role, ch)) = self.role {
            let d: Role = serde_json::from_slice(&v)?;
            if d.format != "epbtc-role-public-v1"
                || d.role != role
                || d.ceremony != enc(&ch)
                || d.suite != 3
                || d.reward_script.as_deref() != Some(own.script.as_str())
                || d.classical_public != own.classical_public
                || d.pq_public != own.pq_public
                || d.ratification_sha256
                    != "7c34cc1f747807ed55dfe8922a24f0ecddfd4a1ef3b246d4c63b88226ca12d6a"
            {
                return Err(Error::Auth);
            }
            let c = dec(&d.classical_public, 32)?;
            let p = dec(&d.pq_public, 2592)?;
            let scr = dec(&own.script, 35)?;
            let m = epb_sidecar::digest(
                b"EPB/5A/role-possession/v1",
                &[
                    &parse_hash(&d.ratification_sha256)?,
                    &ch,
                    &[role],
                    &self.suite.policy_id(),
                    &c,
                    &p,
                    &scr,
                ],
            );
            Ed25519Provider::new().verify(&c, &m, &dec(&d.classical_proof, 64)?)?;
            self.suite
                .provider()
                .verify(&p, &m, &dec(&d.pq_proof, 4627)?)?;
        } else {
            let d: Public = serde_json::from_slice(&v)?;
            if serde_json::to_vec(&d)? != serde_json::to_vec(&own)? {
                return Err(Error::Auth);
            }
        }
        Ok(own)
    }
    fn sign(&self, path: &str, req: &str) -> Result<Witness> {
        let own = self.check(path)?;
        let mut r = Request::decode(&read_file(req, policy_v2::MAX_REQUEST)?)?;
        if r.inputs.is_empty()
            || r.inputs.len() > 16
            || r.outputs.is_empty()
            || r.outputs.len() > 2
            || r.inputs.iter().any(|i| {
                enc(&i.fact.script) != own.script || i.created >= r.height || i.fact.amount <= 0
            })
            || r.outputs
                .iter()
                .any(|o| o.amount <= 0 || !matches!(policy_v2::classify(&o.script), Ok(Some(_))))
            || !r.witness.classical_key.is_empty()
            || !r.witness.pq_key.is_empty()
            || !r.witness.classical_sig.is_empty()
            || !r.witness.pq_sig.is_empty()
        {
            return Err(Error::Invalid("wallet transaction policy"));
        }
        let im: i128 = r.inputs.iter().map(|i| i.fact.amount as i128).sum();
        let om: i128 = r.outputs.iter().map(|i| i.amount as i128).sum();
        if im <= om || im > 2_100_000_000_000_000 || r.tx_version != 2 || r.lock_time != 0 {
            return Err(Error::Invalid("wallet amounts or version"));
        }
        let g = parse_hash(LAB_GENESIS)?;
        let dig = r.signing_digest(&g)?;
        r.witness = Witness {
            classical_key: dec(&own.classical_public, 32)?,
            pq_key: dec(&own.pq_public, self.suite.lengths().0)?,
            classical_sig: Ed25519Provider::new().sign(&self.c, &dig)?,
            pq_sig: self.suite.provider().sign(&self.p, &dig)?,
        };
        r.verify(&g)?;
        Ok(r.witness)
    }
}
fn run() -> Result<()> {
    if !cfg!(any(feature = "epb5-rehearsal", feature = "epb6-candidate")) {
        return Err(Error::Scope);
    }
    let a: Vec<_> = std::env::args().skip(1).collect();
    match a.iter().map(String::as_str).collect::<Vec<_>>().as_slice() {
        ["generate-pipe", s, path] => {
            if std::io::stdout().is_terminal() {
                return Err(Error::Invalid("requires encryption pipe"));
            }
            let suite = Suite::parse(s.parse().map_err(|_| Error::Auth)?)?;
            let k = Keys::create(suite)?;
            let mut f = OpenOptions::new()
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(path)?;
            serde_json::to_writer_pretty(&mut f, &k.pubdoc()?)?;
            f.write_all(b"\n")?;
            f.sync_all()?;
            k.write(std::io::stdout().lock())?;
        }
        ["verify-vault-pipe", path] => {
            if std::io::stdin().is_terminal() {
                return Err(Error::Invalid("requires decryption pipe"));
            }
            let k = Keys::read(std::io::stdin().lock())?;
            let d = k.check(path)?;
            println!("{}", serde_json::to_string(&d)?);
        }
        ["sign-pipe", path, req] => {
            if std::io::stdin().is_terminal() {
                return Err(Error::Invalid("requires decryption pipe"));
            }
            let k = Keys::read(std::io::stdin().lock())?;
            let w = k.sign(path, req)?;
            println!(
                "{}",
                serde_json::json!([
                    enc(&w.classical_key),
                    enc(&w.pq_key),
                    enc(&w.classical_sig),
                    enc(&w.pq_sig)
                ])
            );
        }
        ["verify-request", path] => {
            Request::decode(&read_file(path, policy_v2::MAX_REQUEST)?)?
                .verify(&parse_hash(LAB_GENESIS)?)?;
            println!("VALID");
        }
        _ => return Err(Error::Invalid("wallet SDK commands")),
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("EPBTC wallet rehearsal: {e}");
        std::process::exit(1);
    }
}
