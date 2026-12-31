use bpqa_contracts::*;
use hpke::{
    kem::{Kem, X25519HkdfSha256},
    Deserializable, Serializable,
};
use rand_chacha::ChaCha20Rng;
use rand_core::SeedableRng;
use zeroize::Zeroizing;

type Scheme = X25519HkdfSha256;
type PrivateKey = <Scheme as Kem>::PrivateKey;
type Public = <Scheme as Kem>::PublicKey;
type Ciphertext = <Scheme as Kem>::EncappedKey;

fn rng() -> Result<ChaCha20Rng> {
    let seed = SecretBytes::random(32)?;
    Ok(ChaCha20Rng::from_seed(
        seed.expose_secret()
            .try_into()
            .map_err(|_| Error::InvalidKey)?,
    ))
}
pub struct DhKemProvider {
    descriptor: ModuleDescriptor,
}
impl Default for DhKemProvider {
    fn default() -> Self {
        Self::new()
    }
}
impl DhKemProvider {
    pub fn new() -> Self {
        Self {
            descriptor: ModuleDescriptor {
                api_version: API_VERSION,
                provider_id: "hpke.dhkem-x25519".into(),
                implementation_version: "hpke/0.15.3".into(),
                algorithm: AlgorithmDescriptor {
                    id: "dhkem-x25519-hkdf-sha256".into(),
                    family: Family::Classical,
                    capability: Capability::Kem,
                    public_key_len: 32,
                    secret_key_len: 32,
                    output_len: 32,
                    shared_secret_len: 32,
                },
            },
        }
    }
}
impl KemProvider for DhKemProvider {
    fn descriptor(&self) -> &ModuleDescriptor {
        &self.descriptor
    }
    fn generate_keypair(&self) -> Result<RawKeyPair> {
        let (private, public) = Scheme::gen_keypair_with_rng(&mut rng()?);
        let encoded = Zeroizing::new(private.to_bytes());
        Ok(RawKeyPair {
            public_key: public.to_bytes().to_vec(),
            secret_key: SecretBytes::new(encoded.to_vec())?,
        })
    }
    fn public_key(&self, secret: &SecretBytes) -> Result<Vec<u8>> {
        let private =
            PrivateKey::from_bytes(secret.expose_secret()).map_err(|_| Error::InvalidKey)?;
        Ok(Scheme::sk_to_pk(&private).to_bytes().to_vec())
    }
    fn validate_public_key(&self, bytes: &[u8]) -> Result<()> {
        Public::from_bytes(bytes).map_err(|_| Error::InvalidKey)?;
        if bytes.iter().all(|b| *b == 0) {
            return Err(Error::InvalidKey);
        }
        Ok(())
    }
    fn encapsulate(&self, public_key: &[u8]) -> Result<RawEncapsulation> {
        self.validate_public_key(public_key)?;
        let public = Public::from_bytes(public_key).map_err(|_| Error::InvalidKey)?;
        let (secret, ciphertext) = Scheme::encap_with_rng(&public, None, &mut rng()?)
            .map_err(|_| Error::CryptoFailure("dhkem encapsulate"))?;
        Ok(RawEncapsulation {
            ciphertext: ciphertext.to_bytes().to_vec(),
            shared_secret: SecretBytes::new(secret.0.to_vec())?,
        })
    }
    fn decapsulate(&self, secret: &SecretBytes, ciphertext: &[u8]) -> Result<SecretBytes> {
        let private =
            PrivateKey::from_bytes(secret.expose_secret()).map_err(|_| Error::InvalidKey)?;
        let ciphertext = Ciphertext::from_bytes(ciphertext)
            .map_err(|_| Error::InvalidInput("invalid DHKEM ciphertext".into()))?;
        let shared = Scheme::decap(&private, None, &ciphertext)
            .map_err(|_| Error::CryptoFailure("dhkem decapsulate"))?;
        SecretBytes::new(shared.0.to_vec())
    }
}
