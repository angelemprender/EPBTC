//! Proposed deterministic signature verification input for an EPB lab witness program.
//! NOT a Bitcoin consensus rule. The calling consensus engine must reconstruct every
//! field from the actual transaction and its validated UTXO view; caller-supplied data
//! is not sufficient. Never send value to the proposed witness program on Bitcoin or EPB lab.
use crate::{
    authorization::{HybridSignature, PublicIdentity, Scope},
    digest, Error, Hash, Result,
};
use bpqa_contracts::base64_bytes;
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
const MAX_MONEY: i64 = 2_100_000_000_000_000;
const MAX_ITEMS: usize = 4096;
const MAX_SCRIPT: usize = 10_000;
const MAX_PREIMAGE: usize = 1024 * 1024;
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Input {
    pub txid: Hash,
    pub vout: u32,
    pub sequence: u32,
    pub amount: i64,
    #[serde(with = "base64_bytes")]
    pub script: Vec<u8>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Output {
    pub amount: i64,
    #[serde(with = "base64_bytes")]
    pub script: Vec<u8>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Context {
    pub scope: Scope,
    pub tx_version: i32,
    pub lock_time: u32,
    pub selected_input: u32,
    pub inputs: Vec<Input>,
    pub outputs: Vec<Output>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub format_version: u16,
    pub context: Context,
    pub identity: PublicIdentity,
    pub signature: HybridSignature,
}
/// Proposed version-2 witness program only; it is NOT protected by present Bitcoin consensus.
pub fn proposed_program(id: Hash) -> Vec<u8> {
    let mut v = vec![0x52, 0x20];
    v.extend_from_slice(&id);
    v
}
fn push_script(out: &mut Vec<u8>, v: &[u8]) -> Result<()> {
    if v.len() > MAX_SCRIPT || out.len() + 4 + v.len() > MAX_PREIMAGE {
        return Err(Error::Invalid("script or context length"));
    }
    out.extend_from_slice(&(v.len() as u32).to_be_bytes());
    out.extend_from_slice(v);
    Ok(())
}
fn total(total: i64, amount: i64) -> Result<i64> {
    if !(0..=MAX_MONEY).contains(&amount) {
        return Err(Error::Invalid("amount"));
    }
    let v = total
        .checked_add(amount)
        .ok_or(Error::Invalid("amount overflow"))?;
    if v > MAX_MONEY {
        return Err(Error::Invalid("amount total"));
    }
    Ok(v)
}
impl Context {
    pub fn signing_digest(&self) -> Result<Hash> {
        if self.inputs.is_empty()
            || self.outputs.is_empty()
            || self.inputs.len() > MAX_ITEMS
            || self.outputs.len() > MAX_ITEMS
            || self.selected_input as usize >= self.inputs.len()
        {
            return Err(Error::Invalid("transaction shape"));
        }
        let mut p = Vec::new();
        p.extend_from_slice(&self.tx_version.to_be_bytes());
        p.extend_from_slice(&self.lock_time.to_be_bytes());
        p.extend_from_slice(&self.selected_input.to_be_bytes());
        p.extend_from_slice(&(self.inputs.len() as u32).to_be_bytes());
        let mut seen = BTreeSet::new();
        let mut input_total = 0;
        for i in &self.inputs {
            if i.txid == [0; 32] || !seen.insert((i.txid, i.vout)) {
                return Err(Error::Invalid("null or duplicate prevout"));
            }
            input_total = total(input_total, i.amount)?;
            p.extend_from_slice(&i.txid);
            p.extend_from_slice(&i.vout.to_be_bytes());
            p.extend_from_slice(&i.sequence.to_be_bytes());
            p.extend_from_slice(&i.amount.to_be_bytes());
            push_script(&mut p, &i.script)?;
        }
        p.extend_from_slice(&(self.outputs.len() as u32).to_be_bytes());
        let mut output_total = 0;
        for o in &self.outputs {
            output_total = total(output_total, o.amount)?;
            p.extend_from_slice(&o.amount.to_be_bytes());
            push_script(&mut p, &o.script)?;
        }
        if output_total > input_total || p.len() > MAX_PREIMAGE {
            return Err(Error::Invalid("conservation or context length"));
        }
        // All inputs, prevout amounts and scripts, sequences, outputs and transaction locktime.
        // SIGHASH_ALL equivalent only, no alternative flags.
        Ok(digest(
            b"EPB/proposed-witness-spend/v1",
            &[&self.scope.commitment(), &p],
        ))
    }
}
impl Request {
    pub fn verify(&self, expected: &Scope) -> Result<()> {
        if self.format_version != 1 || &self.context.scope != expected {
            return Err(Error::Scope);
        }
        let d = self.context.signing_digest()?;
        let selected = &self.context.inputs[self.context.selected_input as usize];
        if selected.script != proposed_program(self.identity.id()) {
            return Err(Error::Auth);
        }
        self.identity.verify(&d, &self.signature)
    }
}
