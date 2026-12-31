use bpqa_contracts::*;
use getrandom::{rand_core::TryCryptoRng, SysRng};
use rand_chacha::ChaCha20Rng;
use rand_core::SeedableRng;
use slh_dsa::{
    signature::{Keypair, Verifier},
    Shake128f, Signature, SigningKey, VerifyingKey,
};
use zeroize::Zeroizing;

pub struct SlhDsaProvider {
    descriptor: ModuleDescriptor,
}
impl Default for SlhDsaProvider {
    fn default() -> Self {
        Self::new()
    }
}
impl SlhDsaProvider {
    pub fn new() -> Self {
        Self {
            descriptor: ModuleDescriptor {
                api_version: API_VERSION,
                provider_id: "rustcrypto.slh-dsa-shake-128f".into(),
                implementation_version: "slh-dsa/0.2.0".into(),
                algorithm: AlgorithmDescriptor {
                    id: "slh-dsa-shake-128f".into(),
                    family: Family::Pqc,
                    capability: Capability::Signature,
                    public_key_len: 32,
                    secret_key_len: 64,
                    output_len: 17088,
                    shared_secret_len: 0,
                },
            },
        }
    }
    // FIPS 205 hedged signing, with an application-owned zeroizing randomizer.
    // SHAKE-128f has n = 16; preserve the original empty context.
    fn sign_with_rng<R: TryCryptoRng + ?Sized>(
        secret: &SecretBytes,
        message: &[u8],
        rng: &mut R,
    ) -> Result<Vec<u8>> {
        let key = Self::signing_key(secret)?;
        let mut randomizer = Zeroizing::new([0u8; 16]);
        rng.try_fill_bytes(randomizer.as_mut())
            .map_err(|_| Error::Randomness)?;
        Ok(key
            .try_sign_with_context(message, &[], Some(randomizer.as_ref()))
            .map_err(|_| Error::CryptoFailure("slh-dsa sign"))?
            .to_bytes()
            .to_vec())
    }
    fn signing_key(secret: &SecretBytes) -> Result<SigningKey<Shake128f>> {
        SigningKey::try_from(secret.expose_secret()).map_err(|_| Error::InvalidKey)
    }
}
impl SignatureProvider for SlhDsaProvider {
    fn descriptor(&self) -> &ModuleDescriptor {
        &self.descriptor
    }
    fn generate_keypair(&self) -> Result<RawKeyPair> {
        let seed = SecretBytes::random(32)?;
        let mut rng = ChaCha20Rng::from_seed(
            seed.expose_secret()
                .try_into()
                .map_err(|_| Error::InvalidKey)?,
        );
        let key = SigningKey::<Shake128f>::new(&mut rng);
        let encoded = Zeroizing::new(key.to_bytes());
        Ok(RawKeyPair {
            public_key: key.verifying_key().to_bytes().to_vec(),
            secret_key: SecretBytes::new(encoded.to_vec())?,
        })
    }
    fn public_key(&self, secret: &SecretBytes) -> Result<Vec<u8>> {
        Ok(Self::signing_key(secret)?
            .verifying_key()
            .to_bytes()
            .to_vec())
    }
    fn validate_public_key(&self, bytes: &[u8]) -> Result<()> {
        VerifyingKey::<Shake128f>::try_from(bytes)
            .map(|_| ())
            .map_err(|_| Error::InvalidKey)
    }
    fn sign(&self, secret: &SecretBytes, message: &[u8]) -> Result<Vec<u8>> {
        Self::sign_with_rng(secret, message, &mut SysRng)
    }
    fn verify(&self, public_key: &[u8], message: &[u8], signature: &[u8]) -> Result<()> {
        let key = VerifyingKey::<Shake128f>::try_from(public_key).map_err(|_| Error::InvalidKey)?;
        let signature =
            Signature::<Shake128f>::try_from(signature).map_err(|_| Error::VerificationFailed)?;
        key.verify(message, &signature)
            .map_err(|_| Error::VerificationFailed)
    }
}

#[cfg(test)]
mod cp50_entropy_tests {
    use super::*;
    use getrandom::rand_core::{TryCryptoRng, TryRng};
    struct Unavailable;
    impl TryRng for Unavailable {
        type Error = std::io::Error;
        fn try_next_u32(&mut self) -> std::result::Result<u32, Self::Error> {
            Err(std::io::Error::other("synthetic entropy unavailable"))
        }
        fn try_next_u64(&mut self) -> std::result::Result<u64, Self::Error> {
            Err(std::io::Error::other("synthetic entropy unavailable"))
        }
        fn try_fill_bytes(&mut self, _dest: &mut [u8]) -> std::result::Result<(), Self::Error> {
            Err(std::io::Error::other("synthetic entropy unavailable"))
        }
    }
    impl TryCryptoRng for Unavailable {}
    #[test]
    fn cp50_entropy_failure_returns_error() {
        let provider = SlhDsaProvider::new();
        let key = provider.generate_keypair().expect("disposable key");
        let result = SlhDsaProvider::sign_with_rng(
            &key.secret_key,
            b"CP50 disposable entropy test",
            &mut Unavailable,
        );
        assert!(matches!(result, Err(Error::Randomness)));
    }
}
