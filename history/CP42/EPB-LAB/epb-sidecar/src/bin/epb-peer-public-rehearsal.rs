//! CP34 explicit public-capable rehearsal proxy. Core remains UNIX-only. No production.
mod public_endpoint;
use epb_sidecar::{
    authorization::{Identity, PublicIdentity, Scope},
    ipc, parse_hash,
    transport::{self, Record, Session},
    Error, Result, MAX_FRAME,
};
use std::{
    collections::{HashMap, HashSet},
    env, fs,
    io::{Read, Write},
    net::{Shutdown, SocketAddrV4, TcpListener, TcpStream},
    os::unix::{fs::PermissionsExt, net::UnixStream},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    thread,
    time::{Duration, Instant},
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
trait Local: Read + Write + Send + 'static {
    fn timeout(&self, d: Duration) -> std::io::Result<()>;
    fn duplicate(&self) -> std::io::Result<Self>
    where
        Self: Sized;
    fn close(&self, h: Shutdown) -> std::io::Result<()>;
}
impl Local for UnixStream {
    fn timeout(&self, d: Duration) -> std::io::Result<()> {
        self.set_read_timeout(Some(d))?;
        self.set_write_timeout(Some(d))
    }
    fn duplicate(&self) -> std::io::Result<Self> {
        self.try_clone()
    }
    fn close(&self, h: Shutdown) -> std::io::Result<()> {
        self.shutdown(h)
    }
}
#[cfg(feature = "epb4-loopback-harness")]
impl Local for TcpStream {
    fn timeout(&self, d: Duration) -> std::io::Result<()> {
        self.set_read_timeout(Some(d))?;
        self.set_write_timeout(Some(d))
    }
    fn duplicate(&self) -> std::io::Result<Self> {
        self.try_clone()
    }
    fn close(&self, h: Shutdown) -> std::io::Result<()> {
        self.shutdown(h)
    }
}
fn relay(mut plain: impl Local, mut wire: TcpStream, session: Session) -> Result<()> {
    plain.timeout(Duration::from_secs(300))?;
    wire.set_read_timeout(Some(Duration::from_secs(300)))?;
    wire.set_write_timeout(Some(Duration::from_secs(300)))?;
    let lock = Arc::new(Mutex::new(session));
    let send = lock.clone();
    let mut pr = plain.duplicate()?;
    let mut ww = wire.try_clone()?;
    let plain_abort = plain.duplicate()?;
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
            let _ = plain_abort.close(Shutdown::Both);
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
                    plain.close(Shutdown::Write)?;
                    return Ok(());
                }
                _ => return Err(Error::Invalid("record type")),
            }
        }
    })();
    if b.is_err() {
        let _ = plain.close(Shutdown::Both);
        let _ = wire.shutdown(Shutdown::Both);
    }
    let a = a.join().map_err(|_| Error::Auth)?;
    a?;
    b
}
use serde::Deserialize;
#[cfg(not(feature = "epb4-loopback-harness"))]
use std::os::unix::{fs::FileTypeExt, net::UnixListener};
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    socket: PathBuf,
    local_key: PathBuf,
    public_rehearsal: bool,
    peers: Vec<PeerConfig>,
    #[cfg(feature = "epb4-loopback-harness")]
    local_tcp_port: u16,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PeerConfig {
    label: String,
    public_key: PathBuf,
    mode: Mode,
    wire: SocketAddrV4,
}
#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Mode {
    Dial,
    Accept,
}
struct Route {
    key: PublicIdentity,
    wire: SocketAddrV4,
    listener: Option<TcpListener>,
    busy: Mutex<()>,
}
struct Slot(Arc<AtomicUsize>);
impl Drop for Slot {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::AcqRel);
    }
}
fn label_ok(s: &str) -> bool {
    s.strip_prefix("epb-")
        .and_then(|x| x.strip_suffix(".invalid"))
        .is_some_and(|n| {
            !n.is_empty()
                && n.len() <= 32
                && n.bytes()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
        })
}
fn reply(s: &mut impl Local, code: u8) -> Result<()> {
    s.write_all(&[5, code, 0, 1, 0, 0, 0, 0, 0, 0])?;
    Ok(())
}
fn request(s: &mut impl Local) -> Result<(String, u16)> {
    s.timeout(Duration::from_secs(5))?;
    let mut h = [0u8; 2];
    s.read_exact(&mut h)?;
    if h[0] != 5 || h[1] == 0 {
        return Err(Error::Invalid("SOCKS greeting"));
    }
    let mut m = vec![0; h[1] as usize];
    s.read_exact(&mut m)?;
    if !m.contains(&0) {
        s.write_all(&[5, 255])?;
        return Err(Error::Invalid("SOCKS method"));
    }
    s.write_all(&[5, 0])?;
    let mut q = [0u8; 5];
    s.read_exact(&mut q)?;
    if q[..4] != [5, 1, 0, 3] || q[4] == 0 || q[4] > 64 {
        reply(s, 8)?;
        return Err(Error::Invalid("pinned label CONNECT only"));
    }
    let mut name = vec![0; q[4] as usize];
    s.read_exact(&mut name)?;
    let mut port = [0; 2];
    s.read_exact(&mut port)?;
    Ok((
        String::from_utf8(name).map_err(|_| Error::Invalid("label UTF8"))?,
        u16::from_be_bytes(port),
    ))
}
fn handle(
    mut local: impl Local,
    routes: &HashMap<String, Route>,
    key: &Identity,
    scope: &Scope,
) -> Result<()> {
    let (label, port) = request(&mut local)?;
    let Some(route) = routes
        .get(&label)
        .filter(|_| port == epb_sidecar::CANDIDATE_P2P_PORT)
    else {
        reply(&mut local, 2)?;
        return Err(Error::Invalid("unconfigured peer refused"));
    };
    let Ok(_guard) = route.busy.try_lock() else {
        reply(&mut local, 1)?;
        return Err(Error::Invalid("peer busy"));
    };
    let result = (|| -> Result<(TcpStream, Session)> {
        let (mut wire, accepting) = if let Some(l) = &route.listener {
            let until = Instant::now() + Duration::from_secs(15);
            let s = loop {
                match l.accept() {
                    Ok((s, _)) => break s,
                    Err(e)
                        if e.kind() == std::io::ErrorKind::WouldBlock && Instant::now() < until =>
                    {
                        thread::sleep(Duration::from_millis(30))
                    }
                    Err(e) => return Err(e.into()),
                }
            };
            (s, true)
        } else {
            (
                TcpStream::connect_timeout(&route.wire.into(), Duration::from_secs(5))?,
                false,
            )
        };
        wire.set_nonblocking(false)?;
        wire.set_nodelay(true)?;
        wire.set_read_timeout(Some(Duration::from_secs(8)))?;
        wire.set_write_timeout(Some(Duration::from_secs(8)))?;
        let session = if accepting {
            transport::accept(&mut wire, key, &route.key, scope)?
        } else {
            transport::connect(&mut wire, key, route.key.clone(), scope.clone())?
        };
        Ok((wire, session))
    })();
    let (wire, session) = match result {
        Ok(x) => x,
        Err(e) => {
            let _ = reply(&mut local, 5);
            return Err(e);
        }
    };
    reply(&mut local, 0)?;
    eprintln!("authenticated peer {label}");
    relay(local, wire, session)
}
fn run() -> Result<()> {
    if !cfg!(feature = "epb4-testnet") {
        return Err(Error::Invalid("candidate profile required"));
    }
    let a: Vec<_> = env::args_os().collect();
    if a.len() != 2 {
        return Err(Error::Invalid(
            "usage: epb-peer-public-rehearsal CONFIG.json",
        ));
    }
    let f = fs::File::open(&a[1])?;
    let mut b = vec![];
    f.take((MAX_FRAME + 1) as u64).read_to_end(&mut b)?;
    if b.len() > MAX_FRAME {
        return Err(Error::Invalid("config size"));
    }
    let cfg: Config = serde_json::from_slice(&b)?;
    if !cfg.socket.is_absolute() || !cfg.local_key.is_absolute() {
        return Err(Error::Invalid("absolute paths required"));
    }
    private_parent(&cfg.socket)?;
    if cfg.peers.len() > 8 {
        return Err(Error::Invalid("peer count"));
    }
    let key = Arc::new(load(&cfg.local_key)?);
    let mut routes = HashMap::new();
    let mut ids = HashSet::new();
    for p in cfg.peers {
        if !label_ok(&p.label)
            || !public_endpoint::endpoint(
                p.wire,
                cfg.public_rehearsal,
                matches!(p.mode, Mode::Accept),
            )
        {
            return Err(Error::Invalid("peer label or wire address"));
        }
        let k = peer(&p.public_key)?;
        if !ids.insert(k.id()) || k.id() == key.public().id() {
            return Err(Error::Invalid("duplicate/self pin"));
        }
        let listener = match p.mode {
            Mode::Dial => None,
            Mode::Accept => {
                let l = TcpListener::bind(p.wire)?;
                l.set_nonblocking(true)?;
                Some(l)
            }
        };
        if routes
            .insert(
                p.label,
                Route {
                    key: k,
                    wire: p.wire,
                    listener,
                    busy: Mutex::new(()),
                },
            )
            .is_some()
        {
            return Err(Error::Invalid("duplicate label"));
        }
    }
    let scope = Arc::new(Scope {
        genesis: parse_hash(epb_sidecar::CANDIDATE_GENESIS)?,
        policy: parse_hash(epb_sidecar::CANDIDATE_PROFILE)?,
        epoch: 1,
    });
    #[cfg(not(feature = "epb4-loopback-harness"))]
    let l = {
        if fs::symlink_metadata(&cfg.socket).is_ok() {
            return Err(Error::Invalid("socket exists"));
        }
        let l = UnixListener::bind(&cfg.socket)?;
        fs::set_permissions(&cfg.socket, fs::Permissions::from_mode(0o600))?;
        if !fs::symlink_metadata(&cfg.socket)?.file_type().is_socket() {
            return Err(Error::Invalid("not socket"));
        }
        l
    };
    #[cfg(feature = "epb4-loopback-harness")]
    let l = {
        if cfg.public_rehearsal || cfg.local_tcp_port == 0 {
            return Err(Error::Invalid("test substitute loopback only"));
        }
        eprintln!("TEST HARNESS ONLY: local TCP substitute");
        TcpListener::bind(("127.0.0.1", cfg.local_tcp_port))?
    };
    let routes = Arc::new(routes);
    let count = Arc::new(AtomicUsize::new(0));
    eprintln!(
        "CP34 rehearsal peer proxy ready; {} pinned routes",
        routes.len()
    );
    for s in l.incoming() {
        let s = s?;
        if count.fetch_add(1, Ordering::AcqRel) >= 16 {
            count.fetch_sub(1, Ordering::AcqRel);
            continue;
        }
        let slot = Slot(count.clone());
        let (r, k, c) = (routes.clone(), key.clone(), scope.clone());
        thread::spawn(move || {
            let _slot = slot;
            if let Err(e) = handle(s, &r, &k, &c) {
                eprintln!("peer session closed: {e}");
            }
        });
    }
    Ok(())
}
fn main() {
    if let Err(e) = run() {
        eprintln!("CP34 rehearsal peer proxy stopped: {e}");
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unix_pair_socks_protocol_and_response() {
        let (mut server, mut client) = UnixStream::pair().expect("socketpair");
        let t = thread::spawn(move || {
            let (label, port) = request(&mut server).unwrap();
            assert_eq!(label, "epb-b.invalid");
            assert_eq!(port, epb_sidecar::CANDIDATE_P2P_PORT);
            reply(&mut server, 2).unwrap();
        });
        client.write_all(&[5, 1, 0]).unwrap();
        let mut h = [0u8; 2];
        client.read_exact(&mut h).unwrap();
        assert_eq!(h, [5, 0]);
        let name = b"epb-b.invalid";
        let mut msg = vec![5, 1, 0, 3, name.len() as u8];
        msg.extend(name);
        msg.extend(epb_sidecar::CANDIDATE_P2P_PORT.to_be_bytes());
        client.write_all(&msg).unwrap();
        let mut answer = [0; 10];
        client.read_exact(&mut answer).unwrap();
        assert_eq!(answer[1], 2);
        t.join().unwrap();
    }
    #[test]
    fn label_restrictions() {
        for x in [
            "localhost",
            "epb-a.example",
            "epb-.invalid",
            "epb-A.invalid",
            "127.0.0.1",
        ] {
            assert!(!label_ok(x));
        }
        assert!(label_ok("epb-a-1.invalid"));
    }
}
