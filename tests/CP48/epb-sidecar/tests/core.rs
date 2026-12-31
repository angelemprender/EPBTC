use epb_sidecar::{
    authorization::{Identity, Rotation, Scope, SpendIntent},
    chain::{Header, Observer, Snapshot, Source},
    digest, ipc, merkle, transport, Hash, Result,
};
use std::io::Cursor;
fn h(n: u8) -> Hash {
    [n; 32]
}
fn scope() -> Scope {
    Scope {
        genesis: h(1),
        policy: h(2),
        epoch: 1,
    }
}
struct Fake(Vec<Header>);
impl Source for Fake {
    fn tip(&self) -> Result<(u32, Hash)> {
        let x = self.0.last().unwrap();
        Ok((x.height, x.hash))
    }
    fn header(&self, height: u32) -> Result<Header> {
        Ok(self.0[height as usize].clone())
    }
}
fn chain(v: &[u8]) -> Fake {
    Fake(
        v.iter()
            .enumerate()
            .map(|(i, n)| Header {
                height: i as u32,
                hash: h(*n),
                parent: if i == 0 { [0; 32] } else { h(v[i - 1]) },
                tx_root: h(*n ^ 128),
            })
            .collect(),
    )
}
#[test]
fn merkle_counts_and_all_proofs() {
    for n in 1..66 {
        let v: Vec<_> = (0..n).map(|i| digest(b"test", &[&[i as u8]])).collect();
        let r = merkle::root(&v).unwrap();
        for (i, x) in v.iter().enumerate() {
            let p = merkle::proof(&v, i).unwrap();
            assert!(merkle::verify(&r, x, &p));
            assert!(!merkle::verify(&r, &h(0), &p));
            let mut p2 = p.clone();
            p2.siblings.push(h(7));
            assert!(!merkle::verify(&r, x, &p2));
        }
    }
    assert!(merkle::root(&[]).is_err());
    assert_ne!(
        merkle::root(&[h(1), h(2), h(3)]).unwrap(),
        merkle::root(&[h(1), h(2), h(3), h(3)]).unwrap()
    );
}
#[test]
fn reorg_and_wrong_genesis() {
    let mut o = Observer::new(h(1));
    let a = o.reconcile(&chain(&[1, 2, 3])).unwrap();
    assert!(a.changed);
    let old = o.snapshot().unwrap().root;
    assert!(!o.reconcile(&chain(&[1, 2, 3])).unwrap().changed);
    let b = o.reconcile(&chain(&[1, 2, 4, 5])).unwrap();
    assert_eq!(b.known_ancestor, Some(1));
    assert_ne!(o.snapshot().unwrap().root, old);
    assert!(o.reconcile(&chain(&[9, 2])).is_err());
    assert_eq!(o.snapshot().unwrap().revision, 2);
}
#[test]
fn invalid_snapshot_and_broken_parent() {
    let mut o = Observer::new(h(1));
    let mut f = chain(&[1, 2, 3]);
    f.0[2].parent = h(8);
    assert!(o.reconcile(&f).is_err());
    assert!(o.snapshot().is_none());
    let s = Snapshot::from_headers(h(1), chain(&[1, 2]).0, 7).unwrap();
    let mut bad = s.clone();
    bad.root = h(0);
    assert!(Observer::restore(bad).is_err());
    assert!(Observer::restore(s).is_ok());
}
#[test]
fn ipc_strict_and_bounded() {
    let req = ipc::Request {
        version: 1,
        id: 5,
        command: ipc::Command::Refresh {},
    };
    let mut buf = vec![];
    ipc::write(&mut buf, &req).unwrap();
    let r: ipc::Request = ipc::read(Cursor::new(buf)).unwrap();
    assert_eq!(r.id, 5);
    assert!(ipc::read::<ipc::Request>(Cursor::new(u32::MAX.to_be_bytes())).is_err());
    assert!(ipc::read::<ipc::Request>(Cursor::new([0, 0, 0, 3, b'{'])).is_err());
    assert!(serde_json::from_str::<ipc::Request>(
        r#"{"version":1,"id":1,"command":{"op":"sendrawtransaction"}}"#
    )
    .is_err());
    assert!(serde_json::from_str::<ipc::Request>(
        r#"{"version":1,"id":1,"command":{"op":"status","unexpected":1}}"#
    )
    .is_err());
    let mut o = Observer::new(h(1));
    let s = chain(&[1, 2]);
    assert!(ipc::dispatch(r, &mut o, &s).ok);
    assert!(
        !ipc::dispatch(
            ipc::Request {
                version: 2,
                id: 7,
                command: ipc::Command::Status {}
            },
            &mut o,
            &s
        )
        .ok
    );
    assert!(
        ipc::dispatch(
            ipc::Request {
                version: 1,
                id: 8,
                command: ipc::Command::Proof { height: 1 }
            },
            &mut o,
            &s
        )
        .ok
    );
}
#[test]
fn hybrid_authorization_binding() {
    let i = Identity::ephemeral_test_identity().unwrap();
    let other = Identity::ephemeral_test_identity().unwrap();
    let p = i.public();
    let mut s = SpendIntent {
        scope: scope(),
        txid: h(3),
        vout: 2,
        transaction_digest: h(4),
        prevout_value: 50,
        prevout_script_digest: h(5),
        signer: p.id(),
    };
    let sig = i.sign(&s.commitment().unwrap()).unwrap();
    assert!(s.verify(&scope(), &p, &sig).is_ok());
    assert!(s.verify(&scope(), &other.public(), &sig).is_err());
    s.vout = 3;
    assert!(s.verify(&scope(), &p, &sig).is_err());
    s.vout = 2;
    let mut sig2 = sig.clone();
    sig2.pq[0] ^= 1;
    assert!(s.verify(&scope(), &p, &sig2).is_err());
    let mut sig3 = sig;
    sig3.classical.clear();
    assert!(s.verify(&scope(), &p, &sig3).is_err());
}
#[test]
fn migration_dual_and_scheduled() {
    let a = Identity::ephemeral_test_identity().unwrap();
    let b = Identity::ephemeral_test_identity().unwrap();
    let p = a.public();
    let q = b.public();
    let mut after = scope();
    after.epoch = 2;
    after.policy = h(9);
    let r = Rotation {
        before: scope(),
        after: after.clone(),
        old: p.id(),
        new: q.id(),
        activation_height: 100,
    };
    let x = r.commitment().unwrap();
    let s = a.sign(&x).unwrap();
    let t = b.sign(&x).unwrap();
    assert!(r.verify(&after, 100, &p, &q, &s, &t).is_ok());
    assert!(r.verify(&after, 99, &p, &q, &s, &t).is_err());
    assert!(r.verify(&after, 100, &p, &q, &s, &s).is_err());
}
fn session() -> (transport::Session, transport::Session) {
    let a = Identity::ephemeral_test_identity().unwrap();
    let b = Identity::ephemeral_test_identity().unwrap();
    let (i, h) = transport::Initiator::start(&a, b.public(), scope()).unwrap();
    let (r, mut s) = transport::respond(&b, &a.public(), &scope(), &h).unwrap();
    let mut c = i.finish(&r).unwrap();
    assert!(c.seal(b"before confirmation").is_err());
    let x = c.create_confirmation().unwrap();
    s.receive_confirmation(&x).unwrap();
    let y = s.create_confirmation().unwrap();
    c.receive_confirmation(&y).unwrap();
    (c, s)
}
#[test]
fn tunnel_roundtrip_replay_and_tamper() {
    let (mut a, mut b) = session();
    let r = a.seal(b"test only").unwrap();
    assert_eq!(b.open(&r).unwrap(), b"test only");
    let r2 = b.seal(b"reply").unwrap();
    assert_eq!(a.open(&r2).unwrap(), b"reply");
    assert!(b.open(&r).is_err());
    assert!(b.open(&a.seal(b"next").unwrap()).is_err());
    let (mut a, mut b) = session();
    let mut r = a.seal(b"tamper").unwrap();
    r.ciphertext[0] ^= 1;
    assert!(b.open(&r).is_err());
}
#[test]
fn tunnel_wrong_scope_downgrade_and_peer() {
    let a = Identity::ephemeral_test_identity().unwrap();
    let b = Identity::ephemeral_test_identity().unwrap();
    let different = Identity::ephemeral_test_identity().unwrap();
    let (i, h) = transport::Initiator::start(&a, b.public(), scope()).unwrap();
    let mut wrong = scope();
    wrong.genesis = [9; 32];
    assert!(transport::respond(&b, &a.public(), &wrong, &h).is_err());
    assert!(transport::respond(&b, &different.public(), &scope(), &h).is_err());
    let mut downgraded = h.clone();
    downgraded.suite = 0;
    assert!(transport::respond(&b, &a.public(), &scope(), &downgraded).is_err());
    let mut modified = h.clone();
    modified.pq[0] ^= 1;
    assert!(transport::respond(&b, &a.public(), &scope(), &modified).is_err());
    let (mut r, _) = transport::respond(&b, &a.public(), &scope(), &h).unwrap();
    r.classical[0] ^= 1;
    assert!(i.finish(&r).is_err());
}
#[test]
fn encrypted_loopback_transport() {
    use std::{
        net::{TcpListener, TcpStream},
        thread,
        time::Duration,
    };
    let a = Identity::ephemeral_test_identity().unwrap();
    let b = Identity::ephemeral_test_identity().unwrap();
    let p = a.public();
    let q = b.public();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = listener.local_addr().unwrap();
    let remote = thread::spawn(move || {
        let (mut stream, remote) = listener.accept().unwrap();
        assert!(remote.ip().is_loopback());
        stream
            .set_read_timeout(Some(Duration::from_secs(5)))
            .unwrap();
        stream
            .set_write_timeout(Some(Duration::from_secs(5)))
            .unwrap();
        let mut session = transport::accept(&mut stream, &b, &p, &scope()).unwrap();
        let r: transport::Record = ipc::read(&mut stream).unwrap();
        let data = session.open(&r).unwrap();
        ipc::write(&mut stream, &session.seal(&data).unwrap()).unwrap();
    });
    let mut stream = TcpStream::connect(addr).unwrap();
    stream
        .set_read_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    stream
        .set_write_timeout(Some(Duration::from_secs(5)))
        .unwrap();
    let mut session = transport::connect(&mut stream, &a, q, scope()).unwrap();
    let payload: Vec<u8> = (0..=255).cycle().take(2048).collect();
    ipc::write(&mut stream, &session.seal(&payload).unwrap()).unwrap();
    let r: transport::Record = ipc::read(&mut stream).unwrap();
    assert_eq!(session.open(&r).unwrap(), payload);
    remote.join().unwrap();
}
#[test]
fn journal_recovery_and_tamper() {
    use std::{fs, io::Write};
    let path = std::env::temp_dir().join(format!(
        "epb-audit-test-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    let mut o = Observer::new(h(1));
    o.reconcile(&chain(&[1, 2])).unwrap();
    {
        let mut j = epb_sidecar::audit::Journal::open(&path, h(1)).unwrap();
        assert!(j.append_observation(o.snapshot().unwrap()).unwrap());
        assert!(!j.append_observation(o.snapshot().unwrap()).unwrap());
        o.reconcile(&chain(&[1, 2, 3])).unwrap();
        assert!(j.append_observation(o.snapshot().unwrap()).unwrap());
        assert_eq!(j.head().unwrap().seq, 2);
    }
    {
        let j = epb_sidecar::audit::Journal::open(&path, h(1)).unwrap();
        assert_eq!(j.head().unwrap().seq, 2);
    }
    fs::OpenOptions::new()
        .append(true)
        .open(&path)
        .unwrap()
        .write_all(b"truncated")
        .unwrap();
    assert!(epb_sidecar::audit::Journal::open(&path, h(1)).is_err());
    fs::remove_file(path).unwrap();
}
#[test]
fn candidate_witness_all_input_output_binding() {
    use epb_sidecar::consensus_candidate::{proposed_program, Context, Input, Output, Request};
    let id = Identity::ephemeral_test_identity().unwrap();
    let public = id.public();
    let ctx = Context {
        scope: scope(),
        tx_version: 2,
        lock_time: 4,
        selected_input: 0,
        inputs: vec![
            Input {
                txid: h(3),
                vout: 0,
                sequence: 0xffffffff,
                amount: 1000,
                script: proposed_program(public.id()),
            },
            Input {
                txid: h(4),
                vout: 5,
                sequence: 0xffffffff,
                amount: 2000,
                script: vec![0x51],
            },
        ],
        outputs: vec![Output {
            amount: 2900,
            script: vec![0x51],
        }],
    };
    let sig = id.sign(&ctx.signing_digest().unwrap()).unwrap();
    let req = Request {
        format_version: 1,
        context: ctx,
        identity: public,
        signature: sig,
    };
    assert!(req.verify(&scope()).is_ok());
    let mut x = req.clone();
    x.context.outputs[0].amount -= 1;
    assert!(x.verify(&scope()).is_err());
    let mut x = req.clone();
    x.context.inputs[1].amount += 1;
    assert!(x.verify(&scope()).is_err());
    let mut x = req.clone();
    x.context.inputs[1].sequence -= 1;
    assert!(x.verify(&scope()).is_err());
    let mut x = req.clone();
    x.context.inputs[0].script[2] ^= 1;
    assert!(x.verify(&scope()).is_err());
    let mut x = req.clone();
    x.context.lock_time += 1;
    assert!(x.verify(&scope()).is_err());
    let mut x = req.clone();
    x.context.inputs[1] = x.context.inputs[0].clone();
    assert!(x.verify(&scope()).is_err());
    let mut x = req.clone();
    x.context.outputs[0].amount = 3001;
    assert!(x.verify(&scope()).is_err());
}
