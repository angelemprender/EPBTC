use bpqa_cli::*;
use bpqa_contracts::*;
use bpqa_core::{read_limited, Policy};
use bpqa_modules_classical::Ed25519Provider;
use clap::{Parser, Subcommand};
use serde::Serialize;
use std::{path::PathBuf, sync::Arc, time::Instant};

#[derive(Parser)]
#[command(
    name = "bpqa",
    version,
    about = "Arquitectura Bifurcada Postcuántica — BPQA/1 reference tools"
)]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}
#[derive(Subcommand)]
enum Commands {
    /// List installed providers and their actual capabilities.
    Modules,
    /// Parse and validate a policy, including every provider binding.
    Policy {
        #[arg(long, default_value = "policy/default.json")]
        path: PathBuf,
    },
    /// Run migration, provider replacement, third-module and KEM demonstrations.
    Demo {
        #[arg(long)]
        output: Option<PathBuf>,
    },
    /// Verify a detached signature using public keys explicitly trusted by the caller.
    Verify {
        #[arg(long)]
        payload: PathBuf,
        #[arg(long)]
        envelope: PathBuf,
        #[arg(long = "trust-key", required = true)]
        trust_keys: Vec<PathBuf>,
        #[arg(long)]
        context: String,
        #[arg(long, default_value = "policy/default.json")]
        policy: PathBuf,
    },
    /// Generate a PUBLIC deterministic interoperability vector; never use its known seed for real keys.
    Vector {
        #[arg(long)]
        output: PathBuf,
    },
}
fn check(condition: bool, name: &'static str) -> Result<()> {
    if !condition {
        return Err(Error::CryptoFailure(name));
    }
    Ok(())
}
#[derive(Serialize)]
struct DemoReport {
    implementation: &'static str,
    specification: &'static str,
    signature_profiles: Vec<String>,
    legacy_signature_survives_migration: bool,
    dual_signature_requires_both_components: bool,
    provider_replacement_preserves_existing_signatures: bool,
    third_signature_module_works: bool,
    classical_kem_roundtrip: bool,
    pqc_kem_roundtrip: bool,
    tampered_message_rejected: bool,
    wrong_context_rejected: bool,
    strict_policy_rejects_legacy: bool,
    elapsed_ms: u128,
    audit: Vec<bpqa_core::audit::AuditEvent>,
}
fn demo(output: Option<PathBuf>) -> Result<()> {
    let start = Instant::now();
    let document = b"Documento de ejemplo: autorizacion de una operacion.\n";
    let firmware = b"Actualizacion de ejemplo: version=2; digest=example-only.\n";
    let document_context = "document.approval/v1";
    let update_context = "software.update/v1";
    let mut engine = reference_engine(Policy::from_json(CLASSICAL_POLICY.as_bytes())?)?;
    engine.generate_key("ed25519")?;
    engine.generate_key("ml-dsa-65")?;
    let classical_recipient = engine.generate_key("dhkem-x25519-hkdf-sha256")?;
    let classic_kem = engine.encapsulate(classical_recipient.key_id())?;
    let classic_shared = engine.decapsulate(&classic_kem.envelope)?;
    check(
        classic_kem.shared_secret.constant_time_eq(&classic_shared),
        "classical KEM mismatch",
    )?;
    let legacy = engine.sign(document, document_context)?;
    engine.verify(document, &legacy, document_context)?;

    engine.reload_policy(Policy::from_json(DEFAULT_POLICY.as_bytes())?)?;
    let dual = engine.sign(document, document_context)?;
    engine.verify(document, &dual, document_context)?;
    let mut incomplete = dual.clone();
    incomplete.components.pop();
    check(
        engine
            .verify(document, &incomplete, document_context)
            .is_err(),
        "incomplete dual signature accepted",
    )?;
    let tampered = engine
        .verify(b"Documento alterado", &dual, document_context)
        .is_err();
    check(tampered, "tampered message accepted")?;
    let wrong_context = engine.verify(document, &dual, update_context).is_err();
    check(wrong_context, "wrong context accepted")?;

    engine.reload_policy(Policy::from_json(MIGRATED_POLICY.as_bytes())?)?;
    let pqc = engine.sign(firmware, update_context)?;
    engine.verify(firmware, &pqc, update_context)?;
    engine.verify(document, &legacy, document_context)?;
    engine.verify(document, &dual, document_context)?;
    let legacy_kem = engine.decapsulate(&classic_kem.envelope)?;
    check(
        classic_kem.shared_secret.constant_time_eq(&legacy_kem),
        "legacy KEM continuity",
    )?;
    let recipient = engine.generate_key("ml-kem-768")?;
    let encapsulation = engine.encapsulate(recipient.key_id())?;
    let secret = engine.decapsulate(&encapsulation.envelope)?;
    check(
        encapsulation.shared_secret.constant_time_eq(&secret),
        "PQC KEM mismatch",
    )?;

    engine.generate_key("slh-dsa-shake-128f")?;
    let third =
        engine.sign_with_profile(document, document_context, "sig.slh-dsa-shake-128f.v1")?;
    engine.verify(document, &third, document_context)?;

    engine.install_signature_provider(Arc::new(Ed25519Provider::with_provider_id(
        "dalek.ed25519.replacement",
    )?))?;
    let mut replacement_policy = engine.policy().clone();
    replacement_policy.revision += 1;
    replacement_policy
        .modules
        .iter_mut()
        .find(|r| r.algorithm == "ed25519")
        .ok_or_else(|| Error::InvalidPolicy("missing ed25519 rule".into()))?
        .provider = "dalek.ed25519.replacement".into();
    engine.reload_policy(replacement_policy)?;
    engine.verify(document, &legacy, document_context)?;
    engine.verify(document, &dual, document_context)?;

    let public_keys = engine.public_keys();
    let mut strict = Policy::from_json(STRICT_POLICY.as_bytes())?;
    strict.revision = engine.policy().revision + 1;
    engine.reload_policy(strict)?;
    let strict_rejection = engine.verify(document, &legacy, document_context).is_err();
    check(strict_rejection, "strict policy accepted a legacy profile")?;
    engine.verify(firmware, &pqc, update_context)?;

    let report = DemoReport {
        implementation: env!("CARGO_PKG_VERSION"),
        specification: "BPQA/1",
        signature_profiles: vec![
            legacy.profile.clone(),
            dual.profile.clone(),
            pqc.profile.clone(),
            third.profile.clone(),
        ],
        legacy_signature_survives_migration: true,
        dual_signature_requires_both_components: true,
        provider_replacement_preserves_existing_signatures: true,
        third_signature_module_works: true,
        classical_kem_roundtrip: true,
        pqc_kem_roundtrip: true,
        tampered_message_rejected: tampered,
        wrong_context_rejected: wrong_context,
        strict_policy_rejects_legacy: strict_rejection,
        elapsed_ms: start.elapsed().as_millis(),
        audit: engine.audit_events(),
    };
    if let Some(dir) = output {
        std::fs::create_dir(&dir)?;
        write_new(&dir.join("document.bin"), document)?;
        write_new(&dir.join("software-update.bin"), firmware)?;
        write_new(
            &dir.join("document.classical.signature.json"),
            &legacy.to_json()?,
        )?;
        write_new(&dir.join("document.dual.signature.json"), &dual.to_json()?)?;
        write_new(&dir.join("document.slh.signature.json"), &third.to_json()?)?;
        write_new(&dir.join("software-update.signature.json"), &pqc.to_json()?)?;
        write_new(
            &dir.join("classical.kem.json"),
            &classic_kem.envelope.to_json()?,
        )?;
        write_new(
            &dir.join("pqc.kem.json"),
            &encapsulation.envelope.to_json()?,
        )?;
        write_new(
            &dir.join("trusted-public-keys.json"),
            &encode_json(&public_keys)?,
        )?;
        write_new(&dir.join("report.json"), &encode_json(&report)?)?;
    }
    println!(
        "{}",
        serde_json::to_string_pretty(&report).map_err(|_| Error::Serialization)?
    );
    Ok(())
}

