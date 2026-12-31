use bpqa_contracts::*;
use bpqa_core::*;
use bpqa_modules_classical::{DhKemProvider, Ed25519Provider};
use bpqa_modules_pqc::{MlDsaProvider, MlKemProvider, SlhDsaProvider};
use std::sync::Arc;

const DEFAULT: &str = include_str!("../../../policy/default.json");
const CLASSIC: &str = include_str!("../../../policy/classical.json");
const MIGRATED: &str = include_str!("../../../policy/migrated.json");

fn registry() -> ModuleRegistry {
    let mut r = ModuleRegistry::new();
    r.register_signature(Arc::new(Ed25519Provider::new()))
        .unwrap();
    r.register_signature(Arc::new(MlDsaProvider::new()))
        .unwrap();
    r.register_signature(Arc::new(SlhDsaProvider::new()))
        .unwrap();
    r.register_kem(Arc::new(DhKemProvider::new())).unwrap();
    r.register_kem(Arc::new(MlKemProvider::new())).unwrap();
    r
}
fn engine(text: &str) -> Bpqa {
    Bpqa::new(Policy::from_json(text.as_bytes()).unwrap(), registry()).unwrap()
}
fn ready() -> Bpqa {
    let mut e = engine(DEFAULT);
    e.generate_key("ed25519").unwrap();
    e.generate_key("ml-dsa-65").unwrap();
    e
}
#[test]
fn real_signature_lengths_and_separate_trusted_verifier() {
    let mut author = ready();
    let signature = author.sign(b"document", "document/v1").unwrap();
    assert_eq!(signature.components[0].signature.len(), 64);
    assert_eq!(signature.components[1].signature.len(), 3309);
    let mut verifier = engine(DEFAULT);
    assert!(matches!(
        verifier.verify(b"document", &signature, "document/v1"),
        Err(Error::UnknownKey(_))
    ));
    for key in author.public_keys() {
        verifier.trust_public_key(key).unwrap();
    }
    let received = SignatureEnvelope::from_json(&signature.to_json().unwrap()).unwrap();
    verifier
        .verify(b"document", &received, "document/v1")
        .unwrap();
}
#[test]
fn application_call_survives_classical_dual_and_pqc_migration() {
    let mut e = engine(CLASSIC);
    e.generate_key("ed25519").unwrap();
    e.generate_key("ml-dsa-65").unwrap();
    let old = e.sign(b"archive", "archive/v1").unwrap();
    e.reload_policy(Policy::from_json(DEFAULT.as_bytes()).unwrap())
        .unwrap();
    let dual = e.sign(b"archive", "archive/v1").unwrap();
    e.reload_policy(Policy::from_json(MIGRATED.as_bytes()).unwrap())
        .unwrap();
    let pqc = e.sign(b"archive", "archive/v1").unwrap();
    assert_eq!(old.profile, "sig.ed25519.v1");
    assert_eq!(dual.mode, SignatureMode::DualRequired);
    assert_eq!(pqc.profile, "sig.ml-dsa-65.v1");
    for signature in [&old, &dual, &pqc] {
        e.verify(b"archive", signature, "archive/v1").unwrap();
    }
}
#[test]
fn read_only_verifies_but_cannot_sign_or_generate() {
    let mut e = ready();
    let signature = e
        .sign_with_profile(b"old", "archive/v1", "sig.ed25519.v1")
        .unwrap();
    e.reload_policy(Policy::from_json(MIGRATED.as_bytes()).unwrap())
        .unwrap();
    e.verify(b"old", &signature, "archive/v1").unwrap();
    assert!(matches!(
        e.sign_with_profile(b"new", "archive/v1", "sig.ed25519.v1"),
        Err(Error::PolicyRejected(_))
    ));
    assert!(matches!(
        e.generate_key("ed25519"),
        Err(Error::PolicyRejected(_))
    ));
}
#[test]
fn disabled_module_rejects_historical_signatures() {
    let mut e = ready();
    let old = e
        .sign_with_profile(b"old", "archive/v1", "sig.ed25519.v1")
        .unwrap();
    let mut policy = Policy::from_json(MIGRATED.as_bytes()).unwrap();
    policy
        .modules
        .iter_mut()
        .find(|m| m.algorithm == "ed25519")
        .unwrap()
        .state = ModuleState::Disabled;
    e.reload_policy(policy).unwrap();
    assert!(matches!(
        e.verify(b"old", &old, "archive/v1"),
        Err(Error::PolicyRejected(_))
    ));
}
#[test]
fn changed_message_and_context_are_rejected() {
    let mut e = ready();
    let original = e.sign(b"message", "document/v1").unwrap();
    assert!(e.verify(b"changed", &original, "document/v1").is_err());
    assert!(e.verify(b"message", &original, "update/v1").is_err());
    let mut changed = original;
    changed.context = "update/v1".into();
    assert!(e.verify(b"message", &changed, "update/v1").is_err());
}
#[test]
fn dual_requires_complete_ordered_and_valid_components() {
    let mut e = ready();
    let original = e.sign(b"message", "document/v1").unwrap();
    let mut variants = vec![];
    let mut missing = original.clone();
    missing.components.pop();
    variants.push(missing);
    let mut reordered = original.clone();
    reordered.components.reverse();
    variants.push(reordered);
    let mut invalid_pqc = original.clone();
    invalid_pqc.components[1].signature.fill(0);
    variants.push(invalid_pqc);
    let mut stripped = original.clone();
    stripped.components.pop();
    stripped.mode = SignatureMode::Single;
    stripped.profile = "sig.ed25519.v1".into();
    variants.push(stripped);
    for signature in variants {
        assert!(e.verify(b"message", &signature, "document/v1").is_err());
    }
}
#[test]
fn signer_key_identity_cannot_be_substituted() {
    let mut e = ready();
    let mut signature = e.sign(b"message", "document/v1").unwrap();
    let second = e.generate_key("ed25519").unwrap();
    signature.components[0].key_id = second.key_id().into();
    assert!(e.verify(b"message", &signature, "document/v1").is_err());
}
#[test]
fn rotation_retains_old_public_keys_until_explicit_revocation() {
    let mut e = ready();
    let first = e.sign(b"one", "document/v1").unwrap();
    let old_id = first.components[0].key_id.clone();
    let replacement = e.generate_key("ed25519").unwrap();
    let second = e.sign(b"two", "document/v1").unwrap();
    assert_eq!(second.components[0].key_id, replacement.key_id());
    e.verify(b"one", &first, "document/v1").unwrap();
    e.revoke_key(&old_id);
    assert!(matches!(
        e.verify(b"one", &first, "document/v1"),
        Err(Error::UnknownKey(_))
    ));
    e.verify(b"two", &second, "document/v1").unwrap();
}
#[test]
fn missing_required_provider_does_not_fall_back() {
    let mut r = ModuleRegistry::new();
    r.register_signature(Arc::new(Ed25519Provider::new()))
        .unwrap();
    assert!(matches!(
        Bpqa::new(Policy::from_json(DEFAULT.as_bytes()).unwrap(), r),
        Err(Error::MissingProvider(_))
    ));
}
#[test]
fn rejected_policy_reload_is_atomic_and_logged() {
    let mut e = ready();
    let mut invalid = e.policy().clone();
    invalid.revision += 1;
    invalid
        .modules
        .iter_mut()
        .find(|m| m.algorithm == "ml-dsa-65")
        .unwrap()
        .state = ModuleState::Disabled;
    assert!(e.reload_policy(invalid).is_err());
    assert_eq!(e.policy().revision, 2);
    assert_ne!(e.audit_events().last().unwrap().outcome, "ok");
    let signature = e.sign(b"still works", "document/v1").unwrap();
    e.verify(b"still works", &signature, "document/v1").unwrap();
}
#[test]
fn policy_revisions_must_increase_within_running_engine() {
    let mut e = ready();
    assert!(e.reload_policy(e.policy().clone()).is_err());
    assert!(e
        .reload_policy(Policy::from_json(CLASSIC.as_bytes()).unwrap())
        .is_err());
    assert_eq!(e.policy().revision, 2);
}
#[test]
fn profile_id_cannot_change_meaning_even_after_removal() {
    let mut e = ready();
    let mut next = e.policy().clone();
    next.revision += 1;
    next.signature_profiles.retain(|p| p.id != "sig.ed25519.v1");
    next.accepted_signature_profiles
        .retain(|p| p != "sig.ed25519.v1");
    e.reload_policy(next).unwrap();
    let mut redefined = e.policy().clone();
    redefined.revision += 1;
    redefined.signature_profiles.push(SignatureProfile {
        id: "sig.ed25519.v1".into(),
        mode: SignatureMode::Single,
        algorithms: vec!["ml-dsa-65".into()],
    });
    assert!(e.reload_policy(redefined).is_err());
    assert_eq!(e.policy().revision, 3);
}
#[test]
fn duplicate_providers_are_rejected_without_overwriting() {
    let mut r = registry();
    assert!(matches!(
        r.register_signature(Arc::new(Ed25519Provider::new())),
        Err(Error::DuplicateProvider(_))
    ));
    assert_eq!(r.list().len(), 5);
}
#[test]
fn provider_replacement_preserves_key_and_wire_format() {
    let mut e = ready();
    let before = e.sign(b"message", "document/v1").unwrap();
    e.install_signature_provider(Arc::new(
        Ed25519Provider::with_provider_id("dalek.ed25519.next").unwrap(),
    ))
    .unwrap();
    let mut next = e.policy().clone();
    next.revision += 1;
    next.modules
        .iter_mut()
        .find(|r| r.algorithm == "ed25519")
        .unwrap()
        .provider = "dalek.ed25519.next".into();
    e.reload_policy(next).unwrap();
    e.verify(b"message", &before, "document/v1").unwrap();
    let after = e.sign(b"message", "document/v1").unwrap();
    assert_eq!(before, after);
}
#[test]
fn third_algorithm_is_installed_without_core_changes() {
    let mut r = ModuleRegistry::new();
    r.register_signature(Arc::new(Ed25519Provider::new()))
        .unwrap();
    r.register_signature(Arc::new(MlDsaProvider::new()))
        .unwrap();
    r.register_kem(Arc::new(DhKemProvider::new())).unwrap();
    r.register_kem(Arc::new(MlKemProvider::new())).unwrap();
    let mut first = Policy::from_json(DEFAULT.as_bytes()).unwrap();
    first
        .modules
        .retain(|m| m.algorithm != "slh-dsa-shake-128f");
    first
        .signature_profiles
        .retain(|p| p.id != "sig.slh-dsa-shake-128f.v1");
    first
        .accepted_signature_profiles
        .retain(|p| p != "sig.slh-dsa-shake-128f.v1");
    let mut e = Bpqa::new(first, r).unwrap();
    e.generate_key("ed25519").unwrap();
    e.generate_key("ml-dsa-65").unwrap();
    let old = e.sign(b"message", "document/v1").unwrap();
    e.install_signature_provider(Arc::new(SlhDsaProvider::new()))
        .unwrap();
    let mut next = Policy::from_json(DEFAULT.as_bytes()).unwrap();
    next.revision = 3;
    next.default_signature_profile = Some("sig.slh-dsa-shake-128f.v1".into());
    e.reload_policy(next).unwrap();
    e.generate_key("slh-dsa-shake-128f").unwrap();
    let new = e.sign(b"message", "document/v1").unwrap();
    assert_eq!(new.components[0].signature.len(), 17088);
    e.verify(b"message", &new, "document/v1").unwrap();
    e.verify(b"message", &old, "document/v1").unwrap();
}
#[test]
fn policy_rejects_ambiguous_and_mismatched_definitions() {
    let r = registry();
    let base = Policy::from_json(DEFAULT.as_bytes()).unwrap();
    let mut variants = vec![];
    let mut duplicate = base.clone();
    duplicate.modules.push(duplicate.modules[0].clone());
    variants.push(duplicate);
    let mut unknown = base.clone();
    unknown.modules[0].provider = "missing.provider".into();
    variants.push(unknown);
    let mut mismatched = base.clone();
    mismatched.modules[0].algorithm = "wrong.algorithm".into();
    variants.push(mismatched);
    let mut incomplete = base.clone();
    incomplete.signature_profiles[1].algorithms.pop();
    variants.push(incomplete);
    let mut reversed = base.clone();
    reversed.signature_profiles[1].algorithms.reverse();
    variants.push(reversed);
    let mut absent_default = base.clone();
    absent_default.default_signature_profile = Some("missing.profile".into());
    variants.push(absent_default);
    let mut version = base.clone();
    version.version = 2;
    variants.push(version);
    for policy in variants {
        assert!(policy.validate(&r).is_err());
    }
}
#[test]
fn malformed_policy_and_duplicate_json_fields_are_rejected() {
    assert!(Policy::from_json(br#"{"version":1,"version":1}"#).is_err());
    let mut value: serde_json::Value = serde_json::from_str(DEFAULT).unwrap();
    value["unexpected"] = true.into();
    assert!(Policy::from_json(&serde_json::to_vec(&value).unwrap()).is_err());
}
#[test]
fn imported_secret_must_match_public_key_and_algorithm() {
    let provider = Ed25519Provider::new();
    let first = provider.generate_keypair().unwrap();
    let second = provider.generate_keypair().unwrap();
    let mut e = engine(DEFAULT);
    assert!(e
        .import_keypair(
            "ed25519",
            RawKeyPair {
                public_key: first.public_key,
                secret_key: second.secret_key
            }
        )
        .is_err());
    assert!(e.public_keys().is_empty());
    let mut bad = provider.generate_keypair().unwrap();
    bad.public_key.truncate(2);
    assert!(e.import_keypair("ed25519", bad).is_err());
}
#[test]
fn kem_roundtrips_between_independent_sender_and_receiver() {
    for (algorithm, profile) in [
        ("dhkem-x25519-hkdf-sha256", "kem.dhkem-x25519.v1"),
        ("ml-kem-768", "kem.ml-kem-768.v1"),
    ] {
        let mut receiver = engine(DEFAULT);
        let recipient = receiver.generate_key(algorithm).unwrap();
        let mut sender = engine(DEFAULT);
        assert!(sender
            .encapsulate_with_profile(recipient.key_id(), profile)
            .is_err());
        sender
            .trust_public_key(PublicKey::from_json(&recipient.to_json().unwrap()).unwrap())
            .unwrap();
        let sent = sender
            .encapsulate_with_profile(recipient.key_id(), profile)
            .unwrap();
        let received = KemEnvelope::from_json(&sent.envelope.to_json().unwrap()).unwrap();
        let shared = receiver.decapsulate(&received).unwrap();
        assert!(sent.shared_secret.constant_time_eq(&shared));
        assert_eq!(shared.expose_secret().len(), 32);
    }
}
#[test]
fn kem_decapsulation_uses_recorded_algorithm_after_policy_change() {
    let mut e = engine(CLASSIC);
    let public = e.generate_key("dhkem-x25519-hkdf-sha256").unwrap();
    let old = e.encapsulate(public.key_id()).unwrap();
    e.reload_policy(Policy::from_json(MIGRATED.as_bytes()).unwrap())
        .unwrap();
    let shared = e.decapsulate(&old.envelope).unwrap();
    assert!(shared.constant_time_eq(&old.shared_secret));
    assert!(matches!(
        e.encapsulate_with_profile(public.key_id(), "kem.dhkem-x25519.v1"),
        Err(Error::PolicyRejected(_))
    ));
}
#[test]
fn ml_kem_implicit_rejection_does_not_claim_ciphertext_authentication() {
    let mut e = engine(DEFAULT);
    let public = e.generate_key("ml-kem-768").unwrap();
    let mut sent = e.encapsulate(public.key_id()).unwrap();
    sent.envelope.ciphertext[0] ^= 1;
    let changed_secret = e.decapsulate(&sent.envelope).unwrap();
    assert!(!sent.shared_secret.constant_time_eq(&changed_secret));
    sent.envelope.ciphertext.pop();
    assert!(e.decapsulate(&sent.envelope).is_err());
}
#[test]
fn kem_profile_and_recipient_are_not_selected_by_default_during_read() {
    let mut e = engine(DEFAULT);
    let recipient = e.generate_key("ml-kem-768").unwrap();
    let mut sent = e.encapsulate(recipient.key_id()).unwrap();
    sent.envelope.profile = "kem.dhkem-x25519.v1".into();
    assert!(e.decapsulate(&sent.envelope).is_err());
}
#[test]
fn dhkem_rejects_noncontributory_encapsulation() {
    let mut e = engine(CLASSIC);
    let public = e.generate_key("dhkem-x25519-hkdf-sha256").unwrap();
    let mut sent = e.encapsulate(public.key_id()).unwrap();
    sent.envelope.ciphertext.fill(0);
    assert!(e.decapsulate(&sent.envelope).is_err());
}
#[test]
fn verification_failures_are_not_reported_as_success_or_leak_payload() {
    let mut e = ready();
    let payload = b"SENSITIVE-PAYLOAD-MUST-NOT-APPEAR";
    let signature = e.sign(payload, "document/v1").unwrap();
    assert!(e.verify(b"changed", &signature, "document/v1").is_err());
    let events = e.audit_events();
    assert_eq!(events.last().unwrap().outcome, "verification_failed");
    let log = serde_json::to_string(&events).unwrap();
    assert!(!log.contains("SENSITIVE-PAYLOAD"));
    assert!(!log.contains("signature"));
}
#[test]
fn unknown_envelope_version_is_rejected() {
    let mut e = ready();
    let mut signature = e.sign(b"message", "document/v1").unwrap();
    signature.version = 2;
    assert!(matches!(
        e.verify(b"message", &signature, "document/v1"),
        Err(Error::UnsupportedVersion(2))
    ));
}

#[test]
fn a_signature_only_deployment_needs_no_kem_modules() {
    let mut policy = Policy::from_json(CLASSIC.as_bytes()).unwrap();
    policy.default_kem_profile = None;
    policy.kem_profiles.clear();
    policy.accepted_kem_profiles.clear();
    policy.modules.retain(|m| m.algorithm == "ed25519");
    policy
        .signature_profiles
        .retain(|p| p.id == "sig.ed25519.v1");
    policy.accepted_signature_profiles = vec!["sig.ed25519.v1".into()];
    let mut registry = ModuleRegistry::new();
    registry
        .register_signature(Arc::new(Ed25519Provider::new()))
        .unwrap();
    let mut engine = Bpqa::new(policy, registry).unwrap();
    engine.generate_key("ed25519").unwrap();
    let signature = engine.sign(b"message", "document/v1").unwrap();
    engine
        .verify(b"message", &signature, "document/v1")
        .unwrap();
    assert!(engine.encapsulate("unavailable").is_err());
}

#[test]
fn known_algorithm_descriptors_cannot_claim_a_different_family_or_size() {
    let mut descriptor = Ed25519Provider::new().descriptor().algorithm.clone();
    descriptor.family = Family::Pqc;
    assert!(descriptor.validate().is_err());
    descriptor.family = Family::Classical;
    descriptor.output_len = 32;
    assert!(descriptor.validate().is_err());
}
#[test]
fn a_kem_only_deployment_needs_no_signature_modules() {
    let mut policy = Policy::from_json(DEFAULT.as_bytes()).unwrap();
    policy.default_signature_profile = None;
    policy.signature_profiles.clear();
    policy.accepted_signature_profiles.clear();
    policy.modules.retain(|m| m.algorithm == "ml-kem-768");
    policy.kem_profiles.retain(|p| p.algorithm == "ml-kem-768");
    policy.accepted_kem_profiles = vec!["kem.ml-kem-768.v1".into()];
    let mut registry = ModuleRegistry::new();
    registry
        .register_kem(Arc::new(MlKemProvider::new()))
        .unwrap();
    let mut engine = Bpqa::new(policy, registry).unwrap();
    let recipient = engine.generate_key("ml-kem-768").unwrap();
    let sent = engine.encapsulate(recipient.key_id()).unwrap();
    let received = engine.decapsulate(&sent.envelope).unwrap();
    assert!(sent.shared_secret.constant_time_eq(&received));
    assert!(engine.sign(b"message", "document/v1").is_err());
}

#[test]
fn strict_verifier_can_import_a_public_bundle_containing_disabled_algorithms() {
    let mut signer = ready();
    signer
        .reload_policy(Policy::from_json(MIGRATED.as_bytes()).unwrap())
        .unwrap();
    let signature = signer.sign(b"message", "document/v1").unwrap();
    let strict = include_str!("../../../policy/strict-pqc.json");
    let mut verifier = engine(strict);
    for key in signer.public_keys() {
        verifier.trust_public_key(key).unwrap();
    }
    verifier
        .verify(b"message", &signature, "document/v1")
        .unwrap();
    assert!(verifier.generate_key("ed25519").is_err());
}
