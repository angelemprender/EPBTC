//! An update application consumes exactly the same chassis interface.
use bpqa_cli::{default_engine, prepare_signing_keys};
use bpqa_contracts::*;
fn main() -> Result<()> {
    let mut publisher = default_engine()?;
    let pinned_release_keys = prepare_signing_keys(&mut publisher)?;
    let update_manifest = b"product=example; version=2; artifact_sha256=example-only";
    let signature = publisher.sign(update_manifest, "software.update/v1")?;
    let mut updater = default_engine()?;
    for key in pinned_release_keys {
        updater.trust_public_key(key)?;
    }
    updater.verify(update_manifest, &signature, "software.update/v1")?;
    println!(
        "Update manifest verified with profile {}.",
        signature.profile
    );
    Ok(())
}
