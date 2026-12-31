use epb_sidecar::policy_v2::{check_creation, classify, program, Suite};
#[test]
fn boundaries_preserve_old_suite_definition() {
    let a = program(Suite::MlDsa, &[0; 32], &[0; 1952]).unwrap();
    let b = program(Suite::SlhDsa, &[0; 32], &[0; 32]).unwrap();
    for h in 0..=200 {
        assert_eq!(check_creation(&a, h).is_ok(), (1..140).contains(&h));
        assert_eq!(check_creation(&b, h).is_ok(), h >= 120);
    }
    assert_eq!(classify(&a).unwrap(), Some(Suite::MlDsa));
    assert_ne!(Suite::MlDsa.policy_id(), Suite::SlhDsa.policy_id());
}
#[test]
fn unknown_and_legacy_reserved_programs_are_rejected() {
    let mut a = program(Suite::MlDsa, &[0; 32], &[0; 1952]).unwrap();
    a[2] = 4;
    assert!(classify(&a).is_err());
    let mut legacy = vec![0x52, 0x20];
    legacy.extend_from_slice(&[0; 32]);
    assert!(check_creation(&legacy, 1).is_err());
    assert_eq!(classify(&[0x51]).unwrap(), None);
}

#[test]
fn third_suite_provider_and_creation_boundaries() {
    let suite = Suite::MlDsa87;
    let provider = suite.provider();
    let keys = provider.generate_keypair().unwrap();
    let sig = provider
        .sign(&keys.secret_key, b"EPB regtest vector")
        .unwrap();
    assert_eq!((keys.public_key.len(), sig.len()), suite.lengths());
    provider
        .verify(&keys.public_key, b"EPB regtest vector", &sig)
        .unwrap();
    let a = program(suite, &[0; 32], &keys.public_key).unwrap();
    assert!(check_creation(&a, 249).is_err());
    assert!(check_creation(&a, 250).is_ok());
    let old = program(Suite::SlhDsa, &[0; 32], &[0; 32]).unwrap();
    assert!(check_creation(&old, 269).is_ok());
    assert!(check_creation(&old, 270).is_err());
    assert_ne!(suite.policy_id(), Suite::MlDsa.policy_id());
}
