//! EPB phase-3A: versioned authorization for a *private* lab.
//! A versioned output retains its verification suite for its lifetime.
//! CP14: C++ mandatory gate uses the same generated suite registry.
use crate::{
    authorization::Scope,
    consensus_candidate::{Context, Input, Output},
    digest, Error, Hash, Result,
};
use bpqa_contracts::SignatureProvider;
use bpqa_modules_classical::Ed25519Provider;
use bpqa_modules_pqc::{MlDsaProvider, SlhDsaProvider};
use std::io::{Cursor, Read};

pub const MAX_REQUEST: usize = 2 * 1024 * 1024;
pub const MAX_ITEMS: usize = 4096;
pub const MAX_SCRIPT: usize = 10_000;
#[cfg(not(feature = "epb4-regtest"))]
pub const LAB_GENESIS: &str = "3a82df62667c5478fc77a9c6a606a9eaa065079cd1330e68ece082d36e5c9af9";
#[cfg(all(feature = "epb4-regtest", not(feature = "epb4-testnet")))]
pub const LAB_GENESIS: &str = include!("../../reference/phase4/regtest_genesis_string.in");
#[cfg(feature = "epb4-testnet")]
pub const LAB_GENESIS: &str = crate::CANDIDATE_GENESIS;

pub use crate::suite_registry::Suite;
use crate::suite_registry::{MAX_PQ_KEY, MAX_PQ_SIGNATURE};
impl Suite {
    pub fn policy_id(self) -> Hash {
        let (pk, sig) = self.lengths();
        digest(
            b"EPB/phase3/suite/v1",
            &[
                &[self as u8],
                b"ed25519",
                self.algorithm(),
                &32_u32.to_be_bytes(),
                &64_u32.to_be_bytes(),
                &(pk as u32).to_be_bytes(),
                &(sig as u32).to_be_bytes(),
            ],
        )
    }
    pub fn provider(self) -> Box<dyn SignatureProvider> {
        match self {
            Self::MlDsa => Box::new(MlDsaProvider::new()),
            Self::SlhDsa => Box::new(SlhDsaProvider::new()),
            Self::MlDsa87 => Box::new(crate::ml_dsa87::MlDsa87Provider::new()),
        }
    }
}
pub fn program(suite: Suite, classical: &[u8], pq: &[u8]) -> Result<Vec<u8>> {
    if classical.len() != 32 || pq.len() != suite.lengths().0 {
        return Err(Error::Auth);
    }
    let id = digest(
        b"EPB/phase3/identity/v1",
        &[&suite.policy_id(), classical, pq],
    );
    let mut script = vec![0x52, 0x21, suite as u8];
    script.extend_from_slice(&id);
    Ok(script)
}
/// Only the exact 32-byte legacy proposal and the new 33-byte version-2
/// reserved encodings are recognized. Ordinary Bitcoin scripts stay ordinary.
pub fn classify(script: &[u8]) -> Result<Option<Suite>> {
    if script.len() == 34 && script[..2] == [0x52, 0x20] {
        return Err(Error::Invalid("legacy candidate reserved, disabled"));
    }
    if script.len() == 35 && script[..2] == [0x52, 0x21] {
        return Suite::parse(script[2]).map(Some);
    }
    Ok(None)
}
pub fn check_creation(script: &[u8], height: u32) -> Result<()> {
    match classify(script)? {
        Some(suite) if !suite.creation_allowed(height) => {
            return Err(Error::Invalid("suite unavailable for new output"));
        }
        _ => {}
    }
    Ok(())
}

