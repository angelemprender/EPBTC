use bpqa_contracts::*;
use ml_dsa::{
    EncodedVerifyingKey, Keypair, MlDsa65, Seed, Signature, Signer, SigningKey, Verifier,
    VerifyingKey,
};
use zeroize::Zeroizing;

pub struct MlDsaProvider {
    descriptor: ModuleDescriptor,
}
impl Default for MlDsaProvider {
    fn default() -> Self {
        Self::new()
    }
}
impl MlDsaProvider {
    pub fn new() -> Self {
        Self {
            descriptor: ModuleDescriptor {
                api_version: API_VERSION,
                provider_id: "rustcrypto.ml-dsa-65".into(),
                implementation_version: "ml-dsa/0.1.3".into(),
                algorithm: AlgorithmDescriptor {
                    id: "ml-dsa-65".into(),
                    family: Family::Pqc,
                    capability: Capability::Signature,
                    public_key_len: 1952,
                    secret_key_len: 32,
                    output_len: 3309,
                    shared_secret_len: 0,
                },
            },
        }
    }
    fn signing_key(secret: &SecretBytes) -> Result<SigningKey<MlDsa65>> {
        let seed =
            Zeroizing::new(Seed::try_from(secret.expose_secret()).map_err(|_| Error::InvalidKey)?);
        Ok(SigningKey::from_seed(&seed))
    }
    fn verifying_key(bytes: &[u8]) -> Result<VerifyingKey<MlDsa65>> {
        let encoded =
            EncodedVerifyingKey::<MlDsa65>::try_from(bytes).map_err(|_| Error::InvalidKey)?;
        Ok(VerifyingKey::decode(&encoded))
    }
}
impl SignatureProvider for MlDsaProvider {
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
        Ok(Self::signing_key(secret)?.verifying_key().encode().to_vec())
    }
    fn validate_public_key(&self, bytes: &[u8]) -> Result<()> {
        Self::verifying_key(bytes).map(|_| ())
    }
    fn sign(&self, secret: &SecretBytes, message: &[u8]) -> Result<Vec<u8>> {
        Ok(Self::signing_key(secret)?
            .try_sign(message)
            .map_err(|_| Error::CryptoFailure("ml-dsa sign"))?
            .encode()
            .to_vec())
    }
    fn verify(&self, public_key: &[u8], message: &[u8], signature: &[u8]) -> Result<()> {
        let key = Self::verifying_key(public_key)?;
        let signature =
            Signature::<MlDsa65>::try_from(signature).map_err(|_| Error::VerificationFailed)?;
        key.verify(message, &signature)
            .map_err(|_| Error::VerificationFailed)
    }
}
