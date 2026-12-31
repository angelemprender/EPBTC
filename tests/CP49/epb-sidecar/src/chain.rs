//! Reconciliation of an untrusted event notification with a read-only chain source.
//! All commitments describe an observation, not proof that a block is valid.
use crate::{digest, merkle, Error, Hash, Result};
use serde::{Deserialize, Serialize};
pub const WINDOW: usize = 2048;
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Header {
    pub height: u32,
    pub hash: Hash,
    pub parent: Hash,
    pub tx_root: Hash,
}
impl Header {
    pub fn commitment(&self) -> Hash {
        digest(
            b"EPB/observed-header/v1",
            &[
                &self.height.to_be_bytes(),
                &self.hash,
                &self.parent,
                &self.tx_root,
            ],
        )
    }
}
pub trait Source {
    fn tip(&self) -> Result<(u32, Hash)>;
    fn header(&self, height: u32) -> Result<Header>;
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Snapshot {
    pub genesis: Hash,
    pub headers: Vec<Header>,
    pub revision: u64,
    pub root: Hash,
}
impl Snapshot {
    pub fn from_headers(genesis: Hash, headers: Vec<Header>, revision: u64) -> Result<Self> {
        if headers.is_empty() || headers.len() > WINDOW {
            return Err(Error::Invalid("snapshot window"));
        }
        for h in &headers {
            if h.height == 0 && (h.hash != genesis || h.parent != [0; 32]) {
                return Err(Error::Scope);
            }
        }
        for p in headers.windows(2) {
            if p[0].height.checked_add(1) != Some(p[1].height) || p[0].hash != p[1].parent {
                return Err(Error::Source);
            }
        }
        let leaves: Vec<_> = headers.iter().map(Header::commitment).collect();
        let tree = merkle::root(&leaves)?;
        let root = digest(
            b"EPB/observation/v1",
            &[&genesis, &headers[0].height.to_be_bytes(), &tree],
        );
        Ok(Self {
            genesis,
            headers,
            revision,
            root,
        })
    }
    pub fn validate(&self) -> Result<()> {
        let s = Self::from_headers(self.genesis, self.headers.clone(), self.revision)?;
        if s.root != self.root {
            return Err(Error::Invalid("snapshot commitment"));
        }
        Ok(())
    }
}
#[derive(Clone, Debug, Serialize, PartialEq, Eq)]
pub struct Change {
    pub previous_tip: Option<Hash>,
    pub tip: Hash,
    pub changed: bool,
    pub known_ancestor: Option<u32>,
    pub revision: u64,
}
pub struct Observer {
    genesis: Hash,
    snapshot: Option<Snapshot>,
}
impl Observer {
    pub fn new(genesis: Hash) -> Self {
        Self {
            genesis,
            snapshot: None,
        }
    }
    pub fn snapshot(&self) -> Option<&Snapshot> {
        self.snapshot.as_ref()
    }
    pub fn restore(s: Snapshot) -> Result<Self> {
        s.validate()?;
        Ok(Self {
            genesis: s.genesis,
            snapshot: Some(s),
        })
    }
    /// Full bounded window reconciles even if a ZMQ event was lost. Commit only on consistent reads.
    pub fn reconcile(&mut self, source: &impl Source) -> Result<Change> {
        let anchor = source.header(0)?;
        if anchor.hash != self.genesis || anchor.height != 0 || anchor.parent != [0; 32] {
            return Err(Error::Scope);
        }
        let (before_height, before_hash) = source.tip()?;
        let prev = self
            .snapshot
            .as_ref()
            .and_then(|s| s.headers.last())
            .map(|h| h.hash);
        let prev_rev = self.snapshot.as_ref().map_or(0, |s| s.revision);
        if prev == Some(before_hash) {
            if self
                .snapshot
                .as_ref()
                .and_then(|s| s.headers.last())
                .map(|h| h.height)
                != Some(before_height)
            {
                return Err(Error::Source);
            }
            return Ok(Change {
                previous_tip: prev,
                tip: before_hash,
                changed: false,
                known_ancestor: Some(before_height),
                revision: prev_rev,
            });
        }
        let start = before_height.saturating_sub((WINDOW - 1) as u32);
        let mut hs = Vec::with_capacity((before_height - start + 1) as usize);
        // Reuse the prior window only after the common ancestor is confirmed by the source.
        let mut known_ancestor = None;
        if let Some(old) = &self.snapshot {
            for candidate in old
                .headers
                .iter()
                .rev()
                .filter(|h| h.height <= before_height && h.height >= start)
            {
                let actual = source.header(candidate.height)?;
                if actual.height != candidate.height {
                    return Err(Error::Source);
                }
                if actual.hash == candidate.hash {
                    if actual != *candidate {
                        return Err(Error::Source);
                    }
                    known_ancestor = Some(candidate.height);
                    if old.headers[0].height <= start {
                        hs.extend(
                            old.headers
                                .iter()
                                .filter(|h| h.height >= start && h.height <= candidate.height)
                                .cloned(),
                        );
                    }
                    break;
                }
            }
        }
        let next = hs.last().map_or(start as u64, |h| h.height as u64 + 1);
        for h in next..=(before_height as u64) {
            let v = source.header(h as u32)?;
            if v.height != h as u32 {
                return Err(Error::Source);
            }
            hs.push(v);
        }
        if hs.last().map(|h| h.hash) != Some(before_hash)
            || source.tip()? != (before_height, before_hash)
        {
            return Err(Error::Source);
        }
        let ancestor = known_ancestor;
        let s = Snapshot::from_headers(
            self.genesis,
            hs,
            prev_rev
                .checked_add(1)
                .ok_or(Error::Invalid("revision overflow"))?,
        )?;
        let rev = s.revision;
        self.snapshot = Some(s);
        Ok(Change {
            previous_tip: prev,
            tip: before_hash,
            changed: true,
            known_ancestor: ancestor,
            revision: rev,
        })
    }
}
