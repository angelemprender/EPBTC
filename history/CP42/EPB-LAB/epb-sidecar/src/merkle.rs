//! Observer commitment only: never a Bitcoin consensus Merkle root.
use crate::{digest, Error, Hash, Result};
use serde::{Deserialize, Serialize};
pub const MAX_LEAVES: usize = 4096;
fn leaf(i: usize, h: &Hash) -> Hash {
    digest(b"EPB/observer/leaf/v1", &[&(i as u64).to_be_bytes(), h])
}
fn node(a: &Hash, b: &Hash) -> Hash {
    digest(b"EPB/observer/node/v1", &[a, b])
}
fn bind(n: usize, root: &Hash) -> Hash {
    digest(b"EPB/observer/root/v1", &[&(n as u64).to_be_bytes(), root])
}
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub struct Proof {
    pub index: u32,
    pub count: u32,
    pub siblings: Vec<Hash>,
}
fn level(leaves: &[Hash]) -> Result<Vec<Hash>> {
    if leaves.is_empty() || leaves.len() > MAX_LEAVES {
        return Err(Error::Invalid("leaf count"));
    }
    Ok(leaves.iter().enumerate().map(|(i, x)| leaf(i, x)).collect())
}
fn next(v: &[Hash]) -> Vec<Hash> {
    v.chunks(2)
        .map(|p| node(&p[0], p.get(1).unwrap_or(&p[0])))
        .collect()
}
pub fn root(leaves: &[Hash]) -> Result<Hash> {
    let mut v = level(leaves)?;
    while v.len() > 1 {
        v = next(&v);
    }
    Ok(bind(leaves.len(), &v[0]))
}
pub fn proof(leaves: &[Hash], index: usize) -> Result<Proof> {
    let mut v = level(leaves)?;
    if index >= v.len() {
        return Err(Error::Invalid("leaf index"));
    }
    let mut i = index;
    let mut siblings = vec![];
    while v.len() > 1 {
        siblings.push(*v.get(i ^ 1).unwrap_or(&v[i]));
        v = next(&v);
        i /= 2;
    }
    Ok(Proof {
        index: index as u32,
        count: leaves.len() as u32,
        siblings,
    })
}
pub fn verify(root_hash: &Hash, value: &Hash, p: &Proof) -> bool {
    let mut n = p.count as usize;
    let mut i = p.index as usize;
    if n == 0 || n > MAX_LEAVES || i >= n {
        return false;
    }
    let mut current = leaf(i, value);
    let mut k = 0;
    while n > 1 {
        let Some(s) = p.siblings.get(k) else {
            return false;
        };
        if i.is_multiple_of(2) && i + 1 == n && s != &current {
            return false;
        }
        current = if i.is_multiple_of(2) {
            node(&current, s)
        } else {
            node(s, &current)
        };
        i /= 2;
        n = n.div_ceil(2);
        k += 1;
    }
    k == p.siblings.len() && &bind(p.count as usize, &current) == root_hash
}
