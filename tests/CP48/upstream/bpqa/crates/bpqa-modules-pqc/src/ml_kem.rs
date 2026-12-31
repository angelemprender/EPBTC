use bpqa_contracts::*;
use ml_kem::{
    kem::{Decapsulate, Encapsulate, KeyExport},
    Ciphertext, DecapsulationKey768, EncapsulationKey768, MlKem768, Seed,
};
use rand_chacha::ChaCha20Rng;
use rand_core::SeedableRng;
use zeroize::{Zeroize, Zeroizing};

pub struct MlKemProvider {
    descriptor: ModuleDescriptor,
}
impl Default for MlKemProvider {
    fn default() -> Self {
        Self::new()
    }
}
impl MlKemProvider {
    pub fn new() -> Self {
        Self {
            descriptor: ModuleDescriptor {
                api_version: API_VERSION,
                provider_id: "rustcrypto.ml-kem-768".into(),
                implementation_version: "ml-kem/0.3.8".into(),
                algorithm: AlgorithmDescriptor {
                    id: "ml-kem-768".into(),
                    family: Family::Pqc,
                    capability: Capability::Kem,
                    public_key_len: 1184,
                    secret_key_len: 64,
                    output_len: 1088,
                    shared_secret_len: 32,
                },
            },
        }
    }
    fn private_key(secret: &SecretBytes) -> Result<DecapsulationKey768> {
        let mut seed = Seed::try_from(secret.expose_secret()).map_err(|_| Error::InvalidKey)?;
        let key = DecapsulationKey768::from_seed(seed);
        seed.zeroize();
        Ok(key)
    }
    fn public(bytes: &[u8]) -> Result<EncapsulationKey768> {
        let encoded = bytes.try_into().map_err(|_| Error::InvalidKey)?;
        EncapsulationKey768::new(&encoded).map_err(|_| Error::InvalidKey)
    }
}
impl KemProvider for MlKemProvider {
    fn descriptor(&self) -> &ModuleDescriptor {
        &self.descriptor
    }
    fn generate_keypair(&self) -> Result<RawKeyPair> {
        let secret_key = SecretBytes::random(64)?;
        let public_key = self.public_key(&secret_key)?;
        Ok(RawKeyPair {
            public_key,
            secret_key,
        })
    }
    fn public_key(&self, secret: &SecretBytes) -> Result<Vec<u8>> {
        Ok(Self::private_key(secret)?
            .encapsulation_key()
            .to_bytes()
            .to_vec())
    }
    fn validate_public_key(&self, bytes: &[u8]) -> Result<()> {
        Self::public(bytes).map(|_| ())
    }
    fn encapsulate(&self, public_key: &[u8]) -> Result<RawEncapsulation> {
        let key = Self::public(public_key)?;
        let seed = SecretBytes::random(32)?;
        let mut rng = ChaCha20Rng::from_seed(
            seed.expose_secret()
                .try_into()
                .map_err(|_| Error::InvalidKey)?,
        );
        let (ciphertext, secret) = key.encapsulate_with_rng(&mut rng);
        let secret = Zeroizing::new(secret);
        Ok(RawEncapsulation {
            ciphertext: ciphertext.to_vec(),
            shared_secret: SecretBytes::new(secret.to_vec())?,
        })
    }
    fn decapsulate(&self, secret: &SecretBytes, ciphertext: &[u8]) -> Result<SecretBytes> {
        let ciphertext = Ciphertext::<MlKem768>::try_from(ciphertext)
            .map_err(|_| Error::InvalidInput("invalid ML-KEM ciphertext length".into()))?;
        let shared = Zeroizing::new(Self::private_key(secret)?.decapsulate(&ciphertext));
        SecretBytes::new(shared.to_vec())
    }
}
