use crate::ModuleRegistry;
use bpqa_contracts::*;
use serde::{Deserialize, Serialize};
use std::{collections::BTreeSet, path::Path};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ModuleState {
    Active,
    ReadOnly,
    Disabled,
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ModuleRule {
    pub algorithm: String,
    pub provider: String,
    pub state: ModuleState,
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SignatureProfile {
    pub id: String,
    pub mode: SignatureMode,
    pub algorithms: Vec<String>,
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct KemProfile {
    pub id: String,
    pub algorithm: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Policy {
    pub version: u32,
    pub revision: u64,
    pub default_signature_profile: Option<String>,
    pub accepted_signature_profiles: Vec<String>,
    pub signature_profiles: Vec<SignatureProfile>,
    pub default_kem_profile: Option<String>,
    pub accepted_kem_profiles: Vec<String>,
    pub kem_profiles: Vec<KemProfile>,
    pub modules: Vec<ModuleRule>,
}
fn unique<'a>(items: impl IntoIterator<Item = &'a str>) -> Result<()> {
    let mut seen = BTreeSet::new();
    for item in items {
        validate_id(item)?;
        if !seen.insert(item) {
            return Err(Error::InvalidPolicy("duplicate identifier".into()));
        }
    }
    Ok(())
}
impl Policy {
    pub fn from_json(bytes: &[u8]) -> Result<Self> {
        parse_json(bytes)
    }
    pub fn load(path: impl AsRef<Path>) -> Result<Self> {
        let bytes = read_limited(path.as_ref(), MAX_JSON_BYTES)?;
        Self::from_json(&bytes)
    }
    pub fn to_json(&self) -> Result<Vec<u8>> {
        encode_json(self)
    }
    pub fn signature_profile(&self, id: &str) -> Result<&SignatureProfile> {
        self.signature_profiles
            .iter()
            .find(|p| p.id == id)
            .ok_or_else(|| Error::UnknownProfile(id.into()))
    }
    pub fn kem_profile(&self, id: &str) -> Result<&KemProfile> {
        self.kem_profiles
            .iter()
            .find(|p| p.id == id)
            .ok_or_else(|| Error::UnknownProfile(id.into()))
    }
    pub fn module(&self, algorithm: &str) -> Result<&ModuleRule> {
        self.modules
            .iter()
            .find(|r| r.algorithm == algorithm)
            .ok_or_else(|| {
                Error::PolicyRejected(format!("algorithm is not authorized: {algorithm}"))
            })
    }
    pub fn authorize(&self, algorithm: &str, creation: bool) -> Result<&ModuleRule> {
        let rule = self.module(algorithm)?;
        match rule.state {
            ModuleState::Active => Ok(rule),
            ModuleState::ReadOnly if !creation => Ok(rule),
            _ => Err(Error::PolicyRejected(format!(
                "algorithm state rejects operation: {algorithm}"
            ))),
        }
    }
    pub fn validate(&self, registry: &ModuleRegistry) -> Result<()> {
        check_version(self.version)?;
        if self.revision == 0 {
            return Err(Error::InvalidPolicy("revision must be positive".into()));
        }
        for n in [
            self.modules.len(),
            self.signature_profiles.len(),
            self.kem_profiles.len(),
            self.accepted_signature_profiles.len(),
            self.accepted_kem_profiles.len(),
        ] {
            if n > 32 {
                return Err(Error::InvalidPolicy("list exceeds 32 entries".into()));
            }
        }
        if self.modules.is_empty() {
            return Err(Error::InvalidPolicy(
                "at least one module is required".into(),
            ));
        }
        unique(self.modules.iter().map(|m| m.algorithm.as_str()))?;
        unique(self.modules.iter().map(|m| m.provider.as_str()))?;
        unique(
            self.signature_profiles
                .iter()
                .map(|p| p.id.as_str())
                .chain(self.kem_profiles.iter().map(|p| p.id.as_str())),
        )?;
        unique(self.accepted_signature_profiles.iter().map(String::as_str))?;
        unique(self.accepted_kem_profiles.iter().map(String::as_str))?;
        for module in &self.modules {
            let descriptor = registry.descriptor(&module.provider)?;
            if descriptor.algorithm.id != module.algorithm {
                return Err(Error::InvalidPolicy("provider/algorithm mismatch".into()));
            }
        }
        for profile in &self.signature_profiles {
            unique(profile.algorithms.iter().map(String::as_str))?;
            let count = match profile.mode {
                SignatureMode::Single => 1,
                SignatureMode::DualRequired => 2,
            };
            if profile.algorithms.len() != count {
                return Err(Error::InvalidPolicy(
                    "signature profile component count".into(),
                ));
            }
            for algorithm in &profile.algorithms {
                let rule = self.module(algorithm)?;
                if registry.descriptor(&rule.provider)?.algorithm.capability
                    != Capability::Signature
                {
                    return Err(Error::InvalidPolicy(
                        "signature profile contains a KEM".into(),
                    ));
                }
            }
            if profile.mode == SignatureMode::DualRequired {
                let families: Vec<_> = profile
                    .algorithms
                    .iter()
                    .map(|a| registry.algorithm(a).map(|d| d.family))
                    .collect::<Result<_>>()?;
                if families != [Family::Classical, Family::Pqc] {
                    return Err(Error::InvalidPolicy(
                        "dual_required needs classical then PQC".into(),
                    ));
                }
            }
        }
        for profile in &self.kem_profiles {
            let rule = self.module(&profile.algorithm)?;
            if registry.descriptor(&rule.provider)?.algorithm.capability != Capability::Kem {
                return Err(Error::InvalidPolicy(
                    "KEM profile contains a signature".into(),
                ));
            }
        }
        for id in &self.accepted_signature_profiles {
            self.signature_profile(id)?;
        }
        for id in &self.accepted_kem_profiles {
            self.kem_profile(id)?;
        }
        match &self.default_signature_profile {
            Some(id) => {
                if !self.accepted_signature_profiles.contains(id) {
                    return Err(Error::InvalidPolicy(
                        "default signature profile must be accepted".into(),
                    ));
                }
                for algorithm in &self.signature_profile(id)?.algorithms {
                    self.authorize(algorithm, true)?;
                }
            }
            None if !self.signature_profiles.is_empty()
                || !self.accepted_signature_profiles.is_empty() =>
            {
                return Err(Error::InvalidPolicy(
                    "unconfigured signature capability must have empty profile lists".into(),
                ));
            }
            None => {}
        }
        match &self.default_kem_profile {
            Some(id) => {
                if !self.accepted_kem_profiles.contains(id) {
                    return Err(Error::InvalidPolicy(
                        "default KEM profile must be accepted".into(),
                    ));
                }
                self.authorize(&self.kem_profile(id)?.algorithm, true)?;
            }
            None if !self.kem_profiles.is_empty() || !self.accepted_kem_profiles.is_empty() => {
                return Err(Error::InvalidPolicy(
                    "unconfigured KEM capability must have empty profile lists".into(),
                ));
            }
            None => {}
        }
        Ok(())
    }
}
pub fn read_limited(path: &Path, limit: usize) -> Result<Vec<u8>> {
    use std::io::Read;
    let file = std::fs::File::open(path)?;
    let mut bytes = Vec::new();
    file.take(limit as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err(Error::InvalidInput("file exceeds size limit".into()));
    }
    Ok(bytes)
}
