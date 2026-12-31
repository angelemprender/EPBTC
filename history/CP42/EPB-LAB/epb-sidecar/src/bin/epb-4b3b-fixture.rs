//! PUBLIC deterministic regtest keys only. NEVER use these keys with value.
#[path = "../../../reference/phase4/carrier.rs"]
#[allow(dead_code)]
mod carrier;
#[path = "../../../reference/phase4/succession.rs"]
#[allow(dead_code)]
mod succession;
use bpqa_contracts::{SecretBytes, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use carrier::{Action, Context, Descriptor, State};
use epb_sidecar::{
    parse_hash,
    policy_v2::{Request, Suite, Witness, LAB_GENESIS},
    Error, Result,
};
use std::io::{BufRead, Write};
use succession::{Identity, Intent, Kind, Proof};
struct Keys {
    c: SecretBytes,
    p: SecretBytes,
    id: Identity,
}
impl Keys {
    fn new(i: u8) -> Result<Self> {
        if !(1..=5).contains(&i) {
            return Err(Error::Invalid("fixture index"));
        }
        let offset = if cfg!(feature = "epb4-testnet") {
            32
        } else {
            0
        };
        let c = SecretBytes::new(vec![i + offset; 32])?;
        let p = SecretBytes::new(vec![i + offset + 16; 32])?;
        let suite = Suite::MlDsa87;
        let id = Identity {
            suite,
            classical: Ed25519Provider::new().public_key(&c)?,
            pq: suite.provider().public_key(&p)?,
        };
        Ok(Self { c, p, id })
    }
    fn sign(&self, h: &[u8; 32]) -> Result<Proof> {
        Ok(Proof {
            classical: Ed25519Provider::new().sign(&self.c, h)?,
            pq: self.id.suite.provider().sign(&self.p, h)?,
        })
    }
}
fn enc(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
fn dec(s: &str) -> Result<Vec<u8>> {
    if s.len() > 2 * 1024 * 1024
        || !s.len().is_multiple_of(2)
        || !s.bytes().all(|x| x.is_ascii_hexdigit())
    {
        return Err(Error::Invalid("hex"));
    }
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).map_err(|_| Error::Invalid("hex")))
        .collect()
}
#[cfg(feature = "epb4-testnet")]
fn genesis_message(state: &State, index: u8) -> [u8; 32] {
    epb_sidecar::digest(
        b"EPB/4C/genesis-possession/v1",
        &[&carrier::profile(), &state.encode(), &[index]],
    )
}
#[cfg(feature = "epb4-testnet")]
fn verify_genesis_document(v: &serde_json::Value) -> Result<()> {
    let hx = |v: &serde_json::Value| dec(v.as_str().ok_or(Error::Auth)?);
    let st = State::decode(&hx(&v["state"])?)?;
    if st.seq != 0 || hx(&v["profile"])? != carrier::profile() {
        return Err(Error::Scope);
    }
    let proofs = v["proofs"].as_array().ok_or(Error::Auth)?;
    if proofs.len() != 3 {
        return Err(Error::Auth);
    }
    for (i, p) in proofs.iter().enumerate() {
        if p["role"].as_u64() != Some(i as u64 + 1) {
            return Err(Error::Auth);
        }
        let id = Identity {
            suite: Suite::MlDsa87,
            classical: hx(&p["classical"])?,
            pq: hx(&p["pq"])?,
        };
        if Descriptor::from_identity(&id)? != st.roles[i] {
            return Err(Error::Auth);
        }
        let h = genesis_message(&st, (i + 1) as u8);
        Ed25519Provider::new().verify(&id.classical, &h, &hx(&p["classical_sig"])?)?;
        id.suite.provider().verify(&id.pq, &h, &hx(&p["pq_sig"])?)?;
    }
    Ok(())
}
fn run() -> Result<()> {
    let keys = (1..=5).map(Keys::new).collect::<Result<Vec<_>>>()?;
    let state = State {
        seq: 0,
        roles: [
            Descriptor::from_identity(&keys[0].id)?,
            Descriptor::from_identity(&keys[1].id)?,
            Descriptor::from_identity(&keys[2].id)?,
        ],
    };
    #[cfg(feature = "epb4-testnet")]
    if let Some(mode) = std::env::args().nth(1) {
        if mode == "genesis-proof" {
            let mut proofs = Vec::new();
            for (i, k) in keys.iter().take(3).enumerate() {
                let sig = k.sign(&genesis_message(&state, (i + 1) as u8))?;
                proofs.push(serde_json::json!({"role":i+1,"classical":enc(&k.id.classical),"pq":enc(&k.id.pq),"classical_sig":enc(&sig.classical),"pq_sig":enc(&sig.pq)}));
            }
            let v = serde_json::json!({"state":enc(&state.encode()),"profile":enc(&carrier::profile()),"proofs":proofs});
            verify_genesis_document(&v)?;
            println!("{v}");
            return Ok(());
        }
        if mode == "verify-genesis" {
            use std::io::Read;
            let mut data = Vec::new();
            std::io::stdin()
                .take(128 * 1024 + 1)
                .read_to_end(&mut data)?;
            if data.len() > 128 * 1024 {
                return Err(Error::Invalid("proof size"));
            }
            let v = serde_json::from_slice(&data)?;
            verify_genesis_document(&v)?;
            println!("VALID");
            return Ok(());
        }
        return Err(Error::Invalid("mode"));
    }
    let scripts = keys
        .iter()
        .map(|k| k.id.script().map(|s| enc(&s)))
        .collect::<Result<Vec<_>>>()?;
    let mut out = std::io::stdout().lock();
    writeln!(
        out,
        "{}",
        serde_json::json!({"state":enc(&state.encode()),"scripts":scripts,"warning":"PUBLIC REGTEST KEYS; NO VALUE"})
    )?;
    out.flush()?;
    for l in std::io::stdin().lock().lines() {
        let l = l?;
        let v: Vec<&str> = l.split_whitespace().collect();
        let res = (|| -> Result<serde_json::Value> {
            match v.as_slice() {
                ["action", parent, height, before, kind, auth, replacement] => {
                    let height = height.parse::<u32>().map_err(|_| Error::Scope)?;
                    let before = State::decode(&dec(before)?)?;
                    let context = Context {
                        chain: carrier::CHAIN,
                        profile: carrier::profile(),
                        parent: parse_hash(parent)?,
                        parent_height: height,
                    };
                    let a = Keys::new(auth.parse().map_err(|_| Error::Auth)?)?;
                    let n = Keys::new(replacement.parse().map_err(|_| Error::Auth)?)?;
                    let kind = match *kind {
                        "designate" => Kind::Designate,
                        "rotate" => Kind::RotateAuthority,
                        _ => return Err(Error::Scope),
                    };
                    let intent = Intent {
                        chain: context.chain,
                        profile: context.profile,
                        parent: context.parent,
                        prior_state: before.commitment(&context),
                        sequence: before.seq.checked_add(1).ok_or(Error::Scope)?,
                        inclusion_height: height.checked_add(1).ok_or(Error::Scope)?,
                        kind,
                        replacement: n.id.clone(),
                    };
                    let action = Action {
                        auth: a.sign(&intent.authorization_message())?,
                        accept: n.sign(&intent.acceptance_message())?,
                        authority: a.id,
                        intent,
                    };
                    let after = action.next(&context, &before)?;
                    Ok(
                        serde_json::json!({"action":enc(&action.encode()?),"state":enc(&after.encode())}),
                    )
                }
                ["spend", raw] => {
                    let mut r = Request::decode(&dec(raw)?)?;
                    let g = parse_hash(LAB_GENESIS)?;
                    let script = &r
                        .inputs
                        .get(r.selected as usize)
                        .ok_or(Error::Scope)?
                        .fact
                        .script;
                    let k = keys
                        .iter()
                        .find(|k| k.id.script().is_ok_and(|v| &v == script))
                        .ok_or(Error::Auth)?;
                    let proof = k.sign(&r.signing_digest(&g)?)?;
                    r.witness = Witness {
                        classical_key: k.id.classical.clone(),
                        pq_key: k.id.pq.clone(),
                        classical_sig: proof.classical,
                        pq_sig: proof.pq,
                    };
                    r.verify(&g)?;
                    Ok(
                        serde_json::json!({"witness":[enc(&r.witness.classical_key),enc(&r.witness.pq_key),enc(&r.witness.classical_sig),enc(&r.witness.pq_sig)]}),
                    )
                }
                _ => Err(Error::Invalid("command")),
            }
        })();
        match res {
            Ok(x) => writeln!(out, "{x}")?,
            Err(_) => writeln!(out, "{{\"error\":\"fixture rejected\"}}")?,
        };
        out.flush()?;
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
