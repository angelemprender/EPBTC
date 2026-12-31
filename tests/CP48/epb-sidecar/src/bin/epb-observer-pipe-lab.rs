//! Private-lab integration probe: exercise the real read-only Observer,
//! dispatch, framed contract and Journal over parent-owned stdin/stdout.
//! No listener, no alternate network endpoint, no consensus authority.
use epb_sidecar::{
    audit::Journal,
    chain::Observer,
    ipc::{self, Request},
    parse_hash,
    rpc::BitcoinCli,
    Error, Result,
};
use std::{
    env, fs,
    io::{self, Read},
    os::unix::fs::PermissionsExt,
    path::Path,
};
fn run() -> Result<()> {
    let a: Vec<_> = env::args().collect();
    if a.len() != 6 {
        return Err(Error::Invalid(
            "LAB only: <bitcoin-cli> <datadir> <rpc-port> <genesis> <private-journal-dir>",
        ));
    }
    let dir = Path::new(&a[5]);
    let meta = fs::symlink_metadata(dir)?;
    if !dir.is_absolute()
        || !meta.is_dir()
        || meta.file_type().is_symlink()
        || meta.permissions().mode() & 0o077 != 0
    {
        return Err(Error::Invalid("private journal directory required"));
    }
    let g = parse_hash(&a[4])?;
    let src = BitcoinCli::new(
        Path::new(&a[1]),
        Path::new(&a[2]),
        a[3].parse().map_err(|_| Error::Invalid("rpc port"))?,
    )?;
    let mut obs = Observer::new(g);
    obs.reconcile(&src)?;
    let mut journal = Journal::open(&dir.join("observations.jsonl"), g)?;
    journal.append_observation(obs.snapshot().ok_or(Error::Source)?)?;
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    loop {
        let mut first = [0u8; 1];
        if input.read(&mut first)? == 0 {
            return Ok(());
        }
        let req: Request = ipc::read(io::Cursor::new(first).chain(&mut input))?;
        let response = ipc::dispatch(req, &mut obs, &src);
        if response.ok {
            journal.append_observation(obs.snapshot().ok_or(Error::Source)?)?;
        }
        ipc::write(&mut output, &response)?;
    }
}
fn main() {
    if let Err(e) = run() {
        eprintln!("EPB private observer probe: {e}");
        std::process::exit(1);
    }
}
