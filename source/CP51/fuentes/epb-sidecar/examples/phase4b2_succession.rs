//! Standalone laboratory example: ephemeral test credentials only.
#[path = "../../reference/phase4/succession.rs"]
mod succession;
use bpqa_contracts::{RawKeyPair, SignatureProvider};
use bpqa_modules_classical::Ed25519Provider;
use epb_sidecar::{digest, parse_hash, policy_v2::Suite, Result};
use succession::*;

struct Keys {
    suite: Suite,
    classical: RawKeyPair,
    pq: RawKeyPair,
}
impl Keys {
    fn new(suite: Suite) -> Result<Self> {
        Ok(Self {
            suite,
            classical: Ed25519Provider::new().generate_keypair()?,
            pq: suite.provider().generate_keypair()?,
        })
    }
    fn public(&self) -> Identity {
        Identity {
            suite: self.suite,
            classical: self.classical.public_key.clone(),
            pq: self.pq.public_key.clone(),
        }
    }
    fn sign(&self, hash: &[u8; 32]) -> Result<Proof> {
        Ok(Proof {
            classical: Ed25519Provider::new().sign(&self.classical.secret_key, hash)?,
            pq: self.suite.provider().sign(&self.pq.secret_key, hash)?,
        })
    }
    fn action(&self, t: Intent, recipient: &Keys) -> Result<SignedIntent> {
        Ok(SignedIntent {
            authorization: self.sign(&t.authorization_message())?,
            acceptance: recipient.sign(&t.acceptance_message())?,
            intent: t,
        })
    }
}
fn hash(label: &str) -> [u8; 32] {
    digest(b"LAB-ONLY/synthetic-block", &[label.as_bytes()])
}
fn enc(v: &[u8]) -> String {
    v.iter().map(|b| format!("{b:02x}")).collect()
}
fn passed(name: &str, value: bool) {
    assert!(value, "{name}");
    println!("{name} PASS");
}
fn main() -> Result<()> {
    let personal = Keys::new(Suite::MlDsa87)?;
    let old = Keys::new(Suite::MlDsa87)?;
    let author = Keys::new(Suite::MlDsa)?;
    let new = Keys::new(Suite::MlDsa87)?;
    let other = Keys::new(Suite::MlDsa87)?;
    let rotated = Keys::new(Suite::MlDsa87)?;
    let economic = parse_hash("abb6a216f0559c0c67c710f3f90a07fb3da724abbe042fbaab290069aa0173e9")?;
    let anchor = |chain, tip, h| {
        Snapshot::fixture(
            chain,
            economic,
            tip,
            h,
            personal.public(),
            old.public(),
            author.public(),
        )
    };
    let genesis = hash("genesis");
    let parent = hash("p299");
    let b300 = hash("b300");
    let b301 = hash("b301");
    let b302 = hash("b302");
    let fork300 = hash("fork300");
    let a = anchor(genesis, parent, 299)?;
    let mut history = History::new(a.clone());
    let old_script = old.public().script()?;
    let new_script = new.public().script()?;
    let p_script = personal.public().script()?;
    let t = a.proposal(Kind::Designate, new.public())?;
    let event = author.action(t.clone(), &new)?;
    passed(
        "distinct_credentials_and_two_payment_scripts",
        old_script != p_script && old_script != author.public().script()? && new_script != p_script,
    );
    passed(
        "same_key_genesis_rejected",
        Snapshot::fixture(
            genesis,
            economic,
            parent,
            299,
            personal.public(),
            old.public(),
            old.public(),
        )
        .is_err(),
    );
    passed("missing_classical_signature_rejected", {
        let mut invalid = event.clone();
        invalid.authorization.classical.clear();
        history.connect(300, parent, b300, &[invalid]).is_err() && history.state() == &a
    });
    passed("wrong_pq_signature_rejected", {
        let mut invalid = event.clone();
        invalid.authorization.pq[0] ^= 1;
        history.connect(300, parent, b300, &[invalid]).is_err() && history.state() == &a
    });
    passed(
        "custodian_cannot_self_designate",
        history
            .connect(300, parent, b300, &[old.action(t.clone(), &new)?])
            .is_err(),
    );
    passed(
        "personal_spending_key_cannot_designate",
        history
            .connect(300, parent, b300, &[personal.action(t.clone(), &new)?])
            .is_err(),
    );
    passed("replacement_proof_required", {
        let mut invalid = event.clone();
        invalid.acceptance = other.sign(&t.acceptance_message())?;
        history.connect(300, parent, b300, &[invalid]).is_err()
    });
    passed("replacement_tampering_rejected", {
        let mut invalid = event.clone();
        invalid.intent.replacement = other.public();
        history.connect(300, parent, b300, &[invalid]).is_err()
    });
    passed("action_kind_tampering_rejected", {
        let mut invalid = event.clone();
        invalid.intent.kind = Kind::RotateAuthority;
        history.connect(300, parent, b300, &[invalid]).is_err()
    });
    passed("cross_chain_replay_rejected", {
        let mut foreign = History::new(anchor(hash("other-chain"), parent, 299)?);
        foreign
            .connect(300, parent, b300, std::slice::from_ref(&event))
            .is_err()
    });
    passed("wrong_profile_rejected", {
        let mut invalid = event.clone();
        invalid.intent.profile = hash("other-profile");
        history
            .connect(300, parent, b300, &[author.action(invalid.intent, &new)?])
            .is_err()
    });
    passed("wrong_prior_commitment_rejected_even_if_signed", {
        let mut invalid = t.clone();
        invalid.prior_state = hash("state");
        history
            .connect(300, parent, b300, &[author.action(invalid, &new)?])
            .is_err()
    });
    passed("skipped_sequence_rejected_even_if_signed", {
        let mut invalid = t.clone();
        invalid.sequence += 1;
        history
            .connect(300, parent, b300, &[author.action(invalid, &new)?])
            .is_err()
    });
    passed(
        "wrong_height_or_parent_rejected",
        history
            .connect(301, parent, b300, std::slice::from_ref(&event))
            .is_err()
            && history
                .connect(
                    300,
                    hash("wrong-parent"),
                    b300,
                    std::slice::from_ref(&event),
                )
                .is_err(),
    );
    passed(
        "two_actions_in_block_rejected_atomically",
        history
            .connect(300, parent, b300, &[event.clone(), event.clone()])
            .is_err()
            && history.state() == &a,
    );
    passed("personal_destination_collision_rejected", {
        let x = a.proposal(Kind::Designate, personal.public())?;
        history
            .connect(300, parent, b300, &[author.action(x, &personal)?])
            .is_err()
    });
    passed("authority_destination_collision_rejected", {
        let x = a.proposal(Kind::Designate, author.public())?;
        history
            .connect(300, parent, b300, &[author.action(x, &author)?])
            .is_err()
    });
    passed(
        "current_payment_unchanged_on_designation",
        history.connect(300, parent, b300, std::slice::from_ref(&event))?
            == Some(old_script.clone()),
    );
    passed(
        "next_payment_changes_only_custodian",
        history.state().custodian_for_next()? == Some(new_script.clone())
            && history.state().personal_script()? == p_script
            && history.state().sequence() == 1,
    );
    let after = history.state().clone();
    passed(
        "same_event_cannot_replay_at_later_height",
        history
            .connect(301, b300, b301, std::slice::from_ref(&event))
            .is_err()
            && history.state() == &after,
    );
    let rotate = author.action(
        after.proposal(Kind::RotateAuthority, rotated.public())?,
        &rotated,
    )?;
    passed(
        "authority_migration_has_no_effect_on_payment",
        history.connect(301, b300, b301, &[rotate])? == Some(new_script.clone())
            && history.state().custodian_for_next()? == Some(new_script.clone())
            && history.state().sequence() == 2,
    );
    let now = history.state().clone();
    let t2 = now.proposal(Kind::Designate, other.public())?;
    passed(
        "retired_authority_rejected",
        history
            .connect(302, b301, b302, &[author.action(t2.clone(), &other)?])
            .is_err(),
    );
    passed(
        "new_hybrid_authority_accepted",
        history.connect(302, b301, b302, &[rotated.action(t2, &other)?])?
            == Some(new_script.clone())
            && history.state().custodian_for_next()? == Some(other.public().script()?)
            && history.state().sequence() == 3,
    );
    passed("non_tip_undo_rejected", history.disconnect(b300).is_err());
    history.disconnect(b302)?;
    passed(
        "undo_restores_previous_custodian_and_sequence",
        history.state() == &now,
    );
    history.disconnect(b301)?;
    passed(
        "undo_restores_previous_authority",
        history.state() == &after,
    );
    history.disconnect(b300)?;
    passed(
        "undo_restores_exact_parent_commitment",
        history.state() == &a && history.state().custodian_for_next()? == Some(old_script.clone()),
    );
    history.connect(300, parent, fork300, &[])?;
    passed(
        "orphan_event_does_not_change_other_branch",
        history.state().custodian_for_next()? == Some(old_script.clone())
            && history
                .connect(301, fork300, b301, std::slice::from_ref(&event))
                .is_err(),
    );
    history.disconnect(fork300)?;
    passed(
        "valid_event_can_be_reincluded_on_same_parent",
        history.connect(300, parent, b300, std::slice::from_ref(&event))?
            == Some(old_script.clone())
            && history.state() == &after,
    );
    let mut last = History::new(anchor(genesis, hash("last-parent"), CUSTODIAN_END - 3)?);
    let lt = last.state().proposal(Kind::Designate, new.public())?;
    let le = author.action(lt, &new)?;
    let h = last.state().height() + 1;
    let prev = last.state().tip();
    passed(
        "last_possible_designation",
        last.connect(h, prev, hash("last-designation"), &[le])? == Some(old_script.clone())
            && last.state().custodian_for_next()? == Some(new_script.clone()),
    );
    let too_late = author.action(
        last.state().proposal(Kind::Designate, other.public())?,
        &other,
    )?;
    let prev = last.state().tip();
    passed(
        "designation_with_no_future_payment_rejected",
        last.connect(CUSTODIAN_END - 1, prev, hash("last-payment"), &[too_late])
            .is_err(),
    );
    passed(
        "last_payment_uses_new_destination",
        last.connect(CUSTODIAN_END - 1, prev, hash("last-payment"), &[])?
            == Some(new_script.clone()),
    );
    let prev = last.state().tip();
    passed(
        "sunset_no_payment_or_authority",
        last.connect(CUSTODIAN_END, prev, hash("sunset"), &[])?
            .is_none()
            && last.state().custodian_for_next()?.is_none(),
    );
    let expired = author.action(
        last.state()
            .proposal(Kind::RotateAuthority, rotated.public())?,
        &rotated,
    )?;
    let prev = last.state().tip();
    passed(
        "expired_authority_cannot_rotate",
        last.connect(CUSTODIAN_END + 1, prev, hash("expired"), &[expired])
            .is_err(),
    );
    last.disconnect(hash("sunset"))?;
    passed(
        "undo_sunset_preserves_height_boundary",
        last.state().height() == CUSTODIAN_END - 1 && last.state().custodian_for_next()?.is_none(),
    );
    // Only public scripts; credentials are generated locally and never serialized.
    println!(
        "VECTOR {} {} {}",
        enc(&p_script),
        enc(&old_script),
        enc(&new_script)
    );
    Ok(())
}
