use bpqa_contracts::{validate_id, Error};
use serde::Serialize;
use std::collections::VecDeque;

#[derive(Debug, Clone, Serialize)]
pub struct AuditEvent {
    pub sequence: u64,
    pub policy_revision: u64,
    pub action: String,
    pub profile: Option<String>,
    pub outcome: String,
}
/// Bounded diagnostic history; it is not a tamper-evident audit ledger.
#[derive(Default)]
pub struct AuditLog {
    events: VecDeque<AuditEvent>,
    sequence: u64,
}
impl AuditLog {
    pub fn record(&mut self, revision: u64, action: &str, profile: &str, error: Option<&Error>) {
        self.sequence = self.sequence.saturating_add(1);
        if self.events.len() == 1024 {
            self.events.pop_front();
        }
        self.events.push_back(AuditEvent {
            sequence: self.sequence,
            policy_revision: revision,
            action: action.into(),
            profile: validate_id(profile).ok().map(|_| profile.into()),
            outcome: error.map(Error::code).unwrap_or("ok").into(),
        });
    }
    pub fn events(&self) -> Vec<AuditEvent> {
        self.events.iter().cloned().collect()
    }
}
