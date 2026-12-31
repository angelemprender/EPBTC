use bpqa_contracts::*;
use std::{collections::BTreeMap, sync::Arc};

#[derive(Default)]
pub struct ModuleRegistry {
    signatures: BTreeMap<String, Arc<dyn SignatureProvider>>,
    kems: BTreeMap<String, Arc<dyn KemProvider>>,
    descriptors: BTreeMap<String, ModuleDescriptor>,
    algorithms: BTreeMap<String, AlgorithmDescriptor>,
}
impl ModuleRegistry {
    pub fn new() -> Self {
        Self::default()
    }
    fn check_new(&self, descriptor: &ModuleDescriptor, capability: Capability) -> Result<()> {
        descriptor.validate(capability)?;
        if self.descriptors.contains_key(&descriptor.provider_id) {
            return Err(Error::DuplicateProvider(descriptor.provider_id.clone()));
        }
        if let Some(existing) = self.algorithms.get(&descriptor.algorithm.id) {
            if existing != &descriptor.algorithm {
                return Err(Error::ProviderContract(
                    "algorithm ID redefined with incompatible contract".into(),
                ));
            }
        }
        Ok(())
    }
    pub fn register_signature(&mut self, provider: Arc<dyn SignatureProvider>) -> Result<()> {
        let descriptor = provider.descriptor().clone();
        self.check_new(&descriptor, Capability::Signature)?;
        self.algorithms.insert(
            descriptor.algorithm.id.clone(),
            descriptor.algorithm.clone(),
        );
        self.signatures
            .insert(descriptor.provider_id.clone(), provider);
        self.descriptors
            .insert(descriptor.provider_id.clone(), descriptor);
        Ok(())
    }
    pub fn register_kem(&mut self, provider: Arc<dyn KemProvider>) -> Result<()> {
        let descriptor = provider.descriptor().clone();
        self.check_new(&descriptor, Capability::Kem)?;
        self.algorithms.insert(
            descriptor.algorithm.id.clone(),
            descriptor.algorithm.clone(),
        );
        self.kems.insert(descriptor.provider_id.clone(), provider);
        self.descriptors
            .insert(descriptor.provider_id.clone(), descriptor);
        Ok(())
    }
    pub fn descriptor(&self, id: &str) -> Result<&ModuleDescriptor> {
        self.descriptors
            .get(id)
            .ok_or_else(|| Error::MissingProvider(id.into()))
    }
    pub fn algorithm(&self, id: &str) -> Result<&AlgorithmDescriptor> {
        self.algorithms
            .get(id)
            .ok_or_else(|| Error::ProviderContract("algorithm not installed".into()))
    }
    pub fn signature(&self, id: &str) -> Result<Arc<dyn SignatureProvider>> {
        let provider = self
            .signatures
            .get(id)
            .ok_or_else(|| Error::MissingProvider(id.into()))?;
        if provider.descriptor() != self.descriptor(id)? {
            return Err(Error::ProviderContract(
                "provider descriptor changed after registration".into(),
            ));
        }
        Ok(provider.clone())
    }
    pub fn kem(&self, id: &str) -> Result<Arc<dyn KemProvider>> {
        let provider = self
            .kems
            .get(id)
            .ok_or_else(|| Error::MissingProvider(id.into()))?;
        if provider.descriptor() != self.descriptor(id)? {
            return Err(Error::ProviderContract(
                "provider descriptor changed after registration".into(),
            ));
        }
        Ok(provider.clone())
    }
    pub fn list(&self) -> Vec<ModuleDescriptor> {
        self.descriptors.values().cloned().collect()
    }
}
