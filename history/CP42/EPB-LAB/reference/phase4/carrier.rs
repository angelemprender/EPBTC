//! CP20 4B3A: offline canonical state/action carrier and worker contract.
//! Synthetic chain scope; not a consensus implementation or network service.
use crate::succession::{Identity, Intent, Kind, Proof, CUSTODIAN_END};
use bpqa_contracts::SignatureProvider;
use bpqa_modules_classical::Ed25519Provider;
use epb_sidecar::{digest, parse_hash, policy_v2::Suite, Error, Hash, Result};

pub const STATE_MAGIC: &[u8; 5] = b"EPBS\x01";
pub const ACTION_MAGIC: &[u8; 5] = b"EPBA\x01";
pub const REQUEST_MAGIC: &[u8; 5] = b"EPBW\x01";
pub const STATE_LEN: usize = 400;
pub const MAX_ACTION: usize = 48 * 1024;
pub const MAX_REQUEST: usize = 5 + 32 * 3 + 4 + 2 * STATE_LEN + 4 + MAX_ACTION;
#[cfg(not(feature = "epb4-regtest"))]
pub const CHAIN: Hash = [0x42; 32]; // Synthetic CP20 fixture, NOT a genesis hash!
#[cfg(all(feature = "epb4-regtest", not(feature = "epb4-testnet")))]
pub const CHAIN: Hash = include!("regtest_genesis_array.in");
#[cfg(all(feature = "epb4-testnet", not(feature = "epb5-rehearsal")))]
pub const CHAIN: Hash = include!("testnet_genesis_array.in");
#[cfg(feature = "epb5-rehearsal")]
pub const CHAIN: Hash = include!("../phase5/genesis_array.in");
#[cfg(feature = "epb4-testnet")]
pub fn profile() -> Hash {
    parse_hash(epb_sidecar::CANDIDATE_PROFILE).expect("fixed candidate profile")
}
#[cfg(not(feature = "epb4-testnet"))]
pub fn profile() -> Hash {
    let economic = parse_hash("abb6a216f0559c0c67c710f3f90a07fb3da724abbe042fbaab290069aa0173e9")
        .expect("fixed CP18 hash");
    digest(
        b"EPB/4B2/profile/v1",
        &[
            &economic,
            &262801_u32.to_be_bytes(),
            &CUSTODIAN_END.to_be_bytes(),
            b"KNOWN-SUITES-1-2-3-FIXTURE-NO-RETIREMENT",
        ],
    )
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Descriptor {
    pub suite: Suite,
    pub id: Hash,
    pub classical: Hash,
    pub pq: Hash,
    pub program: Hash,
}
impl Descriptor {
    pub fn from_identity(i: &Identity) -> Result<Self> {
        i.validate()?;
        let script = i.script()?;
        Ok(Self {
            suite: i.suite,
            id: i.commitment(),
            classical: digest(b"EPB/4B3/key/classical/v1", &[&i.classical]),
            pq: digest(b"EPB/4B3/key/pq/v1", &[&i.pq]),
            program: script[3..].try_into().map_err(|_| Error::Auth)?,
        })
    }
    fn distinct(&self, other: &Self) -> bool {
        self.classical != other.classical
            && self.pq != other.pq
            && self.id != other.id
            && (self.suite != other.suite || self.program != other.program)
    }
    fn encode(&self, b: &mut Vec<u8>) {
        b.push(self.suite as u8);
        for h in [&self.id, &self.classical, &self.pq, &self.program] {
            b.extend_from_slice(h);
        }
    }
    fn decode(r: &mut Reader<'_>) -> Result<Self> {
        let d = Self {
            suite: Suite::parse(r.u8()?)?,
            id: r.hash()?,
            classical: r.hash()?,
            pq: r.hash()?,
            program: r.hash()?,
        };
        if [&d.id, &d.classical, &d.pq, &d.program]
            .iter()
            .any(|h| **h == [0; 32])
        {
            return Err(Error::Invalid("zero commitment"));
        }
        Ok(d)
    }
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct State {
    pub seq: u64,
    pub roles: [Descriptor; 3],
} // 01,02,designation
impl State {
    pub fn encode(&self) -> Vec<u8> {
        let mut b = STATE_MAGIC.to_vec();
        b.extend_from_slice(&self.seq.to_be_bytes());
        for d in &self.roles {
            d.encode(&mut b);
        }
        b
    }
    pub fn decode(b: &[u8]) -> Result<Self> {
        if b.len() != STATE_LEN {
            return Err(Error::Invalid("state size"));
        }
        let mut r = Reader(b);
        r.magic(STATE_MAGIC)?;
        let st = Self {
            seq: r.u64()?,
            roles: [
                Descriptor::decode(&mut r)?,
                Descriptor::decode(&mut r)?,
                Descriptor::decode(&mut r)?,
            ],
        };
        r.end()?;
        for (j, d) in st.roles.iter().enumerate() {
            if st.roles[..j].iter().any(|p| !d.distinct(p)) {
                return Err(Error::Auth);
            }
        }
        Ok(st)
    }
    pub fn commitment(&self, c: &Context) -> Hash {
        digest(
            b"EPB/4B2/state/v1",
            &[
                &c.chain,
                &c.profile,
                &c.parent,
                &c.parent_height.to_be_bytes(),
                &self.seq.to_be_bytes(),
                &self.roles[0].id,
                &self.roles[1].id,
                &self.roles[2].id,
            ],
        )
    }
}
#[derive(Clone, Debug)]
pub struct Context {
    pub chain: Hash,
    pub profile: Hash,
    pub parent: Hash,
    pub parent_height: u32,
}
impl Context {
    fn valid(&self) -> bool {
        self.chain == CHAIN
            && self.profile == profile()
            && self.parent != [0; 32]
            && (self.parent_height >= 1 || self.parent == self.chain)
            && self.parent_height < (i32::MAX as u32)
    }
}
#[derive(Clone, Debug)]
pub struct Action {
    pub intent: Intent,
    pub authority: Identity,
    pub auth: Proof,
    pub accept: Proof,
}
fn enc_identity(b: &mut Vec<u8>, i: &Identity) -> Result<()> {
    if i.classical.len() != 32 || i.pq.len() != i.suite.lengths().0 {
        return Err(Error::Auth);
    }
    b.push(i.suite as u8);
    b.extend_from_slice(&i.classical);
    b.extend_from_slice(&i.pq);
    Ok(())
}
fn dec_identity(r: &mut Reader<'_>) -> Result<Identity> {
    let suite = Suite::parse(r.u8()?)?;
    Ok(Identity {
        suite,
        classical: r.take(32)?.to_vec(),
        pq: r.take(suite.lengths().0)?.to_vec(),
    })
}
fn enc_proof(b: &mut Vec<u8>, p: &Proof, s: Suite) -> Result<()> {
    if p.classical.len() != 64 || p.pq.len() != s.lengths().1 {
        return Err(Error::Auth);
    }
    b.extend_from_slice(&p.classical);
    b.extend_from_slice(&p.pq);
    Ok(())
}
fn dec_proof(r: &mut Reader<'_>, s: Suite) -> Result<Proof> {
    Ok(Proof {
        classical: r.take(64)?.to_vec(),
        pq: r.take(s.lengths().1)?.to_vec(),
    })
}
impl Action {
    pub fn encode(&self) -> Result<Vec<u8>> {
        let t = &self.intent;
        let mut b = ACTION_MAGIC.to_vec();
        for h in [&t.chain, &t.profile, &t.parent, &t.prior_state] {
            b.extend_from_slice(h);
        }
        b.extend_from_slice(&t.sequence.to_be_bytes());
        b.extend_from_slice(&t.inclusion_height.to_be_bytes());
        b.push(t.kind as u8);
        enc_identity(&mut b, &self.authority)?;
        enc_identity(&mut b, &t.replacement)?;
        enc_proof(&mut b, &self.auth, self.authority.suite)?;
        enc_proof(&mut b, &self.accept, t.replacement.suite)?;
        if b.len() > MAX_ACTION {
            return Err(Error::Invalid("action size"));
        }
        Ok(b)
    }
    pub fn decode(b: &[u8]) -> Result<Self> {
        if b.len() > MAX_ACTION {
            return Err(Error::Invalid("action size"));
        }
        let mut r = Reader(b);
        r.magic(ACTION_MAGIC)?;
        let chain = r.hash()?;
        let profile = r.hash()?;
        let parent = r.hash()?;
        let prior_state = r.hash()?;
        let sequence = r.u64()?;
        let inclusion_height = r.u32()?;
        let kind = match r.u8()? {
            1 => Kind::Designate,
            2 => Kind::RotateAuthority,
            _ => return Err(Error::Invalid("action type")),
        };
        let authority = dec_identity(&mut r)?;
        let replacement = dec_identity(&mut r)?;
        let auth = dec_proof(&mut r, authority.suite)?;
        let accept = dec_proof(&mut r, replacement.suite)?;
        r.end()?;
        Ok(Self {
            intent: Intent {
                chain,
                profile,
                parent,
                prior_state,
                sequence,
                inclusion_height,
                kind,
                replacement,
            },
            authority,
            auth,
            accept,
        })
    }
    pub fn next(&self, c: &Context, parent: &State) -> Result<State> {
        let t = &self.intent;
        if !c.valid()
            || t.chain != c.chain
            || t.profile != c.profile
            || t.parent != c.parent
            || t.prior_state != parent.commitment(c)
            || Some(t.sequence) != parent.seq.checked_add(1)
            || t.inclusion_height != c.parent_height + 1
            || t.inclusion_height >= CUSTODIAN_END - 1
        {
            return Err(Error::Scope);
        }
        if Descriptor::from_identity(&self.authority)? != parent.roles[2] {
            return Err(Error::Auth);
        }
        let new = Descriptor::from_identity(&t.replacement)?;
        if parent.roles.iter().any(|x| !new.distinct(x)) {
            return Err(Error::Auth);
        }
        verify(&self.authority, &t.authorization_message(), &self.auth)?;
        verify(&t.replacement, &t.acceptance_message(), &self.accept)?;
        let mut next = parent.clone();
        next.seq = t.sequence;
        next.roles[match t.kind {
            Kind::Designate => 1,
            Kind::RotateAuthority => 2,
        }] = new;
        Ok(next)
    }
}
fn verify(i: &Identity, msg: &Hash, p: &Proof) -> Result<()> {
    i.validate()?;
    if p.classical.len() != 64 || p.pq.len() != i.suite.lengths().1 {
        return Err(Error::Auth);
    }
    Ed25519Provider::new().verify(&i.classical, msg, &p.classical)?;
    i.suite.provider().verify(&i.pq, msg, &p.pq)?;
    Ok(())
}
pub struct Request<'a> {
    pub context: Context,
    pub before: State,
    pub after: State,
    pub action: &'a [u8],
}
impl<'a> Request<'a> {
    pub fn encode(&self) -> Result<Vec<u8>> {
        if self.action.is_empty() || self.action.len() > MAX_ACTION {
            return Err(Error::Invalid("action size"));
        }
        let mut b = REQUEST_MAGIC.to_vec();
        for h in [
            &self.context.chain,
            &self.context.profile,
            &self.context.parent,
        ] {
            b.extend_from_slice(h);
        }
        b.extend_from_slice(&self.context.parent_height.to_be_bytes());
        b.extend_from_slice(&self.before.encode());
        b.extend_from_slice(&self.after.encode());
        b.extend_from_slice(&(self.action.len() as u32).to_be_bytes());
        b.extend_from_slice(self.action);
        Ok(b)
    }
    // Outer frame comes only from native code; malformed frame is operational.
    pub fn decode(b: &'a [u8]) -> Result<Self> {
        if b.len() > MAX_REQUEST {
            return Err(Error::Invalid("request size"));
        }
        let mut r = Reader(b);
        r.magic(REQUEST_MAGIC)?;
        let context = Context {
            chain: r.hash()?,
            profile: r.hash()?,
            parent: r.hash()?,
            parent_height: r.u32()?,
        };
        if !context.valid() {
            return Err(Error::Scope);
        }
        let before = State::decode(r.take(STATE_LEN)?)?;
        let after = State::decode(r.take(STATE_LEN)?)?;
        let n = r.u32()? as usize;
        if n == 0 || n > MAX_ACTION {
            return Err(Error::Invalid("action size"));
        }
        let action = r.take(n)?;
        r.end()?;
        Ok(Self {
            context,
            before,
            after,
            action,
        })
    }
    pub fn verify(&self) -> Result<()> {
        let expected = Action::decode(self.action)?.next(&self.context, &self.before)?;
        if expected != self.after {
            return Err(Error::Auth);
        }
        Ok(())
    }
}
struct Reader<'a>(&'a [u8]);
impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8]> {
        let p = self.0.get(..n).ok_or(Error::Invalid("truncated"))?;
        self.0 = &self.0[n..];
        Ok(p)
    }
    fn magic(&mut self, m: &[u8]) -> Result<()> {
        if self.take(m.len())? != m {
            return Err(Error::Invalid("version"));
        }
        Ok(())
    }
    fn u8(&mut self) -> Result<u8> {
        Ok(self.take(1)?[0])
    }
    fn u32(&mut self) -> Result<u32> {
        Ok(u32::from_be_bytes(
            self.take(4)?.try_into().expect("length"),
        ))
    }
    fn u64(&mut self) -> Result<u64> {
        Ok(u64::from_be_bytes(
            self.take(8)?.try_into().expect("length"),
        ))
    }
    fn hash(&mut self) -> Result<Hash> {
        Ok(self.take(32)?.try_into().expect("length"))
    }
    fn end(&self) -> Result<()> {
        if !self.0.is_empty() {
            return Err(Error::Invalid("trailing bytes"));
        }
        Ok(())
    }
}