#[derive(Serialize)]
struct InteropVector {
    description: &'static str,
    #[serde(with = "bpqa_contracts::base64_bytes")]
    message: Vec<u8>,
    public_key: PublicKey,
    envelope: SignatureEnvelope,
    transcript_hex: String,
}
fn vector(path: PathBuf) -> Result<()> {
    let provider = Ed25519Provider::new();
    // Public reproducible test seed, not a production credential.
    let secret = SecretBytes::new((0u8..32).collect())?;
    let public = provider.public_key(&secret)?;
    let mut engine = reference_engine(Policy::from_json(CLASSICAL_POLICY.as_bytes())?)?;
    let key = engine.import_keypair(
        "ed25519",
        RawKeyPair {
            public_key: public,
            secret_key: secret,
        },
    )?;
    let message = b"BPQA interoperable reference vector\n";
    let envelope = engine.sign(message, "bpqa.interop/v1")?;
    let input = signature_transcript(&envelope, message)?;
    let transcript_hex = input.iter().map(|b| format!("{b:02x}")).collect::<String>();
    let vector = InteropVector {
        description: "PUBLIC TEST VECTOR: seed bytes 00..1f; never use this key in production",
        message: message.to_vec(),
        public_key: key,
        envelope,
        transcript_hex,
    };
    write_new(&path, &encode_json(&vector)?)?;
    println!("Wrote public interoperability vector: {}", path.display());
    Ok(())
}
fn run() -> Result<()> {
    match Cli::parse().command {
        Commands::Modules => println!(
            "{}",
            serde_json::to_string_pretty(&builtin_registry()?.list())
                .map_err(|_| Error::Serialization)?
        ),
        Commands::Policy { path } => {
            let policy = Policy::load(path)?;
            policy.validate(&builtin_registry()?)?;
            println!(
                "Policy valid: revision={}, signatures={:?}, KEM={:?}",
                policy.revision, policy.default_signature_profile, policy.default_kem_profile
            );
        }
        Commands::Demo { output } => demo(output)?,
        Commands::Verify {
            payload,
            envelope,
            trust_keys,
            context,
            policy,
        } => {
            let message = read_limited(&payload, MAX_MESSAGE_BYTES)?;
            let signature =
                SignatureEnvelope::from_json(&read_limited(&envelope, MAX_JSON_BYTES)?)?;
            let mut engine = reference_engine(Policy::load(policy)?)?;
            for path in trust_keys {
                let bytes = read_limited(&path, MAX_JSON_BYTES)?;
                if bytes.iter().copied().find(|b| !b.is_ascii_whitespace()) == Some(b'[') {
                    let keys: Vec<PublicKey> = parse_json(&bytes)?;
                    for key in keys {
                        engine.trust_public_key(key)?;
                    }
                } else {
                    engine.trust_public_key(PublicKey::from_json(&bytes)?)?;
                }
            }
            engine.verify(&message, &signature, &context)?;
            println!(
                "Verified: profile={}, components={}",
                signature.profile,
                signature.components.len()
            );
        }
        Commands::Vector { output } => vector(output)?,
    }
    Ok(())
}
fn main() {
    if let Err(error) = run() {
        eprintln!("{}: {}", error.code(), error);
        std::process::exit(1);
    }
}
