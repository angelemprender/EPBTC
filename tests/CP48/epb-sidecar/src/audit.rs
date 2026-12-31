//! Tamper-evident local observation log, not immutable notarization or consensus.
use crate::{chain::Snapshot, digest, Error, Hash, Result};
use serde::{Deserialize, Serialize};
use std::{
    fs::{File, OpenOptions},
    io::{BufRead, BufReader, Write},
    path::Path,
};
const MAX_LINE: usize = 4096;
const MAX_LOG: u64 = 64 * 1024 * 1024;
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    pub seq: u64,
    pub previous: Hash,
    pub genesis: Hash,
    pub height: u32,
    pub tip: Hash,
    pub root: Hash,
    pub hash: Hash,
}
impl Entry {
    fn commitment(&self) -> Hash {
        digest(
            b"EPB/local-audit/v1",
            &[
                &self.seq.to_be_bytes(),
                &self.previous,
                &self.genesis,
                &self.height.to_be_bytes(),
                &self.tip,
                &self.root,
            ],
        )
    }
}
pub struct Journal {
    file: File,
    last: Option<Entry>,
    genesis: Hash,
}
impl Journal {
    /// Open a regular private file; reject corrupted or truncated logs. Single writer required.
    pub fn open(path: &Path, genesis: Hash) -> Result<Self> {
        use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
        let existing = std::fs::symlink_metadata(path);
        if let Ok(meta) = &existing {
            if !meta.is_file()
                || meta.file_type().is_symlink()
                || meta.permissions().mode() & 0o077 != 0
                || meta.len() > MAX_LOG
            {
                return Err(Error::Invalid("audit file permissions or limit"));
            }
        }
        let mut options = OpenOptions::new();
        options.read(true).append(true).mode(0o600);
        if existing.is_err() {
            options.create_new(true);
        }
        let file = options.open(path)?;
        let mut reader = BufReader::new(file.try_clone()?);
        let mut last: Option<Entry> = None;
        loop {
            let mut line = vec![];
            let n = std::io::Read::take(&mut reader, MAX_LINE as u64 + 1)
                .read_until(b'\n', &mut line)?;
            if n == 0 {
                break;
            }
            if n > MAX_LINE || line.last() != Some(&b'\n') {
                return Err(Error::Invalid("audit line"));
            }
            let e: Entry = serde_json::from_slice(&line)?;
            let (prev, seq) = last
                .as_ref()
                .map_or(([0; 32], Some(1)), |x| (x.hash, x.seq.checked_add(1)));
            if e.genesis != genesis
                || Some(e.seq) != seq
                || e.previous != prev
                || e.hash != e.commitment()
            {
                return Err(Error::Invalid("audit chain"));
            }
            last = Some(e);
        }
        Ok(Self {
            file,
            last,
            genesis,
        })
    }
    pub fn head(&self) -> Option<&Entry> {
        self.last.as_ref()
    }
    pub fn append_observation(&mut self, s: &Snapshot) -> Result<bool> {
        s.validate()?;
        if s.genesis != self.genesis {
            return Err(Error::Scope);
        }
        if self.last.as_ref().is_some_and(|e| e.root == s.root) {
            return Ok(false);
        }
        if self.file.metadata()?.len() > MAX_LOG - MAX_LINE as u64 {
            return Err(Error::Invalid("audit capacity"));
        }
        let (prev, seq) = self
            .last
            .as_ref()
            .map_or(([0; 32], Some(1)), |e| (e.hash, e.seq.checked_add(1)));
        let tip = s.headers.last().ok_or(Error::Source)?;
        let mut e = Entry {
            seq: seq.ok_or(Error::Invalid("audit sequence"))?,
            previous: prev,
            genesis: s.genesis,
            height: tip.height,
            tip: tip.hash,
            root: s.root,
            hash: [0; 32],
        };
        e.hash = e.commitment();
        let mut output = serde_json::to_vec(&e)?;
        output.push(b'\n');
        if output.len() > MAX_LINE {
            return Err(Error::Invalid("audit entry"));
        }
        self.file.write_all(&output)?;
        self.file.sync_data()?;
        self.last = Some(e);
        Ok(true)
    }
}
