//! BPQA/1 contracts. Providers implement primitives; this crate defines their interfaces and formats.
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fmt;
use subtle::ConstantTimeEq;
use zeroize::Zeroizing;

pub const API_VERSION: u32 = 1;
pub const FORMAT_VERSION: u32 = 1;
pub const MAX_JSON_BYTES: usize = 1024 * 1024;
pub const MAX_MESSAGE_BYTES: usize = 16 * 1024 * 1024;
pub const MAX_BLOB_BYTES: usize = 65_536;

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("unsupported version: {0}")]
    UnsupportedVersion(u32),
    #[error("invalid input: {0}")]
    InvalidInput(String),
    #[error("invalid policy: {0}")]
    InvalidPolicy(String),
    #[error("provider contract violation: {0}")]
    ProviderContract(String),
    #[error("provider not installed: {0}")]
    MissingProvider(String),
    #[error("provider already registered: {0}")]
    DuplicateProvider(String),
    #[error("unknown profile: {0}")]
    UnknownProfile(String),
    #[error("operation rejected by policy: {0}")]
    PolicyRejected(String),
    #[error("key not trusted or unavailable: {0}")]
    UnknownKey(String),
    #[error("invalid key")]
    InvalidKey,
    #[error("verification failed")]
    VerificationFailed,
    #[error("cryptographic provider failed: {0}")]
    CryptoFailure(&'static str),
    #[error("system randomness unavailable")]
    Randomness,
    #[error("serialization failed")]
    Serialization,
    #[error("I/O failed: {0}")]
    Io(#[from] std::io::Error),
}
impl Error {
    pub fn code(&self) -> &'static str {
        match self {
            Self::UnsupportedVersion(_) => "unsupported_version",
            Self::InvalidInput(_) => "invalid_input",
            Self::InvalidPolicy(_) => "invalid_policy",
            Self::ProviderContract(_) => "provider_contract",
            Self::MissingProvider(_) => "missing_provider",
            Self::DuplicateProvider(_) => "duplicate_provider",
            Self::UnknownProfile(_) => "unknown_profile",
            Self::PolicyRejected(_) => "policy_rejected",
            Self::UnknownKey(_) => "unknown_key",
            Self::InvalidKey => "invalid_key",
            Self::VerificationFailed => "verification_failed",
            Self::CryptoFailure(_) => "crypto_failure",
            Self::Randomness => "randomness_unavailable",
            Self::Serialization => "serialization",
            Self::Io(_) => "io",
        }
    }
}
pub type Result<T> = std::result::Result<T, Error>;

pub fn validate_id(value: &str) -> Result<()> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || b".-_:/".contains(&c))
    {
        return Err(Error::InvalidInput("invalid identifier".into()));
    }
    Ok(())
}
pub fn validate_key_id(value: &str) -> Result<()> {
    let Some(digest) = value.strip_prefix("sha256:") else {
        return Err(Error::InvalidKey);
    };
    if digest.len() != 64
        || !digest
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(Error::InvalidKey);
    }
    Ok(())
}
pub fn check_version(version: u32) -> Result<()> {
    if version != FORMAT_VERSION {
        return Err(Error::UnsupportedVersion(version));
    }
    Ok(())
}
pub fn parse_json<T: serde::de::DeserializeOwned>(bytes: &[u8]) -> Result<T> {
    if bytes.len() > MAX_JSON_BYTES {
        return Err(Error::InvalidInput("JSON exceeds size limit".into()));
    }
    serde_json::from_slice(bytes)
        .map_err(|_| Error::InvalidInput("malformed JSON or unknown fields".into()))
}
pub fn encode_json<T: Serialize>(value: &T) -> Result<Vec<u8>> {
    serde_json::to_vec_pretty(value).map_err(|_| Error::Serialization)
}
fn frame(out: &mut Vec<u8>, bytes: &[u8]) {
    out.extend_from_slice(&(bytes.len() as u32).to_be_bytes());
    out.extend_from_slice(bytes);
}
pub fn key_id(algorithm: &str, public_key: &[u8]) -> Result<String> {
    validate_id(algorithm)?;
    if public_key.is_empty() || public_key.len() > MAX_BLOB_BYTES {
        return Err(Error::InvalidKey);
    }
    let mut data = b"BPQA-KEY-ID-V1\0".to_vec();
    frame(&mut data, algorithm.as_bytes());
    frame(&mut data, public_key);
    let hash = Sha256::digest(&data);
    let mut result = String::from("sha256:");
    use std::fmt::Write;
    for b in hash {
        write!(&mut result, "{b:02x}").map_err(|_| Error::Serialization)?;
    }
    Ok(result)
}

