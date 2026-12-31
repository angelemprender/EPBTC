use bpqa_contracts::*;
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};

pub struct Ed25519Provider {
    descriptor: ModuleDescriptor,
}
impl Default for Ed25519Provider {
    fn default() -> Self {
        Self::new()
    }
}
impl Ed25519Provider {
    pub fn new() -> Self {
        Self {
            descriptor: ModuleDescriptor {
                api_version: API_VERSION,
                provider_id: "dalek.ed25519".into(),
                implementation_version: "ed25519-dalek/3.0.0".into(),
                algorithm: AlgorithmDescriptor {
                    id: "ed25519".into(),
                    family: Family::Classical,
                    capability: Capability::Signature,
                    public_key_len: 32,
                    secret_key_len: 32,
                    output_len: 64,
                    shared_secret_len: 0,
                },
            },
        }
    }
    /// Install a second provider instance under a distinct registry name for migration tests.
    pub fn with_provider_id(provider_id: &str) -> Result<Self> {
        validate_id(provider_id)?;
        let mut provider = Self::new();
        provider.descriptor.provider_id = provider_id.into();
        Ok(provider)
    }
    fn signing_key(secret: &SecretBytes) -> Result<SigningKey> {
        let bytes: &[u8; 32] = secret
            .expose_secret()
            .try_into()
            .map_err(|_| Error::InvalidKey)?;
        Ok(SigningKey::from_bytes(bytes))
    }
    fn verifying_key(bytes: &[u8]) -> Result<VerifyingKey> {
        let encoded: &[u8; 32] = bytes.try_into().map_err(|_| Error::InvalidKey)?;
        let key = VerifyingKey::from_bytes(encoded).map_err(|_| Error::InvalidKey)?;
        if key.is_weak() {
            return Err(Error::InvalidKey);
        }
        Ok(key)
    }
}
impl SignatureProvider for Ed25519Provider {
    fn descriptor(&self) -> &ModuleDescriptor {
        &self.descriptor
    }
    fn generate_keypair(&self) -> Result<RawKeyPair> {
        let secret_key = SecretBytes::random(32)?;
        let public_key = self.public_key(&secret_key)?;
        Ok(RawKeyPair {
            public_key,
            secret_key,
        })
    }
    fn public_key(&self, secret: &SecretBytes) -> Result<Vec<u8>> {
        Ok(Self::signing_key(secret)?
            .verifying_key()
            .to_bytes()
            .to_vec())
    }
    fn validate_public_key(&self, bytes: &[u8]) -> Result<()> {
        Self::verifying_key(bytes).map(|_| ())
    }
    fn sign(&self, secret: &SecretBytes, message: &[u8]) -> Result<Vec<u8>> {
        Ok(Self::signing_key(secret)?
            .try_sign(message)
            .map_err(|_| Error::CryptoFailure("ed25519 sign"))?
            .to_bytes()
            .to_vec())
    }
    fn verify(&self, public_key: &[u8], message: &[u8], signature: &[u8]) -> Result<()> {
        let key = Self::verifying_key(public_key)?;
        let signature = Signature::from_slice(signature).map_err(|_| Error::VerificationFailed)?;
        key.verify_strict(message, &signature)
            .map_err(|_| Error::VerificationFailed)
    }
}
