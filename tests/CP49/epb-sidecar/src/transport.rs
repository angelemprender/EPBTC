//! Experimental hybrid handshake and record prototype. NOT audited TLS, not a P2P consensus protocol.
//! Uses BPQA primitives, HKDF-SHA256 and ChaCha20-Poly1305. No algorithm fallback.
use crate::{
    authorization::{HybridSignature, Identity, PublicIdentity, Scope},
    digest, Error, Hash, Result,
};
use bpqa_contracts::{base64_bytes, KemProvider, RawKeyPair, SecretBytes};
use bpqa_modules_classical::DhKemProvider;
use bpqa_modules_pqc::MlKemProvider;
use chacha20poly1305::{
    aead::{Aead, KeyInit, Payload},
    ChaCha20Poly1305, Nonce,
};
use hkdf::Hkdf;
use serde::{Deserialize, Serialize};
use sha2::Sha256;
use zeroize::Zeroizing;
const VERSION: u16 = 1;
const SUITE: u16 = 1;
pub const MAX_PAYLOAD: usize = 64 * 1024;
const MAX_RECORDS: u64 = 1 << 24;
fn random_hash() -> Result<Hash> {
    let mut n = [0; 32];
    getrandom::fill(&mut n).map_err(|_| Error::Auth)?;
    Ok(n)
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Hello {
    pub version: u16,
    pub suite: u16,
    pub scope: Scope,
    pub initiator: Hash,
    pub responder: Hash,
    pub nonce: Hash,
    #[serde(with = "base64_bytes")]
    pub classical: Vec<u8>,
    #[serde(with = "base64_bytes")]
    pub pq: Vec<u8>,
    pub signature: HybridSignature,
}
impl Hello {
    fn hash(&self) -> Hash {
        digest(
            b"EPB/handshake/hello/v1",
            &[
                &self.version.to_be_bytes(),
                &self.suite.to_be_bytes(),
                &self.scope.commitment(),
                &self.initiator,
                &self.responder,
                &self.nonce,
                &self.classical,
                &self.pq,
            ],
        )
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Reply {
    pub hello: Hash,
    pub nonce: Hash,
    #[serde(with = "base64_bytes")]
    pub classical: Vec<u8>,
    #[serde(with = "base64_bytes")]
    pub pq: Vec<u8>,
    pub signature: HybridSignature,
}
impl Reply {
    fn hash(&self) -> Hash {
        digest(
            b"EPB/handshake/reply/v1",
            &[&self.hello, &self.nonce, &self.classical, &self.pq],
        )
    }
}
fn blank() -> HybridSignature {
    HybridSignature {
        classical: vec![],
        pq: vec![],
    }
}
pub struct Initiator {
    hello: Hello,
    classical: RawKeyPair,
    pq: RawKeyPair,
    peer: PublicIdentity,
}
impl Initiator {
    pub fn start(local: &Identity, peer: PublicIdentity, scope: Scope) -> Result<(Self, Hello)> {
        peer.validate()?;
        if local.public().id() == peer.id() {
            return Err(Error::Scope);
        }
        let classical = DhKemProvider::new().generate_keypair()?;
        let pq = MlKemProvider::new().generate_keypair()?;
        let mut hello = Hello {
            version: VERSION,
            suite: SUITE,
            scope,
            initiator: local.public().id(),
            responder: peer.id(),
            nonce: random_hash()?,
            classical: classical.public_key.clone(),
            pq: pq.public_key.clone(),
            signature: blank(),
        };
        hello.signature = local.sign(&hello.hash())?;
        Ok((
            Self {
                hello: hello.clone(),
                classical,
                pq,
                peer,
            },
            hello,
        ))
    }
    /// Consume ephemeral private keys; no second completion or downgrade.
    pub fn finish(self, reply: &Reply) -> Result<Session> {
        if reply.hello != self.hello.hash() || reply.classical.len() != 32 || reply.pq.len() != 1088
        {
            return Err(Error::Scope);
        }
        self.peer.verify(&reply.hash(), &reply.signature)?;
        let a = DhKemProvider::new().decapsulate(&self.classical.secret_key, &reply.classical)?;
        let b = MlKemProvider::new().decapsulate(&self.pq.secret_key, &reply.pq)?;
        Session::derive(&a, &b, reply.hash(), true)
    }
}
pub fn respond(
    local: &Identity,
    peer: &PublicIdentity,
    scope: &Scope,
    h: &Hello,
) -> Result<(Reply, Session)> {
    if h.version != VERSION
        || h.suite != SUITE
        || &h.scope != scope
        || h.responder != local.public().id()
        || h.initiator != peer.id()
        || h.initiator == h.responder
        || h.classical.len() != 32
        || h.pq.len() != 1184
    {
        return Err(Error::Scope);
    }
    peer.verify(&h.hash(), &h.signature)?;
    let classical = DhKemProvider::new();
    classical.validate_public_key(&h.classical)?;
    let a = classical.encapsulate(&h.classical)?;
    let b = MlKemProvider::new().encapsulate(&h.pq)?;
    let mut r = Reply {
        hello: h.hash(),
        nonce: random_hash()?,
        classical: a.ciphertext,
        pq: b.ciphertext,
        signature: blank(),
    };
    r.signature = local.sign(&r.hash())?;
    let s = Session::derive(&a.shared_secret, &b.shared_secret, r.hash(), false)?;
    Ok((r, s))
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub sequence: u64,
    #[serde(with = "base64_bytes")]
    pub ciphertext: Vec<u8>,
}
pub struct Session {
    tx: Zeroizing<[u8; 32]>,
    rx: Zeroizing<[u8; 32]>,
    transcript: Hash,
    send_seq: u64,
    recv_seq: u64,
    initiator: bool,
    confirmed: bool,
    failed: bool,
}
impl Session {
    fn derive(a: &SecretBytes, b: &SecretBytes, transcript: Hash, initiator: bool) -> Result<Self> {
        if a.expose_secret().len() != 32 || b.expose_secret().len() != 32 {
            return Err(Error::Auth);
        }
        let mut ikm = Zeroizing::new([0u8; 64]);
        ikm[..32].copy_from_slice(a.expose_secret());
        ikm[32..].copy_from_slice(b.expose_secret());
        let h = Hkdf::<Sha256>::new(Some(&transcript), ikm.as_ref());
        let mut i2r = Zeroizing::new([0; 32]);
        let mut r2i = Zeroizing::new([0; 32]);
        h.expand(b"EPB/record/v1/initiator-to-responder", i2r.as_mut())
            .map_err(|_| Error::Auth)?;
        h.expand(b"EPB/record/v1/responder-to-initiator", r2i.as_mut())
            .map_err(|_| Error::Auth)?;
        let (tx, rx) = if initiator { (i2r, r2i) } else { (r2i, i2r) };
        Ok(Self {
            tx,
            rx,
            transcript,
            send_seq: 0,
            recv_seq: 0,
            initiator,
            confirmed: false,
            failed: false,
        })
    }
    fn nonce(seq: u64) -> Nonce {
        let mut n = [0; 12];
        n[4..].copy_from_slice(&seq.to_be_bytes());
        n.into()
    }
    fn aad(&self, seq: u64, dir: bool) -> Hash {
        digest(
            b"EPB/record/aad/v1",
            &[&self.transcript, &seq.to_be_bytes(), &[u8::from(dir)]],
        )
    }
    fn encrypt(&mut self, data: &[u8]) -> Result<Record> {
        if self.failed || data.len() > MAX_PAYLOAD || self.send_seq >= MAX_RECORDS {
            return Err(Error::Invalid("record limit or closed session"));
        }
        let seq = self.send_seq;
        let c = ChaCha20Poly1305::new_from_slice(self.tx.as_ref()).map_err(|_| Error::Auth)?;
        let output = c
            .encrypt(
                &Self::nonce(seq),
                Payload {
                    msg: data,
                    aad: &self.aad(seq, self.initiator),
                },
            )
            .map_err(|_| Error::Auth)?;
        self.send_seq += 1;
        Ok(Record {
            sequence: seq,
            ciphertext: output,
        })
    }
    fn decrypt(&mut self, r: &Record) -> Result<Vec<u8>> {
        if self.failed
            || r.sequence != self.recv_seq
            || self.recv_seq >= MAX_RECORDS
            || r.ciphertext.len() < 16
            || r.ciphertext.len() > MAX_PAYLOAD + 16
        {
            self.failed = true;
            return Err(Error::Auth);
        }
        let c = ChaCha20Poly1305::new_from_slice(self.rx.as_ref()).map_err(|_| Error::Auth)?;
        let plain = c
            .decrypt(
                &Self::nonce(r.sequence),
                Payload {
                    msg: &r.ciphertext,
                    aad: &self.aad(r.sequence, !self.initiator),
                },
            )
            .map_err(|_| {
                self.failed = true;
                Error::Auth
            })?;
        self.recv_seq += 1;
        Ok(plain)
    }
    pub fn create_confirmation(&mut self) -> Result<Record> {
        if self.confirmed || self.send_seq != 0 || (!self.initiator && self.recv_seq != 1) {
            return Err(Error::Scope);
        }
        let r = self.encrypt(b"EPB-confirm-v1")?;
        if !self.initiator {
            self.confirmed = true;
        }
        Ok(r)
    }
    pub fn receive_confirmation(&mut self, r: &Record) -> Result<()> {
        if self.confirmed || self.recv_seq != 0 || (self.initiator && self.send_seq != 1) {
            return Err(Error::Scope);
        }
        if self.decrypt(r)? != b"EPB-confirm-v1" {
            self.failed = true;
            return Err(Error::Auth);
        }
        if self.initiator {
            self.confirmed = true;
        }
        Ok(())
    }
    pub fn seal(&mut self, data: &[u8]) -> Result<Record> {
        if !self.confirmed {
            return Err(Error::Auth);
        }
        self.encrypt(data)
    }
    pub fn open(&mut self, r: &Record) -> Result<Vec<u8>> {
        if !self.confirmed {
            return Err(Error::Auth);
        }
        self.decrypt(r)
    }
}

/// Interoperable framed exchange over an already-established, bounded I/O stream.
/// Caller must apply path/access controls and read/write timeouts; no raw fallback.
pub fn connect(
    stream: &mut (impl std::io::Read + std::io::Write),
    identity: &Identity,
    peer: PublicIdentity,
    scope: Scope,
) -> Result<Session> {
    let (pending, hello) = Initiator::start(identity, peer, scope)?;
    crate::ipc::write(&mut *stream, &hello)?;
    let reply: Reply = crate::ipc::read(&mut *stream)?;
    let mut session = pending.finish(&reply)?;
    crate::ipc::write(&mut *stream, &session.create_confirmation()?)?;
    let confirmation: Record = crate::ipc::read(&mut *stream)?;
    session.receive_confirmation(&confirmation)?;
    Ok(session)
}
pub fn accept(
    stream: &mut (impl std::io::Read + std::io::Write),
    identity: &Identity,
    peer: &PublicIdentity,
    scope: &Scope,
) -> Result<Session> {
    let hello: Hello = crate::ipc::read(&mut *stream)?;
    let (reply, mut session) = respond(identity, peer, scope, &hello)?;
    crate::ipc::write(&mut *stream, &reply)?;
    let confirmation: Record = crate::ipc::read(&mut *stream)?;
    session.receive_confirmation(&confirmation)?;
    crate::ipc::write(&mut *stream, &session.create_confirmation()?)?;
    Ok(session)
}
