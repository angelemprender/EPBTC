//! Sequential TCP bridge for isolated lab peers: one-shot or reconnecting listener.
//! Both listener and backend MUST be loopback. Keys are ephemeral test files only.
use epb_sidecar::{
    authorization::{Identity, PublicIdentity, Scope},
    ipc, parse_hash,
    transport::{self, Record, Session},
    Error, Result, MAX_FRAME,
};
use std::{
    env,
    fs::{self, OpenOptions},
    io::{Read, Write},
    net::{Ipv4Addr, Shutdown, SocketAddrV4, TcpListener, TcpStream},
    os::unix::fs::{OpenOptionsExt, PermissionsExt},
    path::Path,
    sync::{Arc, Mutex},
    thread,
    time::Duration,
};
use zeroize::Zeroizing;
fn private_parent(p: &Path) -> Result<()> {
    let parent = p.parent().ok_or(Error::Invalid("key parent"))?;
    let m = fs::symlink_metadata(parent)?;
    if !m.is_dir() || m.file_type().is_symlink() || m.permissions().mode() & 0o077 != 0 {
        return Err(Error::Invalid("private 0700 key directory required"));
    }
    Ok(())
}
fn load(path: &Path) -> Result<Identity> {
    private_parent(path)?;
    let m = fs::symlink_metadata(path)?;
    if !m.is_file()
        || m.file_type().is_symlink()
        || m.permissions().mode() & 0o077 != 0
        || m.len() != 64
    {
        return Err(Error::Invalid("test key permissions or size"));
    }
    let bytes = Zeroizing::new(fs::read(path)?);
    Identity::from_test_seeds(&bytes)
}
fn keygen(path: &Path) -> Result<Identity> {
    private_parent(path)?;
    let mut b = Zeroizing::new([0u8; 64]);
    getrandom::fill(b.as_mut()).map_err(|_| Error::Auth)?;
    let id = Identity::from_test_seeds(b.as_ref())?;
    let mut f = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    f.write_all(b.as_ref())?;
    f.sync_all()?;
    Ok(id)
}
fn peer(p: &Path) -> Result<PublicIdentity> {
    let f = fs::File::open(p)?;
    let mut b = vec![];
    f.take((MAX_FRAME + 1) as u64).read_to_end(&mut b)?;
    if b.len() > MAX_FRAME {
        return Err(Error::Invalid("peer key size"));
    }
    let x: PublicIdentity = serde_json::from_slice(&b)?;
    x.validate()?;
    Ok(x)
}
fn address(s: &str) -> Result<SocketAddrV4> {
    let p = s.parse::<u16>().map_err(|_| Error::Invalid("port"))?;
    if p == 0 {
        return Err(Error::Invalid("port"));
    }
    Ok(SocketAddrV4::new(Ipv4Addr::LOCALHOST, p))
}
fn timeouts(s: &TcpStream, d: Duration) -> Result<()> {
    s.set_read_timeout(Some(d))?;
    s.set_write_timeout(Some(d))?;
    Ok(())
}
fn relay(mut plain: TcpStream, mut wire: TcpStream, session: Session) -> Result<()> {
    timeouts(&plain, Duration::from_secs(60))?;
    timeouts(&wire, Duration::from_secs(60))?;
    let lock = Arc::new(Mutex::new(session));
    let send = lock.clone();
    let mut pr = plain.try_clone()?;
    let mut ww = wire.try_clone()?;
    let plain_abort = plain.try_clone()?;
    let wire_abort = wire.try_clone()?;
    let a = thread::spawn(move || -> Result<()> {
        let inner = (|| -> Result<()> {
            let mut data = [0u8; 16385];
            loop {
                let n = pr.read(&mut data[1..])?;
                data[0] = u8::from(n == 0);
                let r = send.lock().map_err(|_| Error::Auth)?.seal(&data[..n + 1])?;
                ipc::write(&mut ww, &r)?;
                if n == 0 {
                    ww.shutdown(Shutdown::Write)?;
                    return Ok(());
                }
            }
        })();
        if inner.is_err() {
            let _ = plain_abort.shutdown(Shutdown::Both);
            let _ = wire_abort.shutdown(Shutdown::Both);
        }
        inner
    });
    let b = (|| -> Result<()> {
        loop {
            let r: Record = ipc::read(&mut wire)?;
            let data = lock.lock().map_err(|_| Error::Auth)?.open(&r)?;
            match data.split_first() {
                Some((0, bytes)) if !bytes.is_empty() => plain.write_all(bytes)?,
                Some((1, [])) => {
                    plain.shutdown(Shutdown::Write)?;
                    return Ok(());
                }
                _ => return Err(Error::Invalid("record type")),
            }
        }
    })();
    if b.is_err() {
        let _ = plain.shutdown(Shutdown::Both);
        let _ = wire.shutdown(Shutdown::Both);
    }
    let a = a.join().map_err(|_| Error::Auth)?;
    a?;
    b
}
fn bridge_session(
    incoming: TcpStream,
    accepting: bool,
    local: &Identity,
    remote: &PublicIdentity,
    scope: &Scope,
    backend: SocketAddrV4,
) -> Result<()> {
    if accepting {
        let mut wire = incoming;
        timeouts(&wire, Duration::from_secs(10))?;
        let session = transport::accept(&mut wire, local, remote, scope)?;
        let plain = TcpStream::connect_timeout(&backend.into(), Duration::from_secs(5))?;
        eprintln!("EPB LAB authenticated session established");
        relay(plain, wire, session)
    } else {
        let plain = incoming;
        let mut wire = TcpStream::connect_timeout(&backend.into(), Duration::from_secs(5))?;
        timeouts(&wire, Duration::from_secs(10))?;
        let session = transport::connect(&mut wire, local, remote.clone(), scope.clone())?;
        eprintln!("EPB LAB authenticated session established");
        relay(plain, wire, session)
    }
}
fn main_result() -> Result<()> {
    let a: Vec<_> = env::args().collect();
    match a.get(1).map(String::as_str) {
        Some("keygen") | Some("public") if a.len() == 3 => {
            let id = if a[1] == "keygen" {
                keygen(Path::new(&a[2]))?
            } else {
                load(Path::new(&a[2]))?
            };
            println!("{}", serde_json::to_string(&id.public())?);
        }
        Some("accept" | "connect" | "accept-loop" | "connect-loop") if a.len() == 9 => {
            let local = load(Path::new(&a[2]))?;
            let remote = peer(Path::new(&a[3]))?;
            let scope = Scope {
                genesis: parse_hash(&a[4])?,
                policy: parse_hash(&a[5])?,
                epoch: a[6].parse().map_err(|_| Error::Invalid("epoch"))?,
            };
            #[cfg(feature = "epb4-testnet")]
            if scope.genesis != parse_hash(epb_sidecar::CANDIDATE_GENESIS)?
                || scope.policy != parse_hash(epb_sidecar::CANDIDATE_PROFILE)?
                || scope.epoch != 1
            {
                return Err(Error::Scope);
            }
            let listener = TcpListener::bind(address(&a[7])?)?;
            let backend = address(&a[8])?;
            let accepting = a[1].starts_with("accept");
            let persistent = a[1].ends_with("-loop");
            eprintln!("EPB LAB bridge ready on loopback");
            loop {
                let (incoming, addr) = listener.accept()?;
                if !addr.ip().is_loopback() {
                    if !persistent {
                        return Err(Error::Scope);
                    }
                    continue;
                }
                // One active connection only. Each new TCP session performs
                // a fresh pinned hybrid handshake, not reuse of session keys.
                let result = bridge_session(incoming, accepting, &local, &remote, &scope, backend);
                if !persistent {
                    return result;
                }
                match result {
                    Ok(()) => eprintln!("EPB LAB authenticated session closed"),
                    Err(e) => eprintln!("EPB LAB session failed/closed: {e}"),
                }
                // Bounded retry cadence; the node initiates the next TCP
                // connection using its ordinary persistent peer setting.
                thread::sleep(Duration::from_millis(250));
            }
        }
        _ => return Err(Error::Invalid("LAB ONLY: keygen|public <private-file>, or accept|connect|accept-loop|connect-loop <private-file> <pinned-peer-public-file> <genesis> <policy> <epoch> <listen-port> <other-port>")),
    }
    Ok(())
}
fn main() {
    if let Err(e) = main_result() {
        eprintln!("EPB lab tunnel closed: {e}");
        std::process::exit(1);
    }
}