/// Secrets do not implement Clone or Serialize and Debug always redacts their contents.
pub struct SecretBytes(Zeroizing<Vec<u8>>);
impl SecretBytes {
    pub fn new(bytes: Vec<u8>) -> Result<Self> {
        if bytes.is_empty() || bytes.len() > MAX_BLOB_BYTES {
            return Err(Error::InvalidKey);
        }
        Ok(Self(Zeroizing::new(bytes)))
    }
    pub fn random(length: usize) -> Result<Self> {
        if length == 0 || length > MAX_BLOB_BYTES {
            return Err(Error::InvalidKey);
        }
        let mut bytes = Zeroizing::new(vec![0; length]);
        getrandom::fill(&mut bytes).map_err(|_| Error::Randomness)?;
        Ok(Self(bytes))
    }
    pub fn expose_secret(&self) -> &[u8] {
        &self.0
    }
    pub fn constant_time_eq(&self, other: &Self) -> bool {
        bool::from(self.0.as_slice().ct_eq(other.0.as_slice()))
    }
}
impl fmt::Debug for SecretBytes {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("SecretBytes([REDACTED])")
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Family {
    Classical,
    Pqc,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Capability {
    Signature,
    Kem,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AlgorithmDescriptor {
    pub id: String,
    pub family: Family,
    pub capability: Capability,
    pub public_key_len: usize,
    pub secret_key_len: usize,
    pub output_len: usize,
    pub shared_secret_len: usize,
}
impl AlgorithmDescriptor {
    pub fn validate(&self) -> Result<()> {
        validate_id(&self.id)?;
        for n in [self.public_key_len, self.secret_key_len, self.output_len] {
            if n == 0 || n > MAX_BLOB_BYTES {
                return Err(Error::ProviderContract("invalid encoded length".into()));
            }
        }
        let known = match self.id.as_str() {
            "ed25519" => Some((Family::Classical, Capability::Signature, 32, 32, 64, 0)),
            "ml-dsa-65" => Some((Family::Pqc, Capability::Signature, 1952, 32, 3309, 0)),
            "slh-dsa-shake-128f" => Some((Family::Pqc, Capability::Signature, 32, 64, 17088, 0)),
            "dhkem-x25519-hkdf-sha256" => {
                Some((Family::Classical, Capability::Kem, 32, 32, 32, 32))
            }
            "ml-kem-768" => Some((Family::Pqc, Capability::Kem, 1184, 64, 1088, 32)),
            _ => None,
        };
        if let Some(expected) = known {
            if (
                self.family,
                self.capability,
                self.public_key_len,
                self.secret_key_len,
                self.output_len,
                self.shared_secret_len,
            ) != expected
            {
                return Err(Error::ProviderContract(
                    "known algorithm contract cannot be redefined".into(),
                ));
            }
        }
        match self.capability {
            Capability::Signature if self.shared_secret_len != 0 => {
                return Err(Error::ProviderContract(
                    "signature has shared-secret output".into(),
                ))
            }
            Capability::Kem
                if self.shared_secret_len == 0 || self.shared_secret_len > MAX_BLOB_BYTES =>
            {
                return Err(Error::ProviderContract(
                    "invalid shared-secret length".into(),
                ))
            }
            _ => {}
        }
        Ok(())
    }
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ModuleDescriptor {
    pub api_version: u32,
    pub provider_id: String,
    pub implementation_version: String,
    pub algorithm: AlgorithmDescriptor,
}
impl ModuleDescriptor {
    pub fn validate(&self, capability: Capability) -> Result<()> {
        if self.api_version != API_VERSION {
            return Err(Error::UnsupportedVersion(self.api_version));
        }
        validate_id(&self.provider_id)?;
        if self.implementation_version.is_empty() || self.implementation_version.len() > 128 {
            return Err(Error::ProviderContract(
                "invalid implementation version".into(),
            ));
        }
        self.algorithm.validate()?;
        if self.algorithm.capability != capability {
            return Err(Error::ProviderContract("capability mismatch".into()));
        }
        Ok(())
    }
}
#[derive(Debug)]
pub struct RawKeyPair {
    pub public_key: Vec<u8>,
    pub secret_key: SecretBytes,
}
#[derive(Debug)]
pub struct RawEncapsulation {
    pub ciphertext: Vec<u8>,
    pub shared_secret: SecretBytes,
}
pub trait SignatureProvider: Send + Sync {
    fn descriptor(&self) -> &ModuleDescriptor;
    fn generate_keypair(&self) -> Result<RawKeyPair>;
    fn public_key(&self, secret: &SecretBytes) -> Result<Vec<u8>>;
    fn validate_public_key(&self, public_key: &[u8]) -> Result<()>;
    fn sign(&self, secret: &SecretBytes, message: &[u8]) -> Result<Vec<u8>>;
    fn verify(&self, public_key: &[u8], message: &[u8], signature: &[u8]) -> Result<()>;
}
pub trait KemProvider: Send + Sync {
    fn descriptor(&self) -> &ModuleDescriptor;
    fn generate_keypair(&self) -> Result<RawKeyPair>;
    fn public_key(&self, secret: &SecretBytes) -> Result<Vec<u8>>;
    fn validate_public_key(&self, public_key: &[u8]) -> Result<()>;
    fn encapsulate(&self, public_key: &[u8]) -> Result<RawEncapsulation>;
    fn decapsulate(&self, secret: &SecretBytes, ciphertext: &[u8]) -> Result<SecretBytes>;
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PublicKey {
    format: String,
    version: u32,
    algorithm: String,
    key_id: String,
    #[serde(with = "base64_bytes")]
    public_key: Vec<u8>,
}
impl PublicKey {
    pub fn new(algorithm: &str, bytes: Vec<u8>) -> Result<Self> {
        Ok(Self {
            format: "bpqa-public-key".into(),
            version: FORMAT_VERSION,
            key_id: key_id(algorithm, &bytes)?,
            algorithm: algorithm.into(),
            public_key: bytes,
        })
    }
    pub fn validate(&self) -> Result<()> {
        check_version(self.version)?;
        if self.format != "bpqa-public-key" {
            return Err(Error::InvalidKey);
        }
        if self.key_id != key_id(&self.algorithm, &self.public_key)? {
            return Err(Error::InvalidKey);
        }
        Ok(())
    }
    pub fn algorithm(&self) -> &str {
        &self.algorithm
    }
    pub fn key_id(&self) -> &str {
        &self.key_id
    }
    pub fn as_bytes(&self) -> &[u8] {
        &self.public_key
    }
    pub fn from_json(bytes: &[u8]) -> Result<Self> {
        let key: Self = parse_json(bytes)?;
        key.validate()?;
        Ok(key)
    }
    pub fn to_json(&self) -> Result<Vec<u8>> {
        self.validate()?;
        encode_json(self)
    }
}
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SignatureMode {
    Single,
    DualRequired,
}
impl SignatureMode {
    pub fn tag(self) -> u8 {
        match self {
            Self::Single => 1,
            Self::DualRequired => 2,
        }
    }
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SignatureComponent {
    pub algorithm: String,
    pub key_id: String,
    #[serde(with = "base64_bytes")]
    pub signature: Vec<u8>,
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SignatureEnvelope {
    pub format: String,
    pub version: u32,
    pub profile: String,
    pub mode: SignatureMode,
    pub context: String,
    pub components: Vec<SignatureComponent>,
}
impl SignatureEnvelope {
    fn validate_header(&self) -> Result<()> {
        check_version(self.version)?;
        if self.format != "bpqa-signature" {
            return Err(Error::InvalidInput("wrong envelope type".into()));
        }
        validate_id(&self.profile)?;
        validate_id(&self.context)?;
        let count = match self.mode {
            SignatureMode::Single => 1,
            SignatureMode::DualRequired => 2,
        };
        if self.components.len() != count {
            return Err(Error::VerificationFailed);
        }
        for c in &self.components {
            validate_id(&c.algorithm)?;
            validate_key_id(&c.key_id)?;
        }
        Ok(())
    }
    pub fn validate(&self) -> Result<()> {
        self.validate_header()?;
        for c in &self.components {
            if c.signature.is_empty() || c.signature.len() > MAX_BLOB_BYTES {
                return Err(Error::VerificationFailed);
            }
        }
        Ok(())
    }
    pub fn from_json(bytes: &[u8]) -> Result<Self> {
        let result: Self = parse_json(bytes)?;
        result.validate()?;
        Ok(result)
    }
    pub fn to_json(&self) -> Result<Vec<u8>> {
        self.validate()?;
        encode_json(self)
    }
}
/// Canonical binary transcript, independent of JSON property order, spacing or provider IDs.
pub fn signature_transcript(envelope: &SignatureEnvelope, message: &[u8]) -> Result<Vec<u8>> {
    envelope.validate_header()?;
    if message.len() > MAX_MESSAGE_BYTES {
        return Err(Error::InvalidInput("message exceeds size limit".into()));
    }
    let mut out = b"BPQA-SIGNATURE-V1\0".to_vec();
    out.extend_from_slice(&envelope.version.to_be_bytes());
    frame(&mut out, envelope.profile.as_bytes());
    out.push(envelope.mode.tag());
    frame(&mut out, envelope.context.as_bytes());
    out.extend_from_slice(&(envelope.components.len() as u32).to_be_bytes());
    for component in &envelope.components {
        frame(&mut out, component.algorithm.as_bytes());
        frame(&mut out, component.key_id.as_bytes());
    }
    out.extend_from_slice(&(message.len() as u64).to_be_bytes());
    out.extend_from_slice(message);
    Ok(out)
}
/// KEM transport record. It is not an authenticated channel or an encrypted file format.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct KemEnvelope {
    pub format: String,
    pub version: u32,
    pub profile: String,
    pub algorithm: String,
    pub recipient_key_id: String,
    #[serde(with = "base64_bytes")]
    pub ciphertext: Vec<u8>,
}
impl KemEnvelope {
    pub fn validate(&self) -> Result<()> {
        check_version(self.version)?;
        if self.format != "bpqa-kem" {
            return Err(Error::InvalidInput("wrong envelope type".into()));
        }
        validate_id(&self.profile)?;
        validate_id(&self.algorithm)?;
        validate_key_id(&self.recipient_key_id)?;
        if self.ciphertext.is_empty() || self.ciphertext.len() > MAX_BLOB_BYTES {
            return Err(Error::InvalidInput("invalid encapsulation length".into()));
        }
        Ok(())
    }
    pub fn from_json(bytes: &[u8]) -> Result<Self> {
        let result: Self = parse_json(bytes)?;
        result.validate()?;
        Ok(result)
    }
    pub fn to_json(&self) -> Result<Vec<u8>> {
        self.validate()?;
        encode_json(self)
    }
}
#[derive(Debug)]
pub struct Encapsulation {
    pub envelope: KemEnvelope,
    pub shared_secret: SecretBytes,
}

pub mod base64_bytes {
    use base64::{engine::general_purpose::STANDARD, Engine};
    use serde::{Deserialize, Deserializer, Serializer};
    pub fn serialize<S: Serializer>(
        bytes: &[u8],
        serializer: S,
    ) -> std::result::Result<S::Ok, S::Error> {
        serializer.serialize_str(&STANDARD.encode(bytes))
    }
    pub fn deserialize<'de, D: Deserializer<'de>>(
        deserializer: D,
    ) -> std::result::Result<Vec<u8>, D::Error> {
        let text = String::deserialize(deserializer)?;
        if text.len() > super::MAX_BLOB_BYTES.div_ceil(3) * 4 {
            return Err(serde::de::Error::custom("base64 exceeds size limit"));
        }
        let bytes = STANDARD
            .decode(&text)
            .map_err(|_| serde::de::Error::custom("invalid base64"))?;
        if bytes.len() > super::MAX_BLOB_BYTES || STANDARD.encode(&bytes) != text {
            return Err(serde::de::Error::custom("noncanonical base64"));
        }
        Ok(bytes)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn secrets_are_redacted_and_compared() {
        let a = SecretBytes::new(vec![42; 32]).unwrap();
        let b = SecretBytes::new(vec![42; 32]).unwrap();
        assert_eq!(format!("{a:?}"), "SecretBytes([REDACTED])");
        assert!(a.constant_time_eq(&b));
        assert!(!a.constant_time_eq(&SecretBytes::new(vec![43; 32]).unwrap()));
    }
    #[test]
    fn public_key_identity_is_bound_to_algorithm_and_bytes() {
        let a = PublicKey::new("ed25519", vec![1; 32]).unwrap();
        let mut value = serde_json::to_value(&a).unwrap();
        value["algorithm"] = "ml-dsa-65".into();
        assert!(PublicKey::from_json(&serde_json::to_vec(&value).unwrap()).is_err());
        assert_ne!(
            key_id("ed25519", &[1; 32]).unwrap(),
            key_id("ed25519", &[2; 32]).unwrap()
        );
    }
    #[test]
    fn unknown_versions_fields_and_oversized_json_are_rejected() {
        let a = PublicKey::new("ed25519", vec![1; 32]).unwrap();
        let mut value = serde_json::to_value(&a).unwrap();
        value["version"] = 2.into();
        assert!(matches!(
            PublicKey::from_json(&serde_json::to_vec(&value).unwrap()),
            Err(Error::UnsupportedVersion(2))
        ));
        value["version"] = 1.into();
        value["extra"] = true.into();
        assert!(PublicKey::from_json(&serde_json::to_vec(&value).unwrap()).is_err());
        assert!(parse_json::<PublicKey>(&vec![b' '; MAX_JSON_BYTES + 1]).is_err());
    }
}
