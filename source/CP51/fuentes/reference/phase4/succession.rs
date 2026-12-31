//! Offline candidate only: no node integration, UTXO mutation, RPC or real keys.
//! Authorization is a distinct credential, not a third monetary recipient.
use bpqa_contracts::SignatureProvider;
use bpqa_modules_classical::Ed25519Provider;
use epb_sidecar::{
    digest,
    policy_v2::{program, Suite},
    Error, Hash, Result,
};

pub const CUSTODIAN_END: u32 = 420481;
pub const CREATOR_END: u32 = 262801;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Identity {
    pub suite: Suite,
    pub classical: Vec<u8>,
    pub pq: Vec<u8>,
}
impl Identity {
    pub fn validate(&self) -> Result<()> {
        if self.classical.len() != 32 || self.pq.len() != self.suite.lengths().0 {
            return Err(Error::Auth);
        }
        Ed25519Provider::new().validate_public_key(&self.classical)?;
        self.suite.provider().validate_public_key(&self.pq)?;
        Ok(())
    }
    pub fn commitment(&self) -> Hash {
        digest(
            b"EPB/4B2/credential/v1",
            &[&self.suite.policy_id(), &self.classical, &self.pq],
        )
    }
    pub fn script(&self) -> Result<Vec<u8>> {
        program(self.suite, &self.classical, &self.pq)
    }
    fn distinct(&self, other: &Self) -> bool {
        self.classical != other.classical && self.pq != other.pq
    }
    fn verify(&self, msg: &Hash, sig: &Proof) -> Result<()> {
        self.validate()?;
        if sig.classical.len() != 64 || sig.pq.len() != self.suite.lengths().1 {
            return Err(Error::Auth);
        }
        Ed25519Provider::new().verify(&self.classical, msg, &sig.classical)?;
        self.suite.provider().verify(&self.pq, msg, &sig.pq)?;
        Ok(())
    }
}
#[derive(Clone, Debug)]
pub struct Proof {
    pub classical: Vec<u8>,
    pub pq: Vec<u8>,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Kind {
    Designate = 1,
    RotateAuthority = 2,
}
#[derive(Clone, Debug)]
pub struct Intent {
    pub chain: Hash,
    pub profile: Hash,
    pub parent: Hash,
    pub prior_state: Hash,
    pub sequence: u64,
    pub inclusion_height: u32,
    pub kind: Kind,
    pub replacement: Identity,
}
impl Intent {
    pub fn commitment(&self) -> Hash {
        digest(
            b"EPB/4B2/limited-transition/v1",
            &[
                &self.chain,
                &self.profile,
                &self.parent,
                &self.prior_state,
                &self.sequence.to_be_bytes(),
                &self.inclusion_height.to_be_bytes(),
                &[self.kind as u8],
                &self.replacement.commitment(),
            ],
        )
    }
    pub fn authorization_message(&self) -> Hash {
        digest(b"EPB/4B2/creator-authorizes/v1", &[&self.commitment()])
    }
    pub fn acceptance_message(&self) -> Hash {
        digest(b"EPB/4B2/replacement-possesses/v1", &[&self.commitment()])
    }
}
#[derive(Clone, Debug)]
pub struct SignedIntent {
    pub intent: Intent,
    pub authorization: Proof,
    pub acceptance: Proof,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Snapshot {
    chain: Hash,
    profile: Hash,
    tip: Hash,
    height: u32,
    sequence: u64,
    personal: Identity,
    custodian: Identity,
    authority: Identity,
}
impl Snapshot {
    // Fixture-only initializer: integration must derive this state from genesis
    // and replay validated blocks, never accept a snapshot from RPC or a peer.
    pub fn fixture(
        chain: Hash,
        economic: Hash,
        tip: Hash,
        height: u32,
        personal: Identity,
        custodian: Identity,
        authority: Identity,
    ) -> Result<Self> {
        if chain == [0; 32] || tip == [0; 32] || height > i32::MAX as u32 {
            return Err(Error::Scope);
        }
        for id in [&personal, &custodian, &authority] {
            id.validate()?;
        }
        if !personal.distinct(&custodian)
            || !personal.distinct(&authority)
            || !custodian.distinct(&authority)
        {
            return Err(Error::Auth);
        }
        // Separate laboratory profile deliberately has no suite retirements.
        // All three known providers are available here only. Not CP16's schedule.
        let profile = digest(
            b"EPB/4B2/profile/v1",
            &[
                &economic,
                &CREATOR_END.to_be_bytes(),
                &CUSTODIAN_END.to_be_bytes(),
                b"KNOWN-SUITES-1-2-3-FIXTURE-NO-RETIREMENT",
            ],
        );
        Ok(Self {
            chain,
            profile,
            tip,
            height,
            sequence: 0,
            personal,
            custodian,
            authority,
        })
    }
    pub fn commitment(&self) -> Hash {
        digest(
            b"EPB/4B2/state/v1",
            &[
                &self.chain,
                &self.profile,
                &self.tip,
                &self.height.to_be_bytes(),
                &self.sequence.to_be_bytes(),
                &self.personal.commitment(),
                &self.custodian.commitment(),
                &self.authority.commitment(),
            ],
        )
    }
    pub fn height(&self) -> u32 {
        self.height
    }
    pub fn tip(&self) -> Hash {
        self.tip
    }
    pub fn sequence(&self) -> u64 {
        self.sequence
    }
    pub fn personal_script(&self) -> Result<Vec<u8>> {
        self.personal.script()
    }
    pub fn custodian_for_next(&self) -> Result<Option<Vec<u8>>> {
        let h = self.height.checked_add(1).ok_or(Error::Scope)?;
        if h >= CUSTODIAN_END {
            Ok(None)
        } else {
            Ok(Some(self.custodian.script()?))
        }
    }
    pub fn proposal(&self, kind: Kind, replacement: Identity) -> Result<Intent> {
        Ok(Intent {
            chain: self.chain,
            profile: self.profile,
            parent: self.tip,
            prior_state: self.commitment(),
            sequence: self.sequence.checked_add(1).ok_or(Error::Scope)?,
            inclusion_height: self.height.checked_add(1).ok_or(Error::Scope)?,
            kind,
            replacement,
        })
    }
    fn apply(
        &self,
        height: u32,
        parent: Hash,
        block: Hash,
        actions: &[SignedIntent],
    ) -> Result<Self> {
        if height != self.height.checked_add(1).ok_or(Error::Scope)?
            || height > i32::MAX as u32
            || parent != self.tip
            || block == [0; 32]
            || block == parent
            || actions.len() > 1
        {
            return Err(Error::Scope);
        }
        let mut next = self.clone();
        if let Some(action) = actions.first() {
            let t = &action.intent;
            // Last possible inclusion is 420479, effective 420480.
            if height >= CUSTODIAN_END - 1
                || t.inclusion_height != height
                || t.chain != self.chain
                || t.profile != self.profile
                || t.parent != self.tip
                || t.prior_state != self.commitment()
                || Some(t.sequence) != self.sequence.checked_add(1)
            {
                return Err(Error::Scope);
            }
            t.replacement.validate()?;
            // Reject reuse of either public key across all currently assigned credentials.
            if !t.replacement.distinct(&self.personal)
                || !t.replacement.distinct(&self.custodian)
                || !t.replacement.distinct(&self.authority)
            {
                return Err(Error::Auth);
            }
            self.authority
                .verify(&t.authorization_message(), &action.authorization)?;
            t.replacement
                .verify(&t.acceptance_message(), &action.acceptance)?;
            match t.kind {
                Kind::Designate => next.custodian = t.replacement.clone(),
                Kind::RotateAuthority => next.authority = t.replacement.clone(),
            }
            next.sequence = t.sequence;
        }
        next.height = height;
        next.tip = block;
        Ok(next)
    }
}
// This history is an in-memory fixture, not a fork-choice or persistent chain DB.
// Only externally validated canonical block facts may be supplied in integration.
pub struct History {
    snapshots: Vec<Snapshot>,
}
impl History {
    pub fn new(anchor: Snapshot) -> Self {
        Self {
            snapshots: vec![anchor],
        }
    }
    pub fn state(&self) -> &Snapshot {
        self.snapshots.last().expect("anchor")
    }
    pub fn connect(
        &mut self,
        height: u32,
        parent: Hash,
        block: Hash,
        actions: &[SignedIntent],
    ) -> Result<Option<Vec<u8>>> {
        if self.snapshots.iter().any(|s| s.tip == block) {
            return Err(Error::Scope);
        }
        let payment = self.state().custodian_for_next()?;
        let next = self.state().apply(height, parent, block, actions)?;
        self.snapshots.push(next);
        // Coinbase of inclusion uses parent state; only subsequent blocks use new state.
        Ok(payment)
    }
    pub fn disconnect(&mut self, block: Hash) -> Result<()> {
        if self.snapshots.len() <= 1 || self.state().tip != block {
            return Err(Error::Scope);
        }
        self.snapshots.pop();
        Ok(())
    }
}
