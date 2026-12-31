//! Produces public fixtures, never exports private keys. Tests canonical bytes.
#[path = "../../reference/phase4/carrier.rs"]
mod carrier;
#[path = "../../reference/phase4/succession.rs"]
#[allow(dead_code)]
mod succession;
use bpqa_contracts::{RawKeyPair, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use carrier::{Action, Context, Descriptor, Request, State, CHAIN, MAX_ACTION, MAX_REQUEST};
use epb_sidecar::{parse_hash, policy_v2::Suite, Result};
use succession::{Identity, Intent, Kind, Proof, Snapshot};

struct Keys {
    suite: Suite,
    c: RawKeyPair,
    p: RawKeyPair,
}
impl Keys {
    fn new(suite: Suite) -> Result<Self> {
        Ok(Self {
            suite,
            c: Ed25519Provider::new().generate_keypair()?,
            p: suite.provider().generate_keypair()?,
        })
    }
    fn public(&self) -> Identity {
        Identity {
            suite: self.suite,
            classical: self.c.public_key.clone(),
            pq: self.p.public_key.clone(),
        }
    }
    fn sign(&self, h: &[u8; 32]) -> Result<Proof> {
        Ok(Proof {
            classical: Ed25519Provider::new().sign(&self.c.secret_key, h)?,
            pq: self.suite.provider().sign(&self.p.secret_key, h)?,
        })
    }
    fn descriptor(&self) -> Result<Descriptor> {
        Descriptor::from_identity(&self.public())
    }
}
fn passed(n: &str, v: bool) {
    assert!(v, "{n}");
    println!("{n} PASS");
}
fn enc(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}
fn fixture(name: &str, b: &[u8]) {
    println!("FIXTURE {name} {}", enc(b));
}
fn main() -> Result<()> {
    let p = Keys::new(Suite::MlDsa87)?;
    let old = Keys::new(Suite::MlDsa87)?;
    let auth = Keys::new(Suite::MlDsa)?;
    let new = Keys::new(Suite::MlDsa87)?;
    let rot = Keys::new(Suite::MlDsa87)?;
    let c = Context {
        chain: CHAIN,
        profile: carrier::profile(),
        parent: [0x33; 32],
        parent_height: 299,
    };
    let before = State {
        seq: 0,
        roles: [p.descriptor()?, old.descriptor()?, auth.descriptor()?],
    };
    let econ = parse_hash("abb6a216f0559c0c67c710f3f90a07fb3da724abbe042fbaab290069aa0173e9")?;
    let original = Snapshot::fixture(
        c.chain,
        econ,
        c.parent,
        c.parent_height,
        p.public(),
        old.public(),
        auth.public(),
    )?;
    passed(
        "compact_commitment_matches_cp19_exactly",
        before.commitment(&c) == original.commitment(),
    );
    let make = |kind: Kind, k: &Keys| -> Result<Action> {
        let intent = Intent {
            chain: c.chain,
            profile: c.profile,
            parent: c.parent,
            prior_state: before.commitment(&c),
            sequence: 1,
            inclusion_height: 300,
            kind,
            replacement: k.public(),
        };
        Ok(Action {
            authority: auth.public(),
            auth: auth.sign(&intent.authorization_message())?,
            accept: k.sign(&intent.acceptance_message())?,
            intent,
        })
    };
    let a = make(Kind::Designate, &new)?;
    let action = a.encode()?;
    let after = a.next(&c, &before)?;
    let b = before.encode();
    let n = after.encode();
    passed(
        "state_exact_size_and_roundtrip",
        b.len() == 400 && State::decode(&b)? == before && State::decode(&n)? == after,
    );
    passed(
        "action_binary_roundtrip",
        Action::decode(&action)?.encode()? == action,
    );
    passed(
        "canonical_transition_commitment_matches_cp19",
        Action::decode(&action)?.intent.commitment()
            == original
                .proposal(Kind::Designate, new.public())?
                .commitment(),
    );
    let request = Request {
        context: c.clone(),
        before: before.clone(),
        after: after.clone(),
        action: &action,
    }
    .encode()?;
    passed(
        "request_binary_roundtrip",
        Request::decode(&request)?.encode()? == request
            && Request::decode(&request)?.verify().is_ok(),
    );
    passed(
        "all_truncated_states_rejected",
        (0..b.len()).all(|i| State::decode(&b[..i]).is_err()),
    );
    passed(
        "all_truncated_actions_rejected",
        (0..action.len()).all(|i| Action::decode(&action[..i]).is_err()),
    );
    passed(
        "all_truncated_requests_rejected",
        (0..request.len()).all(|i| Request::decode(&request[..i]).is_err()),
    );
    passed("trailing_bytes_rejected", {
        let mut x = b.clone();
        x.push(0);
        let mut y = action.clone();
        y.push(0);
        let mut z = request.clone();
        z.push(0);
        State::decode(&x).is_err() && Action::decode(&y).is_err() && Request::decode(&z).is_err()
    });
    passed("unsupported_versions_rejected", {
        let mut x = b.clone();
        x[4] = 2;
        let mut y = action.clone();
        y[4] = 2;
        let mut z = request.clone();
        z[4] = 2;
        State::decode(&x).is_err() && Action::decode(&y).is_err() && Request::decode(&z).is_err()
    });
    passed(
        "oversize_input_rejected",
        Action::decode(&vec![0; MAX_ACTION + 1]).is_err()
            && Request::decode(&vec![0; MAX_REQUEST + 1]).is_err(),
    );
    passed("unknown_action_or_suite_rejected", {
        let mut x = action.clone();
        x[145] = 255;
        let mut y = action.clone();
        y[146] = 255;
        Action::decode(&x).is_err() && Action::decode(&y).is_err()
    });
    passed("zero_descriptor_and_duplicate_key_rejected", {
        let mut bad = b.clone();
        bad[14..46].fill(0);
        let mut duplicate = before.clone();
        duplicate.roles[1].classical = duplicate.roles[0].classical;
        State::decode(&bad).is_err() && State::decode(&duplicate.encode()).is_err()
    });
    let rotate = make(Kind::RotateAuthority, &rot)?;
    let rotate_action = rotate.encode()?;
    let rotate_after = rotate.next(&c, &before)?;
    passed(
        "rotation_wire_changes_only_authority",
        rotate_after.roles[0] == before.roles[0]
            && rotate_after.roles[1] == before.roles[1]
            && rotate_after.roles[2] != before.roles[2],
    );
    let mut wrong = after.clone();
    wrong.roles[1].program[0] ^= 1;
    let wrong_request = Request {
        context: c.clone(),
        before: before.clone(),
        after: wrong,
        action: &action,
    }
    .encode()?;
    passed(
        "well_formed_incorrect_state_rejected",
        Request::decode(&wrong_request)?.verify().is_err(),
    );
    // The largest supported signature suite exercises length bounds without changing 02.
    let large_old = Keys::new(Suite::SlhDsa)?;
    let large_new = Keys::new(Suite::SlhDsa)?;
    let large_before = State {
        seq: 0,
        roles: [p.descriptor()?, old.descriptor()?, large_old.descriptor()?],
    };
    let large_intent = Intent {
        chain: c.chain,
        profile: c.profile,
        parent: c.parent,
        prior_state: large_before.commitment(&c),
        sequence: 1,
        inclusion_height: 300,
        kind: Kind::RotateAuthority,
        replacement: large_new.public(),
    };
    let large = Action {
        authority: large_old.public(),
        auth: large_old.sign(&large_intent.authorization_message())?,
        accept: large_new.sign(&large_intent.acceptance_message())?,
        intent: large_intent,
    };
    let large_bytes = large.encode()?;
    let large_after = large.next(&c, &large_before)?;
    let large_wire = Request {
        context: c.clone(),
        before: large_before.clone(),
        after: large_after.clone(),
        action: &large_bytes,
    }
    .encode()?;
    passed(
        "largest_suite_real_signatures_and_bounded_roundtrip",
        large_bytes.len() > 32768
            && large_bytes.len() <= MAX_ACTION
            && Action::decode(&large_bytes)?.encode()? == large_bytes
            && Request::decode(&large_wire)?.verify().is_ok(),
    );
    fixture("large_before", &large_before.encode());
    fixture("large_after", &large_after.encode());
    fixture("large_action", &large_bytes);
    fixture("large_request", &large_wire);
    // Export exact public bytes for native comparison and worker process tests.
    fixture("profile", &c.profile);
    fixture("parent_commitment", &before.commitment(&c));
    fixture("before", &b);
    fixture("after", &n);
    fixture("action", &action);
    fixture("request", &request);
    fixture("rotate_after", &rotate_after.encode());
    fixture("rotate_action", &rotate_action);
    fixture("bad_after_request", &wrong_request);
    Ok(())
}