#[derive(Clone, Debug)]
pub struct Prevout {
    pub fact: Input,
    /// Chain metadata from the C++ UTXO view; not signed since reorgs can change it.
    pub created: u32,
}
#[derive(Clone, Debug)]
pub struct Witness {
    pub classical_key: Vec<u8>,
    pub pq_key: Vec<u8>,
    pub classical_sig: Vec<u8>,
    pub pq_sig: Vec<u8>,
}
#[derive(Clone, Debug)]
pub struct Request {
    pub genesis: Hash,
    pub height: u32,
    pub tx_version: i32,
    pub lock_time: u32,
    pub selected: u32,
    pub inputs: Vec<Prevout>,
    pub outputs: Vec<Output>,
    pub witness: Witness,
}
impl Request {
    fn selected_suite(&self, genesis: &Hash) -> Result<Suite> {
        if &self.genesis != genesis || self.height == 0 || self.height > i32::MAX as u32 {
            return Err(Error::Scope);
        }
        if self.inputs.is_empty()
            || self.outputs.is_empty()
            || self.inputs.len() > MAX_ITEMS
            || self.outputs.len() > MAX_ITEMS
        {
            return Err(Error::Invalid("transaction shape"));
        }
        let selected = self
            .inputs
            .get(self.selected as usize)
            .ok_or(Error::Invalid("selected input"))?;
        for i in &self.inputs {
            if i.created > self.height {
                return Err(Error::Invalid("prevout height"));
            }
            if classify(&i.fact.script)?.is_some() {
                check_creation(&i.fact.script, i.created)?;
            }
        }
        for o in &self.outputs {
            check_creation(&o.script, self.height)?;
        }
        classify(&selected.fact.script)?.ok_or(Error::Invalid("not a reserved input"))
    }
    pub fn signing_digest(&self, genesis: &Hash) -> Result<Hash> {
        let suite = self.selected_suite(genesis)?;
        let ctx = Context {
            scope: Scope {
                genesis: self.genesis,
                policy: suite.policy_id(),
                epoch: suite as u32,
            },
            tx_version: self.tx_version,
            lock_time: self.lock_time,
            selected_input: self.selected,
            inputs: self.inputs.iter().map(|p| p.fact.clone()).collect(),
            outputs: self.outputs.clone(),
        };
        Ok(digest(b"EPB/phase3/spend/v1", &[&ctx.signing_digest()?]))
    }
    pub fn verify(&self, genesis: &Hash) -> Result<()> {
        let suite = self.selected_suite(genesis)?;
        let w = &self.witness;
        let (pk, sig) = suite.lengths();
        if w.classical_key.len() != 32
            || w.pq_key.len() != pk
            || w.classical_sig.len() != 64
            || w.pq_sig.len() != sig
            || program(suite, &w.classical_key, &w.pq_key)?
                != self.inputs[self.selected as usize].fact.script
        {
            return Err(Error::Auth);
        }
        let t = self.signing_digest(genesis)?;
        // Do not convert operational provider errors to cryptographic INVALID.
        let classic = Ed25519Provider::new();
        classic.validate_public_key(&w.classical_key)?;
        classic.verify(&w.classical_key, &t, &w.classical_sig)?;
        let pq = suite.provider();
        pq.validate_public_key(&w.pq_key)?;
        pq.verify(&w.pq_key, &t, &w.pq_sig)?;
        Ok(())
    }
    pub fn encode(&self) -> Result<Vec<u8>> {
        if self.inputs.len() > MAX_ITEMS || self.outputs.len() > MAX_ITEMS {
            return Err(Error::Invalid("transaction shape"));
        }
        let mut b = b"EPB3\x01".to_vec();
        b.extend_from_slice(&self.genesis);
        b.extend_from_slice(&self.height.to_be_bytes());
        b.extend_from_slice(&self.tx_version.to_be_bytes());
        b.extend_from_slice(&self.lock_time.to_be_bytes());
        b.extend_from_slice(&self.selected.to_be_bytes());
        b.extend_from_slice(&(self.inputs.len() as u32).to_be_bytes());
        for i in &self.inputs {
            b.extend_from_slice(&i.fact.txid);
            b.extend_from_slice(&i.fact.vout.to_be_bytes());
            b.extend_from_slice(&i.fact.sequence.to_be_bytes());
            b.extend_from_slice(&i.fact.amount.to_be_bytes());
            b.extend_from_slice(&i.created.to_be_bytes());
            push(&mut b, &i.fact.script, MAX_SCRIPT)?;
        }
        b.extend_from_slice(&(self.outputs.len() as u32).to_be_bytes());
        for o in &self.outputs {
            b.extend_from_slice(&o.amount.to_be_bytes());
            push(&mut b, &o.script, MAX_SCRIPT)?;
        }
        push(&mut b, &self.witness.classical_key, 32)?;
        push(&mut b, &self.witness.pq_key, MAX_PQ_KEY)?;
        push(&mut b, &self.witness.classical_sig, 64)?;
        push(&mut b, &self.witness.pq_sig, MAX_PQ_SIGNATURE)?;
        Ok(b)
    }
    /// Malformed *local wire* means unavailable, not a verdict about a peer.
    pub fn decode(bytes: &[u8]) -> Result<Self> {
        if bytes.len() > MAX_REQUEST {
            return Err(Error::Invalid("frame too large"));
        }
        let mut r = Cursor::new(bytes);
        if read::<5>(&mut r)? != *b"EPB3\x01" {
            return Err(Error::Invalid("wire version"));
        }
        let genesis = read::<32>(&mut r)?;
        let height = u32::from_be_bytes(read(&mut r)?);
        let tx_version = i32::from_be_bytes(read(&mut r)?);
        let lock_time = u32::from_be_bytes(read(&mut r)?);
        let selected = u32::from_be_bytes(read(&mut r)?);
        let n_in = count(&mut r)?;
        let mut inputs = Vec::with_capacity(n_in);
        for _ in 0..n_in {
            let txid = read(&mut r)?;
            let vout = u32::from_be_bytes(read(&mut r)?);
            let sequence = u32::from_be_bytes(read(&mut r)?);
            let amount = i64::from_be_bytes(read(&mut r)?);
            let created = u32::from_be_bytes(read(&mut r)?);
            inputs.push(Prevout {
                fact: Input {
                    txid,
                    vout,
                    sequence,
                    amount,
                    script: blob(&mut r, MAX_SCRIPT)?,
                },
                created,
            });
        }
        let n_out = count(&mut r)?;
        let mut outputs = Vec::with_capacity(n_out);
        for _ in 0..n_out {
            outputs.push(Output {
                amount: i64::from_be_bytes(read(&mut r)?),
                script: blob(&mut r, MAX_SCRIPT)?,
            });
        }
        let witness = Witness {
            classical_key: blob(&mut r, 32)?,
            pq_key: blob(&mut r, MAX_PQ_KEY)?,
            classical_sig: blob(&mut r, 64)?,
            pq_sig: blob(&mut r, MAX_PQ_SIGNATURE)?,
        };
        if r.position() != bytes.len() as u64 {
            return Err(Error::Invalid("trailing wire bytes"));
        }
        Ok(Self {
            genesis,
            height,
            tx_version,
            lock_time,
            selected,
            inputs,
            outputs,
            witness,
        })
    }
}
fn push(b: &mut Vec<u8>, v: &[u8], max: usize) -> Result<()> {
    if v.len() > max || b.len() + 4 + v.len() > MAX_REQUEST {
        return Err(Error::Invalid("field length"));
    }
    b.extend_from_slice(&(v.len() as u32).to_be_bytes());
    b.extend_from_slice(v);
    Ok(())
}
fn read<const N: usize>(r: &mut Cursor<&[u8]>) -> Result<[u8; N]> {
    let mut b = [0; N];
    r.read_exact(&mut b)?;
    Ok(b)
}
fn count(r: &mut Cursor<&[u8]>) -> Result<usize> {
    let n = u32::from_be_bytes(read(r)?) as usize;
    if n > MAX_ITEMS {
        return Err(Error::Invalid("item count"));
    }
    Ok(n)
}
fn blob(r: &mut Cursor<&[u8]>, max: usize) -> Result<Vec<u8>> {
    let n = u32::from_be_bytes(read(r)?) as usize;
    if n > max || n > r.get_ref().len().saturating_sub(r.position() as usize) {
        return Err(Error::Invalid("field length"));
    }
    let mut b = vec![0; n];
    r.read_exact(&mut b)?;
    Ok(b)
}
