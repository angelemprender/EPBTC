//! A document application consumes the same chassis API as the updater example.
use bpqa_cli::{default_engine, prepare_signing_keys};
use bpqa_contracts::*;
fn main() -> Result<()> {
    let mut author = default_engine()?;
    let trusted_keys = prepare_signing_keys(&mut author)?;
    let document = b"Acuerdo de ejemplo: importe=100; moneda=USD";
    let signature = author.sign(document, "document.approval/v1")?;
    let wire = signature.to_json()?;
    let mut reviewer = default_engine()?;
    for key in trusted_keys {
        reviewer.trust_public_key(key)?;
    }
    reviewer.verify(
        document,
        &SignatureEnvelope::from_json(&wire)?,
        "document.approval/v1",
    )?;
    println!(
        "Document approved with {} required signature(s).",
        signature.components.len()
    );
    Ok(())
}
