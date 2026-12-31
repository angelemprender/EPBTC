//! CP34 public-capable discovery rehearsal; no production.
mod public_endpoint;
use epb_sidecar::{
    authorization::{HybridSignature, Identity, PublicIdentity, Scope},
    digest, hex, ipc, parse_hash,
    transport::{self, Record, Session},
    Error, Result,
};
use serde::{Deserialize, Serialize};
use std::{
    collections::BTreeMap,
    env, fs,
    io::{Read, Write},
    net::{SocketAddrV4, TcpListener, TcpStream},
    os::unix::fs::{OpenOptionsExt, PermissionsExt},
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
use zeroize::Zeroizing;

const VERSION: u16 = 1;
const TTL: u64 = 86400;
const SKEW: u64 = 30;
const MAX_CARDS: usize = 32;
const MAX_CARD_FILE: usize = 16 * 1024;
const MAX_STORE: usize = MAX_CARDS * MAX_CARD_FILE + 4096;
const IO_TIMEOUT: Duration = Duration::from_secs(5);
fn now() -> Result<u64> {
    Ok(SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| Error::Scope)?
        .as_secs())
}
fn scope() -> Result<Scope> {
    Ok(Scope {
        genesis: parse_hash(epb_sidecar::CANDIDATE_GENESIS)?,
        policy: parse_hash(epb_sidecar::CANDIDATE_PROFILE)?,
        epoch: 1,
    })
}
fn discovery_scope() -> Result<Scope> {
    let mut s = scope()?;
    s.policy = digest(b"EPB/discovery/open-rehearsal/session/v1", &[&s.policy]);
    Ok(s)
}
fn endpoint_ok(a: SocketAddrV4, lan: bool) -> bool {
    public_endpoint::endpoint(a, lan, false)
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Card {
    version: u16,
    scope: Scope,
    identity: PublicIdentity,
    endpoint: SocketAddrV4,
    issued: u64,
    expires: u64,
    signature: HybridSignature,
}
impl Card {
    fn commitment(&self) -> epb_sidecar::Hash {
        digest(
            b"EPB/discovery/open-rehearsal/contact/v1",
            &[
                &self.version.to_be_bytes(),
                &self.scope.commitment(),
                &self.identity.id(),
                &self.endpoint.ip().octets(),
                &self.endpoint.port().to_be_bytes(),
                &self.issued.to_be_bytes(),
                &self.expires.to_be_bytes(),
            ],
        )
    }
    fn make(id: &Identity, endpoint: SocketAddrV4, time: u64, lan: bool) -> Result<Self> {
        let mut card = Self {
            version: VERSION,
            scope: scope()?,
            identity: id.public(),
            endpoint,
            issued: time,
            expires: time.checked_add(TTL).ok_or(Error::Scope)?,
            signature: HybridSignature {
                classical: vec![],
                pq: vec![],
            },
        };
        card.signature = id.sign(&card.commitment())?;
        card.verify(time, lan)?;
        Ok(card)
    }
    fn verify(&self, time: u64, lan: bool) -> Result<()> {
        if self.version != VERSION
            || self.scope != scope()?
            || !endpoint_ok(self.endpoint, lan)
            || self.expires <= time
            || self.issued > time.saturating_add(SKEW)
            || self
                .expires
                .checked_sub(self.issued)
                .is_none_or(|d| d == 0 || d > TTL)
        {
            return Err(Error::Scope);
        }
        self.identity.verify(&self.commitment(), &self.signature)
    }
    fn id(&self) -> String {
        hex(&self.identity.id())
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Store {
    version: u16,
    scope: Scope,
    cards: BTreeMap<String, Card>,
}
impl Store {
    fn new() -> Result<Self> {
        Ok(Self {
            version: VERSION,
            scope: scope()?,
            cards: BTreeMap::new(),
        })
    }
    fn validate(&self, time: u64, lan: bool) -> Result<()> {
        if self.version != VERSION || self.scope != scope()? || self.cards.len() > MAX_CARDS {
            return Err(Error::Scope);
        }
        for (id, c) in &self.cards {
            if id != &c.id() {
                return Err(Error::Scope);
            }
            // Expired entries may remain on disk; verify at their final valid second
            // before pruning, so corrupted or cross-scope entries are never accepted.
            c.verify(time.min(c.expires.saturating_sub(1)), lan)?;
            if c.issued > time.saturating_add(SKEW) {
                return Err(Error::Scope);
            }
        }
        Ok(())
    }
    fn merge(&mut self, cards: Vec<Card>, time: u64, lan: bool) -> Result<()> {
        if cards.len() > MAX_CARDS {
            return Err(Error::Invalid("contact count"));
        }
        let mut next = self.cards.clone();
        next.retain(|_, c| c.expires > time);
        let mut seen = std::collections::HashSet::new();
        for c in cards {
            c.verify(time, lan)?;
            let id = c.id();
            if !seen.insert(id.clone()) {
                return Err(Error::Invalid("duplicate contact"));
            }
            if let Some(prev) = next.get(&id) {
                if prev.issued > c.issued {
                    continue;
                }
                if prev.issued == c.issued {
                    if prev.commitment() != c.commitment() {
                        return Err(Error::Invalid("conflicting contact"));
                    }
                    continue;
                }
            }
            next.insert(id, c);
        }
        if next.len() > MAX_CARDS {
            return Err(Error::Invalid("directory full"));
        }
        self.cards = next;
        Ok(())
    }
    fn active(&self, time: u64) -> Vec<Card> {
        self.cards
            .values()
            .filter(|c| c.expires > time)
            .cloned()
            .collect()
    }
}
fn private_parent(p: &Path) -> Result<()> {
    let parent = p
        .parent()
        .filter(|q| !q.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    let m = fs::symlink_metadata(parent)?;
    if !m.is_dir() || m.file_type().is_symlink() || m.permissions().mode() & 0o077 != 0 {
        return Err(Error::Invalid("private 0700 parent required"));
    }
    Ok(())
}
fn bounded(p: &Path, limit: usize) -> Result<Vec<u8>> {
    let m = fs::symlink_metadata(p)?;
    if !m.is_file() || m.file_type().is_symlink() || m.len() > limit as u64 {
        return Err(Error::Invalid("file type or size"));
    }
    let mut b = vec![];
    fs::File::open(p)?
        .take((limit + 1) as u64)
        .read_to_end(&mut b)?;
    if b.len() > limit {
        return Err(Error::Invalid("file size"));
    }
    Ok(b)
}
fn read_json<T: serde::de::DeserializeOwned>(p: &Path, limit: usize) -> Result<T> {
    Ok(serde_json::from_slice(&bounded(p, limit)?)?)
}
fn identity(p: &Path) -> Result<Identity> {
    private_parent(p)?;
    let m = fs::symlink_metadata(p)?;
    if m.permissions().mode() & 0o077 != 0 || m.len() != 64 {
        return Err(Error::Invalid("private key permission or size"));
    }
    Identity::from_test_seeds(&Zeroizing::new(bounded(p, 64)?))
}
fn contact(p: &Path, time: u64, lan: bool) -> Result<Card> {
    let c: Card = read_json(p, MAX_CARD_FILE)?;
    c.verify(time, lan)?;
    Ok(c)
}
fn own(id: &Identity, c: &Card) -> Result<()> {
    if id.public().id() != c.identity.id() {
        return Err(Error::Auth);
    }
    Ok(())
}
fn new_json(p: &Path, v: &impl Serialize) -> Result<()> {
    private_parent(p)?;
    let mut f = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(p)?;
    serde_json::to_writer(&mut f, v)?;
    f.write_all(b"\n")?;
    f.sync_all()?;
    Ok(())
}
fn save(p: &Path, s: &Store) -> Result<()> {
    private_parent(p)?;
    let m = fs::symlink_metadata(p)?;
    if !m.is_file() || m.file_type().is_symlink() || m.permissions().mode() & 0o077 != 0 {
        return Err(Error::Invalid("private store required"));
    }
    let mut rnd = [0u8; 8];
    getrandom::fill(&mut rnd).map_err(|_| Error::Auth)?;
    let q = p.with_extension(format!("tmp-{}", u64::from_be_bytes(rnd)));
    new_json(&q, s)?;
    if let Err(e) = fs::rename(&q, p) {
        let _ = fs::remove_file(&q);
        return Err(e.into());
    }
    fs::File::open(
        p.parent()
            .filter(|x| !x.as_os_str().is_empty())
            .unwrap_or(Path::new(".")),
    )?
    .sync_all()?;
    Ok(())
}
fn lock(p: &Path) -> Result<fs::File> {
    private_parent(p)?;
    let mut n = p.as_os_str().to_os_string();
    n.push(".lock");
    let q = PathBuf::from(n);
    // The directory belongs to the local operator; reject existing symlinks.
    if let Ok(m) = fs::symlink_metadata(&q) {
        if !m.is_file() || m.file_type().is_symlink() || m.permissions().mode() & 0o077 != 0 {
            return Err(Error::Invalid("lock file"));
        }
    }
    let f = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .open(q)?;
    f.try_lock().map_err(|_| Error::Invalid("directory busy"))?;
    Ok(f)
}
fn read_store(p: &Path, time: u64, lan: bool) -> Result<Store> {
    private_parent(p)?;
    if fs::symlink_metadata(p)?.permissions().mode() & 0o077 != 0 {
        return Err(Error::Invalid("private store required"));
    }
    let s: Store = read_json(p, MAX_STORE)?;
    s.validate(time, lan)?;
    Ok(s)
}
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Offer {
    version: u16,
    count: u16,
}
fn send<T: Serialize>(stream: &mut TcpStream, s: &mut Session, x: &T) -> Result<()> {
    let bytes = serde_json::to_vec(x)?;
    let r = s.seal(&bytes)?;
    ipc::write(stream, &r)
}
fn receive<T: serde::de::DeserializeOwned>(stream: &mut TcpStream, s: &mut Session) -> Result<T> {
    let r: Record = ipc::read(stream)?;
    let b = s.open(&r)?;
    if b.len() > MAX_CARD_FILE {
        return Err(Error::Invalid("discovery record size"));
    }
    Ok(serde_json::from_slice(&b)?)
}
fn send_store(stream: &mut TcpStream, s: &mut Session, store: &Store, time: u64) -> Result<()> {
    let cards = store.active(time);
    send(
        stream,
        s,
        &Offer {
            version: VERSION,
            count: cards.len() as u16,
        },
    )?;
    for c in cards {
        send(stream, s, &c)?;
    }
    Ok(())
}
fn receive_store(
    stream: &mut TcpStream,
    s: &mut Session,
    peer: &Card,
    time: u64,
    lan: bool,
) -> Result<Vec<Card>> {
    let head: Offer = receive(stream, s)?;
    if head.version != VERSION || head.count == 0 || usize::from(head.count) > MAX_CARDS {
        return Err(Error::Invalid("offer count/version"));
    }
    let mut entries: Vec<Card> = Vec::with_capacity(head.count as usize);
    for _ in 0..head.count {
        let c: Card = receive(stream, s)?;
        c.verify(time, lan)?;
        entries.push(c);
    }
    if !entries
        .iter()
        .any(|c| c.id() == peer.id() && c.commitment() == peer.commitment())
    {
        return Err(Error::Auth);
    }
    Ok(entries)
}
fn wait_client(listener: &TcpListener) -> Result<TcpStream> {
    listener.set_nonblocking(true)?;
    let end = Instant::now() + Duration::from_secs(25);
    loop {
        match listener.accept() {
            Ok((s, _)) => {
                s.set_nonblocking(false)?;
                return Ok(s);
            }
            Err(e) if e.kind() == std::io::ErrorKind::WouldBlock && Instant::now() < end => {
                thread::sleep(Duration::from_millis(20))
            }
            Err(e) => return Err(e.into()),
        }
    }
}
fn exchange(
    serve: bool,
    key: &Identity,
    local: &Card,
    pinned: &Card,
    store: &mut Store,
    time: u64,
    lan: bool,
) -> Result<()> {
    own(key, local)?;
    if local.id() == pinned.id() {
        return Err(Error::Scope);
    }
    // The operator chooses a single pinned remote card; learned contacts never
    // result in automated connections. No DNS, scans or public addresses.
    store.merge(vec![local.clone()], time, lan)?;
    if store
        .cards
        .get(&local.id())
        .is_none_or(|c| c.commitment() != local.commitment())
    {
        return Err(Error::Invalid("local card superseded"));
    }
    let mut wire = if serve {
        let listener = TcpListener::bind(local.endpoint)?;
        eprintln!("discovery ready (one authenticated exchange)");
        wait_client(&listener)?
    } else {
        TcpStream::connect_timeout(&pinned.endpoint.into(), IO_TIMEOUT)?
    };
    if let std::net::SocketAddr::V4(a) = wire.peer_addr()? {
        // Incoming source ports are ephemeral. Address family/scope is checked.
        if !public_endpoint::endpoint(a, lan, true) {
            return Err(Error::Scope);
        }
    } else {
        return Err(Error::Scope);
    }
    wire.set_read_timeout(Some(IO_TIMEOUT))?;
    wire.set_write_timeout(Some(IO_TIMEOUT))?;
    let mut s = if serve {
        transport::accept(&mut wire, key, &pinned.identity, &discovery_scope()?)?
    } else {
        transport::connect(&mut wire, key, pinned.identity.clone(), discovery_scope()?)?
    };
    if serve {
        let remote = receive_store(&mut wire, &mut s, pinned, time, lan)?;
        store.merge(remote, time, lan)?;
        send_store(&mut wire, &mut s, store, time)?;
    } else {
        send_store(&mut wire, &mut s, store, time)?;
        let remote = receive_store(&mut wire, &mut s, pinned, time, lan)?;
        store.merge(remote, time, lan)?;
    }
    Ok(())
}

fn read_intro(wire: &mut TcpStream) -> Result<Card> {
    let mut n = [0u8; 4];
    wire.read_exact(&mut n)?;
    let size = u32::from_be_bytes(n) as usize;
    if size == 0 || size > MAX_CARD_FILE {
        return Err(Error::Invalid("intro size"));
    }
    let mut bytes = vec![0; size];
    wire.read_exact(&mut bytes)?;
    Ok(serde_json::from_slice(&bytes)?)
}
fn open_exchange(
    bind: Option<SocketAddrV4>,
    key: &Identity,
    local: &Card,
    pin: Option<&Card>,
    store: &mut Store,
    time: u64,
    public: bool,
) -> Result<()> {
    own(key, local)?;
    let mut next = store.clone();
    next.merge(vec![local.clone()], time, public)?;
    let mut wire = if let Some(addr) = bind {
        if !public_endpoint::endpoint(addr, public, true) || addr.port() != local.endpoint.port() {
            return Err(Error::Invalid("explicit bind must match advertised port"));
        }
        let l = TcpListener::bind(addr)?;
        eprintln!("open discovery ready (one session; self-signed candidate)");
        wait_client(&l)?
    } else {
        let p = pin.ok_or(Error::Auth)?;
        TcpStream::connect_timeout(&p.endpoint.into(), IO_TIMEOUT)?
    };
    if let std::net::SocketAddr::V4(a) = wire.peer_addr()? {
        if !public_endpoint::endpoint(a, public, true) {
            return Err(Error::Scope);
        }
    } else {
        return Err(Error::Scope);
    }
    wire.set_read_timeout(Some(IO_TIMEOUT))?;
    wire.set_write_timeout(Some(IO_TIMEOUT))?;
    let serving = bind.is_some();
    let remote = if serving {
        let c = read_intro(&mut wire)?;
        c.verify(now()?, public)?;
        c
    } else {
        let p = pin.ok_or(Error::Auth)?;
        ipc::write(&mut wire, local)?;
        p.clone()
    };
    if remote.id() == local.id() {
        return Err(Error::Auth);
    }
    let mut s = if serving {
        transport::accept(&mut wire, key, &remote.identity, &discovery_scope()?)?
    } else {
        transport::connect(&mut wire, key, remote.identity.clone(), discovery_scope()?)?
    };
    if serving {
        let cards = receive_store(&mut wire, &mut s, &remote, time, public)?;
        next.merge(cards, time, public)?;
        send_store(&mut wire, &mut s, &next, time)?;
    } else {
        send_store(&mut wire, &mut s, &next, time)?;
        let cards = receive_store(&mut wire, &mut s, &remote, time, public)?;
        next.merge(cards, time, public)?;
    }
    next.validate(now()?, public)?;
    *store = next;
    Ok(())
}
fn main_result() -> Result<()> {
    if !cfg!(any(feature = "epb5-rehearsal", feature = "epb6-candidate")) {
        return Err(Error::Scope);
    }
    let mut a: Vec<String> = env::args().skip(1).collect();
    let lan = a.last().is_some_and(|x| x == "--public-rehearsal");
    if lan {
        a.pop();
    }
    let time = now()?;
    match a.first().map(String::as_str){
        Some("card") if a.len()==4=>{
            let key=identity(Path::new(&a[1]))?;
            let endpoint=a[2].parse().map_err(|_|Error::Invalid("numeric IPv4:port required"))?;
            let c=Card::make(&key,endpoint,time,lan)?;
            new_json(Path::new(&a[3]),&c)?;
            println!("{}",c.id());
        }
        Some("verify") if a.len()==2=>{
            let c=contact(Path::new(&a[1]),time,lan)?;
            println!("{}",serde_json::json!({"id":c.id(),"endpoint":c.endpoint,"issued":c.issued,"expires":c.expires,"state":"candidate"}));
        }
        Some("init") if a.len()==3=>{
            let p=Path::new(&a[1]);let _lock=lock(p)?;
            let mut s=Store::new()?;s.merge(vec![contact(Path::new(&a[2]),time,lan)?],time,lan)?;
            new_json(p,&s)?;
        }
        Some("import") if a.len()==3=>{
            let p=Path::new(&a[1]);let _lock=lock(p)?;
            let mut s=read_store(p,time,lan)?;
            s.merge(vec![contact(Path::new(&a[2]),time,lan)?],time,lan)?;save(p,&s)?;
        }
        Some("list") if a.len()==2=>{
            let p=Path::new(&a[1]);let _lock=lock(p)?;
            let s=read_store(p,time,lan)?;
            println!("{}",serde_json::to_string(&s.active(time).iter().map(|c|
                serde_json::json!({"id":c.id(),"endpoint":c.endpoint,"expires":c.expires,"state":"candidate"})).collect::<Vec<_>>())?);
        }
        Some("export"|"pin") if a.len()==4=>{
            let p=Path::new(&a[1]);let _lock=lock(p)?;
            let s=read_store(p,time,lan)?;
            let c=s.cards.get(&a[2]).ok_or(Error::Invalid("unknown contact"))?;
            c.verify(time,lan)?;
            if a[0]=="pin"{new_json(Path::new(&a[3]),&c.identity)?;}
            else{new_json(Path::new(&a[3]),c)?;}
        }
        Some("serve-open"|"sync-open") if a.len()==5=>{
            let key=identity(Path::new(&a[1]))?;
            let local=contact(Path::new(&a[2]),time,lan)?;
            let p=Path::new(&a[3]);let _lock=lock(p)?;
            let mut store=read_store(p,time,lan)?;
            if a[0]=="serve-open" {
                let addr:SocketAddrV4=a[4].parse().map_err(|_| Error::Invalid("numeric bind"))?;
                open_exchange(Some(addr),&key,&local,None,&mut store,time,lan)?;
            } else {
                let remote=contact(Path::new(&a[4]),time,lan)?;
                open_exchange(None,&key,&local,Some(&remote),&mut store,time,lan)?;
            }
            save(p,&store)?;
            println!("{}",serde_json::json!({"status":"PASS","contacts":store.active(now()?).len()}));
        }
        Some("serve"|"sync") if a.len()==5=>{
            let key=identity(Path::new(&a[1]))?;
            let local=contact(Path::new(&a[2]),time,lan)?;
            let p=Path::new(&a[3]);let _lock=lock(p)?;
            let pinned=contact(Path::new(&a[4]),time,lan)?;
            let mut s=read_store(p,time,lan)?;
            exchange(a[0]=="serve",&key,&local,&pinned,&mut s,time,lan)?;
            s.validate(now()?,lan)?;save(p,&s)?;
            println!("{}",serde_json::json!({"status":"PASS","contacts":s.active(now()?).len(),"peer":pinned.id()}));
        }
        _=>return Err(Error::Invalid("card KEY IPv4:PORT OUT | verify CARD | init STORE CARD | import STORE CARD | list STORE | export STORE ID OUT | pin STORE ID OUT | serve/sync KEY OWN_CARD STORE PIN_CARD | serve-open KEY OWN_CARD STORE BIND | sync-open KEY OWN_CARD STORE SERVER_CARD [--public-rehearsal]")),
    }
    Ok(())
}
fn main() {
    if let Err(e) = main_result() {
        eprintln!("EPB discovery: {e}");
        std::process::exit(1);
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn signed_contact_and_expiry() {
        let k = Identity::ephemeral_test_identity().unwrap();
        let c = Card::make(&k, "127.0.0.1:39656".parse().unwrap(), 1000, false).unwrap();
        assert!(c.verify(1000, false).is_ok());
        assert!(c.verify(c.expires, false).is_err());
        assert!(c.verify(900, false).is_err());
        let mut bad = c.clone();
        bad.endpoint.set_port(39657);
        assert!(bad.verify(1000, false).is_err());
        let mut bad = c.clone();
        bad.signature.pq[0] ^= 1;
        assert!(bad.verify(1000, false).is_err());
        let mut bad = c.clone();
        bad.scope.epoch += 1;
        assert!(bad.verify(1000, false).is_err());
    }
    #[test]
    fn directory_monotonic_and_transactional() {
        let k = Identity::ephemeral_test_identity().unwrap();
        let ep = "127.0.0.1:39656".parse().unwrap();
        let c = Card::make(&k, ep, 1000, false).unwrap();
        let new = Card::make(&k, "127.0.0.1:39657".parse().unwrap(), 1001, false).unwrap();
        let conflict = Card::make(&k, "127.0.0.1:39658".parse().unwrap(), 1001, false).unwrap();
        let mut s = Store::new().unwrap();
        s.merge(vec![new.clone()], 1001, false).unwrap();
        s.merge(vec![c], 1001, false).unwrap();
        assert_eq!(s.cards[&new.id()].commitment(), new.commitment());
        assert!(s.merge(vec![conflict], 1001, false).is_err());
        assert_eq!(s.cards[&new.id()].commitment(), new.commitment());
        assert!(s.merge(vec![new.clone(), new], 1001, false).is_err());
        assert_eq!(s.cards.len(), 1);
    }
    #[test]
    fn scope_limits() {
        assert!(!endpoint_ok("0.0.0.0:39656".parse().unwrap(), true));
        assert!(!endpoint_ok("192.168.1.2:39656".parse().unwrap(), false));
        assert!(!endpoint_ok("192.168.1.2:39656".parse().unwrap(), true));
        assert!(endpoint_ok("1.2.3.4:39656".parse().unwrap(), true));
        assert!(!endpoint_ok("203.0.113.1:39656".parse().unwrap(), true));
        assert!(!endpoint_ok("127.0.0.1:80".parse().unwrap(), false));
        assert_ne!(
            scope().unwrap().commitment(),
            discovery_scope().unwrap().commitment()
        );
    }
}
