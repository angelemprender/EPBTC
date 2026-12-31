use crate::{
    audit::{AuditEvent, AuditLog},
    *,
};
use bpqa_contracts::*;
use std::{collections::BTreeMap, sync::Arc};

/// Application-facing chassis. A policy reload changes defaults, never existing envelope metadata.
pub struct Bpqa {
    registry: ModuleRegistry,
    policy: Policy,
    profile_history: BTreeMap<String, SignatureProfile>,
    kem_history: BTreeMap<String, KemProfile>,
    trusted_keys: BTreeMap<String, PublicKey>,
    private_keys: BTreeMap<String, SecretBytes>,
    signing_keys: BTreeMap<String, String>,
    audit: AuditLog,
}
impl Bpqa {
    pub fn new(policy: Policy, registry: ModuleRegistry) -> Result<Self> {
        policy.validate(&registry)?;
        let profile_history = policy
            .signature_profiles
            .iter()
            .map(|p| (p.id.clone(), p.clone()))
            .collect();
        let kem_history = policy
            .kem_profiles
            .iter()
            .map(|p| (p.id.clone(), p.clone()))
            .collect();
        Ok(Self {
            registry,
            policy,
            profile_history,
            kem_history,
            trusted_keys: BTreeMap::new(),
            private_keys: BTreeMap::new(),
            signing_keys: BTreeMap::new(),
            audit: AuditLog::default(),
        })
    }
    pub fn policy(&self) -> &Policy {
        &self.policy
    }
    pub fn modules(&self) -> Vec<ModuleDescriptor> {
        self.registry.list()
    }
    pub fn audit_events(&self) -> Vec<AuditEvent> {
        self.audit.events()
    }
    pub fn public_keys(&self) -> Vec<PublicKey> {
        self.trusted_keys.values().cloned().collect()
    }
    pub fn install_signature_provider(
        &mut self,
        provider: Arc<dyn SignatureProvider>,
    ) -> Result<()> {
        self.registry.register_signature(provider)
    }
    pub fn install_kem_provider(&mut self, provider: Arc<dyn KemProvider>) -> Result<()> {
        self.registry.register_kem(provider)
    }
    /// Fully validate a new policy before committing any change.
    pub fn reload_policy(&mut self, policy: Policy) -> Result<()> {
        let result = (|| {
            if policy.revision <= self.policy.revision {
                return Err(Error::InvalidPolicy("revision must increase".into()));
            }
            policy.validate(&self.registry)?;
            for p in &policy.signature_profiles {
                if self.profile_history.get(&p.id).is_some_and(|old| old != p) {
                    return Err(Error::InvalidPolicy(
                        "signature profile ID cannot change meaning".into(),
                    ));
                }
                if self.kem_history.contains_key(&p.id) {
                    return Err(Error::InvalidPolicy(
                        "profile capability cannot change".into(),
                    ));
                }
            }
            for p in &policy.kem_profiles {
                if self.kem_history.get(&p.id).is_some_and(|old| old != p) {
                    return Err(Error::InvalidPolicy(
                        "KEM profile ID cannot change meaning".into(),
                    ));
                }
                if self.profile_history.contains_key(&p.id) {
                    return Err(Error::InvalidPolicy(
                        "profile capability cannot change".into(),
                    ));
                }
            }
            for p in &policy.signature_profiles {
                self.profile_history.insert(p.id.clone(), p.clone());
            }
            for p in &policy.kem_profiles {
                self.kem_history.insert(p.id.clone(), p.clone());
            }
            self.policy = policy;
            Ok(())
        })();
        self.audit.record(
            self.policy.revision,
            "reload_policy",
            "",
            result.as_ref().err(),
        );
        result
    }
    fn descriptor(&self, algorithm: &str, creation: bool) -> Result<ModuleDescriptor> {
        let rule = self.policy.authorize(algorithm, creation)?;
        let descriptor = self.registry.descriptor(&rule.provider)?;
        if descriptor.algorithm.id != algorithm {
            return Err(Error::ProviderContract("algorithm mismatch".into()));
        }
        Ok(descriptor.clone())
    }
    fn signature_provider(
        &self,
        algorithm: &str,
        creation: bool,
    ) -> Result<Arc<dyn SignatureProvider>> {
        let descriptor = self.descriptor(algorithm, creation)?;
        self.registry.signature(&descriptor.provider_id)
    }
    fn kem_provider(&self, algorithm: &str, creation: bool) -> Result<Arc<dyn KemProvider>> {
        let descriptor = self.descriptor(algorithm, creation)?;
        self.registry.kem(&descriptor.provider_id)
    }
    /// Importing a public key is an explicit trust decision by the host application.
    pub fn trust_public_key(&mut self, public_key: PublicKey) -> Result<()> {
        public_key.validate()?;
        // Trust administration is independent of whether the algorithm can currently execute.
        let rule = self.policy.module(public_key.algorithm())?;
        let descriptor = self.registry.descriptor(&rule.provider)?.clone();
        if public_key.as_bytes().len() != descriptor.algorithm.public_key_len {
            return Err(Error::InvalidKey);
        }
        match descriptor.algorithm.capability {
            Capability::Signature => self
                .registry
                .signature(&descriptor.provider_id)?
                .validate_public_key(public_key.as_bytes())?,
            Capability::Kem => self
                .registry
                .kem(&descriptor.provider_id)?
                .validate_public_key(public_key.as_bytes())?,
        }
        if self
            .trusted_keys
            .get(public_key.key_id())
            .is_some_and(|old| old != &public_key)
        {
            return Err(Error::InvalidKey);
        }
        self.trusted_keys
            .insert(public_key.key_id().into(), public_key);
        Ok(())
    }
    pub fn revoke_key(&mut self, key_id: &str) {
        self.private_keys.remove(key_id);
        self.trusted_keys.remove(key_id);
        self.signing_keys.retain(|_, id| id != key_id);
    }
    /// Imports validated secret material. Storage encryption and HSM integration belong to the host.
    pub fn import_keypair(&mut self, algorithm: &str, pair: RawKeyPair) -> Result<PublicKey> {
        let descriptor = self.descriptor(algorithm, false)?;
        if pair.secret_key.expose_secret().len() != descriptor.algorithm.secret_key_len {
            return Err(Error::InvalidKey);
        }
        let derived = match descriptor.algorithm.capability {
            Capability::Signature => self
                .registry
                .signature(&descriptor.provider_id)?
                .public_key(&pair.secret_key)?,
            Capability::Kem => self
                .registry
                .kem(&descriptor.provider_id)?
                .public_key(&pair.secret_key)?,
        };
        if derived != pair.public_key {
            return Err(Error::InvalidKey);
        }
        let public = PublicKey::new(algorithm, pair.public_key)?;
        self.trust_public_key(public.clone())?;
        self.private_keys
            .insert(public.key_id().into(), pair.secret_key);
        if descriptor.algorithm.capability == Capability::Signature {
            self.signing_keys
                .insert(algorithm.into(), public.key_id().into());
        }
        Ok(public)
    }
    pub fn generate_key(&mut self, algorithm: &str) -> Result<PublicKey> {
        let descriptor = self.descriptor(algorithm, true)?;
        let pair = match descriptor.algorithm.capability {
            Capability::Signature => self
                .registry
                .signature(&descriptor.provider_id)?
                .generate_keypair()?,
            Capability::Kem => self
                .registry
                .kem(&descriptor.provider_id)?
                .generate_keypair()?,
        };
        self.import_keypair(algorithm, pair)
    }
    pub fn use_signing_key(&mut self, key_id: &str) -> Result<()> {
        let key = self
            .trusted_keys
            .get(key_id)
            .ok_or_else(|| Error::UnknownKey(key_id.into()))?;
        self.signature_provider(key.algorithm(), true)?;
        if !self.private_keys.contains_key(key_id) {
            return Err(Error::UnknownKey(key_id.into()));
        }
        self.signing_keys
            .insert(key.algorithm().into(), key_id.into());
        Ok(())
    }
    pub fn sign(&mut self, message: &[u8], context: &str) -> Result<SignatureEnvelope> {
        let profile = self
            .policy
            .default_signature_profile
            .clone()
            .ok_or_else(|| {
                Error::PolicyRejected("signature capability is not configured".into())
            })?;
        self.sign_with_profile(message, context, &profile)
    }
    pub fn sign_with_profile(
        &mut self,
        message: &[u8],
        context: &str,
        profile_id: &str,
    ) -> Result<SignatureEnvelope> {
        let result = self.sign_inner(message, context, profile_id);
        self.audit.record(
            self.policy.revision,
            "sign",
            profile_id,
            result.as_ref().err(),
        );
        result
    }
    fn sign_inner(
        &self,
        message: &[u8],
        context: &str,
        profile_id: &str,
    ) -> Result<SignatureEnvelope> {
        let profile = self.policy.signature_profile(profile_id)?;
        let mut envelope = SignatureEnvelope {
            format: "bpqa-signature".into(),
            version: FORMAT_VERSION,
            profile: profile.id.clone(),
            mode: profile.mode,
            context: context.into(),
            components: vec![],
        };
        for algorithm in &profile.algorithms {
            self.signature_provider(algorithm, true)?;
            let key_id = self
                .signing_keys
                .get(algorithm)
                .ok_or_else(|| Error::UnknownKey(algorithm.clone()))?;
            if !self.trusted_keys.contains_key(key_id) {
                return Err(Error::UnknownKey(key_id.clone()));
            }
            envelope.components.push(SignatureComponent {
                algorithm: algorithm.clone(),
                key_id: key_id.clone(),
                signature: vec![],
            });
        }
        let transcript = signature_transcript(&envelope, message)?;
        for component in &mut envelope.components {
            let provider = self.signature_provider(&component.algorithm, true)?;
            let secret = self
                .private_keys
                .get(&component.key_id)
                .ok_or_else(|| Error::UnknownKey(component.key_id.clone()))?;
            let public = self
                .trusted_keys
                .get(&component.key_id)
                .ok_or_else(|| Error::UnknownKey(component.key_id.clone()))?;
            let signature = provider.sign(secret, &transcript)?;
            if signature.len() != provider.descriptor().algorithm.output_len {
                return Err(Error::ProviderContract(
                    "invalid signature output length".into(),
                ));
            }
            // Self-verification catches corrupted or inconsistent imported secret material.
            provider.verify(public.as_bytes(), &transcript, &signature)?;
            component.signature = signature;
        }
        envelope.validate()?;
        Ok(envelope)
    }
    pub fn verify(
        &mut self,
        message: &[u8],
        envelope: &SignatureEnvelope,
        expected_context: &str,
    ) -> Result<()> {
        let result = self.verify_inner(message, envelope, expected_context);
        self.audit.record(
            self.policy.revision,
            "verify",
            &envelope.profile,
            result.as_ref().err(),
        );
        result
    }
    fn verify_inner(
        &self,
        message: &[u8],
        envelope: &SignatureEnvelope,
        expected_context: &str,
    ) -> Result<()> {
        envelope.validate()?;
        validate_id(expected_context)?;
        if envelope.context != expected_context {
            return Err(Error::VerificationFailed);
        }
        if !self
            .policy
            .accepted_signature_profiles
            .contains(&envelope.profile)
        {
            return Err(Error::PolicyRejected(
                "signature profile is not accepted".into(),
            ));
        }
        let profile = self.policy.signature_profile(&envelope.profile)?;
        if profile.mode != envelope.mode || profile.algorithms.len() != envelope.components.len() {
            return Err(Error::VerificationFailed);
        }
        let transcript = signature_transcript(envelope, message)?;
        for (algorithm, component) in profile.algorithms.iter().zip(&envelope.components) {
            if algorithm != &component.algorithm {
                return Err(Error::VerificationFailed);
            }
            let provider = self.signature_provider(algorithm, false)?;
            let public = self
                .trusted_keys
                .get(&component.key_id)
                .ok_or_else(|| Error::UnknownKey(component.key_id.clone()))?;
            if public.algorithm() != algorithm
                || component.signature.len() != provider.descriptor().algorithm.output_len
            {
                return Err(Error::VerificationFailed);
            }
            provider.verify(public.as_bytes(), &transcript, &component.signature)?;
        }
        Ok(())
    }
    pub fn encapsulate(&mut self, recipient_key_id: &str) -> Result<Encapsulation> {
        let profile = self
            .policy
            .default_kem_profile
            .clone()
            .ok_or_else(|| Error::PolicyRejected("KEM capability is not configured".into()))?;
        self.encapsulate_with_profile(recipient_key_id, &profile)
    }
    pub fn encapsulate_with_profile(
        &mut self,
        recipient_key_id: &str,
        profile: &str,
    ) -> Result<Encapsulation> {
        let result = self.encapsulate_inner(recipient_key_id, profile);
        self.audit.record(
            self.policy.revision,
            "encapsulate",
            profile,
            result.as_ref().err(),
        );
        result
    }
    fn encapsulate_inner(&self, recipient_key_id: &str, profile_id: &str) -> Result<Encapsulation> {
        let profile = self.policy.kem_profile(profile_id)?;
        let provider = self.kem_provider(&profile.algorithm, true)?;
        let public = self
            .trusted_keys
            .get(recipient_key_id)
            .ok_or_else(|| Error::UnknownKey(recipient_key_id.into()))?;
        if public.algorithm() != profile.algorithm {
            return Err(Error::InvalidKey);
        }
        let raw = provider.encapsulate(public.as_bytes())?;
        let descriptor = &provider.descriptor().algorithm;
        if raw.ciphertext.len() != descriptor.output_len
            || raw.shared_secret.expose_secret().len() != descriptor.shared_secret_len
        {
            return Err(Error::ProviderContract("invalid KEM output length".into()));
        }
        let envelope = KemEnvelope {
            format: "bpqa-kem".into(),
            version: FORMAT_VERSION,
            profile: profile.id.clone(),
            algorithm: profile.algorithm.clone(),
            recipient_key_id: recipient_key_id.into(),
            ciphertext: raw.ciphertext,
        };
        envelope.validate()?;
        Ok(Encapsulation {
            envelope,
            shared_secret: raw.shared_secret,
        })
    }
    pub fn decapsulate(&mut self, envelope: &KemEnvelope) -> Result<SecretBytes> {
        let result = self.decapsulate_inner(envelope);
        self.audit.record(
            self.policy.revision,
            "decapsulate",
            &envelope.profile,
            result.as_ref().err(),
        );
        result
    }
    fn decapsulate_inner(&self, envelope: &KemEnvelope) -> Result<SecretBytes> {
        envelope.validate()?;
        if !self
            .policy
            .accepted_kem_profiles
            .contains(&envelope.profile)
        {
            return Err(Error::PolicyRejected("KEM profile is not accepted".into()));
        }
        let profile = self.policy.kem_profile(&envelope.profile)?;
        if profile.algorithm != envelope.algorithm {
            return Err(Error::InvalidInput("KEM profile mismatch".into()));
        }
        let provider = self.kem_provider(&envelope.algorithm, false)?;
        let descriptor = &provider.descriptor().algorithm;
        if envelope.ciphertext.len() != descriptor.output_len {
            return Err(Error::InvalidInput("invalid KEM ciphertext length".into()));
        }
        let public = self
            .trusted_keys
            .get(&envelope.recipient_key_id)
            .ok_or_else(|| Error::UnknownKey(envelope.recipient_key_id.clone()))?;
        if public.algorithm() != envelope.algorithm {
            return Err(Error::InvalidKey);
        }
        let secret = self
            .private_keys
            .get(&envelope.recipient_key_id)
            .ok_or_else(|| Error::UnknownKey(envelope.recipient_key_id.clone()))?;
        let shared = provider.decapsulate(secret, &envelope.ciphertext)?;
        if shared.expose_secret().len() != descriptor.shared_secret_len {
            return Err(Error::ProviderContract(
                "invalid shared-secret length".into(),
            ));
        }
        Ok(shared)
    }
}
