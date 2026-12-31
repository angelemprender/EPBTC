//! Local verifier. One process per bounded batch (or legacy one-request frame).
//! No sockets, shared state, key material, or authorization result cache.
use epb_sidecar::{
    parse_hash,
    policy_v2::{Request, LAB_GENESIS, MAX_REQUEST},
    Error,
};
use std::io::Read;

const MAX_BATCH_ITEMS: usize = 16;
const MAX_BATCH: usize = 9 + MAX_BATCH_ITEMS * (4 + MAX_REQUEST);
const BATCH_MAGIC: &[u8; 5] = b"EPBB\x01";
const UNAVAILABLE: (&str, i32) = ("UNAVAILABLE", 1);

fn read_u32(input: &mut &[u8]) -> Option<usize> {
    let v = u32::from_be_bytes(input.get(..4)?.try_into().ok()?) as usize;
    *input = input.get(4..)?;
    Some(v)
}
fn frames(input: &[u8]) -> Option<Vec<&[u8]>> {
    if !input.starts_with(BATCH_MAGIC) {
        return (input.len() <= MAX_REQUEST && input.starts_with(b"EPB3\x01"))
            .then_some(vec![input]);
    }
    if input.len() > MAX_BATCH {
        return None;
    }
    let mut rest = input.get(5..)?;
    let count = read_u32(&mut rest)?;
    if !(1..=MAX_BATCH_ITEMS).contains(&count) {
        return None;
    }
    let mut requests = Vec::with_capacity(count);
    for _ in 0..count {
        let size = read_u32(&mut rest)?;
        if !(1..=MAX_REQUEST).contains(&size) {
            return None;
        }
        requests.push(rest.get(..size)?);
        rest = rest.get(size..)?;
    }
    rest.is_empty().then_some(requests)
}

fn verify_frames(input: &[u8]) -> (&'static str, i32) {
    let Some(frames) = frames(input) else {
        return UNAVAILABLE;
    };
    let Ok(genesis) = parse_hash(LAB_GENESIS) else {
        return UNAVAILABLE;
    };
    // No aggregate signature construction: each existing request is verified
    // individually using the exact policy and provider of its historical suite.
    for frame in frames {
        let Ok(req) = Request::decode(frame) else {
            return UNAVAILABLE;
        };
        match req.verify(&genesis) {
            Ok(()) => {}
            Err(
                Error::Auth
                | Error::Invalid(_)
                | Error::Scope
                | Error::Bpqa(
                    bpqa_contracts::Error::InvalidKey | bpqa_contracts::Error::VerificationFailed,
                ),
            ) => return ("INVALID", 2),
            Err(_) => return UNAVAILABLE,
        }
    }
    ("VALID", 0)
}

fn verdict() -> (&'static str, i32) {
    if std::env::args_os().len() != 1 {
        return UNAVAILABLE;
    }
    let mut input = Vec::new();
    if std::io::stdin()
        .take((MAX_BATCH + 1) as u64)
        .read_to_end(&mut input)
        .is_err()
        || input.len() > MAX_BATCH
    {
        return UNAVAILABLE;
    }
    verify_frames(&input)
}
fn main() {
    let (v, code) = verdict();
    println!("{v}");
    std::process::exit(code);
}

#[cfg(test)]
mod tests {
    use super::*;

    fn batch(items: &[&[u8]]) -> Vec<u8> {
        let mut b = BATCH_MAGIC.to_vec();
        b.extend_from_slice(&(items.len() as u32).to_be_bytes());
        for i in items {
            b.extend_from_slice(&(i.len() as u32).to_be_bytes());
            b.extend_from_slice(i);
        }
        b
    }

    #[test]
    fn strict_batch_bounds() {
        let frame: &[u8] = b"EPB3\x01";
        let x = batch(&[frame; 16]);
        assert_eq!(frames(&x).unwrap().len(), 16);
        assert!(frames(&batch(&[])).is_none());
        assert!(frames(&batch(&[frame; 17])).is_none());
        assert!(frames(&batch(&[b""])).is_none());
        assert!(frames(&x[..x.len() - 1]).is_none());
        let mut trailing = x;
        trailing.push(0);
        assert!(frames(&trailing).is_none());
        assert_eq!(verify_frames(&trailing), UNAVAILABLE);
        assert_eq!(verify_frames(&batch(&[frame])), UNAVAILABLE);
    }

    #[test]
    fn legacy_and_version_handling() {
        assert_eq!(frames(b"EPB3\x01").unwrap(), vec![b"EPB3\x01".as_slice()]);
        assert!(frames(b"EPBB\x02").is_none());
        assert!(frames(b"EPBB\x01").is_none());
    }
}
