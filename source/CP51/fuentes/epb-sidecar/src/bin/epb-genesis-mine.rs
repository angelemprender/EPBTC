// SPDX-License-Identifier: GPL-3.0-only
//! Offline genesis nonce search. No networking or private key inputs.
use sha2::{Digest, Sha256};
use std::sync::atomic::{AtomicU64, Ordering};
use std::thread;

fn decode<const N: usize>(s: &str) -> Result<[u8; N], &'static str> {
    if s.len() != 2 * N || !s.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("hex length/encoding");
    }
    let mut r = [0; N];
    for (i, x) in r.iter_mut().enumerate() {
        *x = u8::from_str_radix(&s[2 * i..2 * i + 2], 16).map_err(|_| "hex")?;
    }
    Ok(r)
}
fn run() -> Result<(), &'static str> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 6 {
        return Err("usage: epb-genesis-mine PREFIX76 TARGET32 START COUNT THREADS");
    }
    let prefix = decode::<76>(&args[1])?;
    let target = decode::<32>(&args[2])?;
    let start = args[3].parse::<u64>().map_err(|_| "start")?;
    let count = args[4].parse::<u64>().map_err(|_| "count")?;
    let workers = args[5].parse::<u64>().map_err(|_| "threads")?;
    const END: u64 = 1 << 32;
    if count == 0 || start >= END || count > END - start || !(1..=64).contains(&workers) {
        return Err("nonce range/threads");
    }
    let found = AtomicU64::new(END);
    let base = Sha256::new_with_prefix(prefix);
    thread::scope(|s| {
        for worker in 0..workers.min(count) {
            let base = base.clone();
            let found = &found;
            s.spawn(move || {
                let mut n = start + worker;
                let end = start + count;
                while n < end && found.load(Ordering::Relaxed) == END {
                    let mut first = base.clone();
                    first.update((n as u32).to_le_bytes());
                    let mut hash: [u8; 32] = Sha256::digest(first.finalize()).into();
                    hash.reverse();
                    if hash <= target {
                        let _ =
                            found.compare_exchange(END, n, Ordering::Relaxed, Ordering::Relaxed);
                        break;
                    }
                    n += workers;
                }
            });
        }
    });
    let answer = found.load(Ordering::Relaxed);
    if answer == END {
        println!("NONE");
    } else {
        println!("{answer}");
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1);
    }
}
