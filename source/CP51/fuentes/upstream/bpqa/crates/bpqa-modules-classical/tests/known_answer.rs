use bpqa_contracts::*;
use bpqa_modules_classical::Ed25519Provider;
fn hex(text: &str) -> Vec<u8> {
    assert_eq!(
        text.len() % 2,
        0,
        "test vector contains an incomplete hex byte"
    );
    text.as_bytes()
        .as_chunks::<2>()
        .0
        .iter()
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect()
}
#[test]
fn rfc8032_ed25519_test_vector_one() {
    // RFC 8032 section 7.1, TEST 1 (empty message).
    let secret = SecretBytes::new(hex(
        "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
    ))
    .unwrap();
    let public = hex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a");
    let expected = hex(concat!(
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155",
        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
    ));
    let provider = Ed25519Provider::new();
    assert_eq!(provider.public_key(&secret).unwrap(), public);
    assert_eq!(provider.sign(&secret, b"").unwrap(), expected);
    provider.verify(&public, b"", &expected).unwrap();
    assert!(provider.verify(&public, b"x", &expected).is_err());
}
