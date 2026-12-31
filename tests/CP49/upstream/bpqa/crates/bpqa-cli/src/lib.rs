use bpqa_contracts::*;
use bpqa_core::{Bpqa, ModuleRegistry, Policy};
use bpqa_modules_classical::{DhKemProvider, Ed25519Provider};
use bpqa_modules_pqc::{MlDsaProvider, MlKemProvider, SlhDsaProvider};
use std::{fs::OpenOptions, io::Write, path::Path, sync::Arc};

pub const CLASSICAL_POLICY: &str = include_str!("../../../policy/classical.json");
pub const DEFAULT_POLICY: &str = include_str!("../../../policy/default.json");
pub const MIGRATED_POLICY: &str = include_str!("../../../policy/migrated.json");
pub const STRICT_POLICY: &str = include_str!("../../../policy/strict-pqc.json");

pub fn builtin_registry() -> Result<ModuleRegistry> {
    let mut registry = ModuleRegistry::new();
    registry.register_signature(Arc::new(Ed25519Provider::new()))?;
    registry.register_signature(Arc::new(MlDsaProvider::new()))?;
    registry.register_signature(Arc::new(SlhDsaProvider::new()))?;
    registry.register_kem(Arc::new(DhKemProvider::new()))?;
    registry.register_kem(Arc::new(MlKemProvider::new()))?;
    Ok(registry)
}
pub fn reference_engine(policy: Policy) -> Result<Bpqa> {
    Bpqa::new(policy, builtin_registry()?)
}
pub fn default_engine() -> Result<Bpqa> {
    reference_engine(Policy::from_json(DEFAULT_POLICY.as_bytes())?)
}
pub fn prepare_signing_keys(engine: &mut Bpqa) -> Result<Vec<PublicKey>> {
    let algorithms = engine
        .policy()
        .signature_profile(
            engine
                .policy()
                .default_signature_profile
                .as_deref()
                .ok_or_else(|| {
                    Error::PolicyRejected("signature capability is not configured".into())
                })?,
        )?
        .algorithms
        .clone();
    algorithms
        .iter()
        .map(|algorithm| engine.generate_key(algorithm))
        .collect()
}
pub fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    Ok(())
}
