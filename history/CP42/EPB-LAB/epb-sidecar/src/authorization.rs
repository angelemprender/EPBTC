//! Candidate authorization for test vectors, NOT enforced by Bitcoin script/consensus.
use crate::{digest, Error, Hash, Result};
use bpqa_contracts::{base64_bytes, RawKeyPair, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use bpqa_modules_pqc::MlDsaProvider;
use serde::{Deserialize, Serialize};
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PublicIdentity {
    #[serde(with = "base64_bytes")]
    pub classical: Vec<u8>,
    #[serde(with = "base64_bytes")]
    pub pq: Vec<u8>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct HybridSignature {
    #[serde(with = "base64_bytes")]
    pub classical: Vec<u8>,
    #[serde(with = "base64_bytes")]
    pub pq: Vec<u8>,
}
impl PublicIdentity {
    pub fn validate(&self) -> Result<()> {
        if self.classical.len() != 32 || self.pq.len() != 1952 {
            return Err(Error::Auth);
        }
        Ed25519Provider::new().validate_public_key(&self.classical)?;
        MlDsaProvider::new().validate_public_key(&self.pq)?;
        Ok(())
    }
    pub fn id(&self) -> Hash {
        digest(b"EPB/hybrid-identity/v1", &[&self.classical, &self.pq])
    }
    pub fn verify(&self, message: &Hash, signature: &HybridSignature) -> Result<()> {
        self.validate()?;
        if signature.classical.len() != 64 || signature.pq.len() != 3309 {
            return Err(Error::Auth);
        }
        Ed25519Provider::new()
            .verify(&self.classical, message, &signature.classical)
            .map_err(|_| Error::Auth)?;
        MlDsaProvider::new()
            .verify(&self.pq, message, &signature.pq)
            .map_err(|_| Error::Auth)?;
        Ok(())
    }
}
pub struct Identity {
    classical: RawKeyPair,
    pq: RawKeyPair,
}
impl Identity {
    /// Deliberately lab-only local credentials. Do not use these as production key storage.
    pub fn from_test_seeds(bytes: &[u8]) -> Result<Self> {
        if bytes.len() != 64 {
            return Err(Error::Invalid("identity seed length"));
        }
        let classical_secret = bpqa_contracts::SecretBytes::new(bytes[..32].to_vec())?;
        let pq_secret = bpqa_contracts::SecretBytes::new(bytes[32..].to_vec())?;
        let classical = RawKeyPair {
            public_key: Ed25519Provider::new().public_key(&classical_secret)?,
            secret_key: classical_secret,
        };
        let pq = RawKeyPair {
            public_key: MlDsaProvider::new().public_key(&pq_secret)?,
            secret_key: pq_secret,
        };
        Ok(Self { classical, pq })
    }
    pub fn ephemeral_test_identity() -> Result<Self> {
        Ok(Self {
            classical: Ed25519Provider::new().generate_keypair()?,
            pq: MlDsaProvider::new().generate_keypair()?,
        })
    }
    pub fn public(&self) -> PublicIdentity {
        PublicIdentity {
            classical: self.classical.public_key.clone(),
            pq: self.pq.public_key.clone(),
        }
    }
    pub fn sign(&self, message: &Hash) -> Result<HybridSignature> {
        Ok(HybridSignature {
            classical: Ed25519Provider::new().sign(&self.classical.secret_key, message)?,
            pq: MlDsaProvider::new().sign(&self.pq.secret_key, message)?,
        })
    }
}
#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct Scope {
    pub genesis: Hash,
    pub policy: Hash,
    pub epoch: u32,
}
impl Scope {
    pub fn commitment(&self) -> Hash {
        digest(
            b"EPB/scope/v1",
            &[&self.genesis, &self.policy, &self.epoch.to_be_bytes()],
        )
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SpendIntent {
    pub scope: Scope,
    pub txid: Hash,
    pub vout: u32,
    pub transaction_digest: Hash,
    pub prevout_value: i64,
    pub prevout_script_digest: Hash,
    pub signer: Hash,
}
impl SpendIntent {
    pub fn commitment(&self) -> Result<Hash> {
        if !(0..=2_100_000_000_000_000).contains(&self.prevout_value) {
            return Err(Error::Invalid("prevout amount"));
        }
        Ok(digest(
            b"EPB/spend-intent/test-v1",
            &[
                &self.scope.commitment(),
                &self.txid,
                &self.vout.to_be_bytes(),
                &self.transaction_digest,
                &self.prevout_value.to_be_bytes(),
                &self.prevout_script_digest,
                &self.signer,
            ],
        ))
    }
    pub fn verify(
        &self,
        expected_scope: &Scope,
        expected_identity: &PublicIdentity,
        sig: &HybridSignature,
    ) -> Result<()> {
        if &self.scope != expected_scope || self.signer != expected_identity.id() {
            return Err(Error::Scope);
        }
        expected_identity.verify(&self.commitment()?, sig)
    }
}
/// Dual authorization of a rotation, not a global policy or treasury consensus rule.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rotation {
    pub before: Scope,
    pub after: Scope,
    pub old: Hash,
    pub new: Hash,
    pub activation_height: u32,
}
impl Rotation {
    pub fn commitment(&self) -> Result<Hash> {
        if self.before.genesis != self.after.genesis
            || self.before.epoch.checked_add(1) != Some(self.after.epoch)
            || self.old == self.new
            || self.activation_height == 0
        {
            return Err(Error::Scope);
        }
        Ok(digest(
            b"EPB/identity-rotation/test-v1",
            &[
                &self.before.commitment(),
                &self.after.commitment(),
                &self.old,
                &self.new,
                &self.activation_height.to_be_bytes(),
            ],
        ))
    }
    pub fn verify(
        &self,
        scheduled: &Scope,
        at_height: u32,
        old: &PublicIdentity,
        new: &PublicIdentity,
        old_sig: &HybridSignature,
        new_sig: &HybridSignature,
    ) -> Result<()> {
        if &self.after != scheduled
            || at_height < self.activation_height
            || old.id() != self.old
            || new.id() != self.new
        {
            return Err(Error::Scope);
        }
        let t = self.commitment()?;
        old.verify(&t, old_sig)?;
        new.verify(&t, new_sig)
    }
}
