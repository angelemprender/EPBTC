use std::{
    fs,
    path::PathBuf,
    process::Command,
    sync::atomic::{AtomicU64, Ordering},
};
static NEXT: AtomicU64 = AtomicU64::new(0);
struct TempDir(PathBuf);
impl TempDir {
    fn new() -> Self {
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "bpqa-cli-{}-{stamp}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}
impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..")
}
fn cli() -> Command {
    let mut command = Command::new(env!("CARGO_BIN_EXE_bpqa"));
    command.current_dir(root());
    command
}
#[test]
fn modules_command_lists_only_real_capabilities() {
    let output = cli().arg("modules").output().unwrap();
    assert!(output.status.success());
    let value: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(value.as_array().unwrap().len(), 5);
    assert!(value
        .as_array()
        .unwrap()
        .iter()
        .all(|v| v["api_version"] == 1));
}
#[test]
fn invalid_policy_has_nonzero_exit_status() {
    let temp = TempDir::new();
    let path = temp.0.join("bad-policy.json");
    let mut policy: serde_json::Value = serde_json::from_str(bpqa_cli::DEFAULT_POLICY).unwrap();
    policy["version"] = 99.into();
    fs::write(&path, serde_json::to_vec(&policy).unwrap()).unwrap();
    let output = cli().args(["policy", "--path"]).arg(path).output().unwrap();
    assert!(!output.status.success());
    assert!(String::from_utf8_lossy(&output.stderr).contains("unsupported_version"));
}
#[test]
fn trusted_vector_verifies_and_cli_rejects_altered_payload() {
    use bpqa_contracts::*;
    let vector: serde_json::Value =
        serde_json::from_slice(include_bytes!("../../../tests/vectors/ed25519-v1.json")).unwrap();
    #[derive(serde::Deserialize)]
    struct Message {
        #[serde(with = "bpqa_contracts::base64_bytes")]
        message: Vec<u8>,
    }
    let message: Message = serde_json::from_value(vector.clone()).unwrap();
    let temp = TempDir::new();
    let payload = temp.0.join("payload.bin");
    let envelope = temp.0.join("signature.json");
    let key = temp.0.join("public.json");
    fs::write(&payload, &message.message).unwrap();
    fs::write(&envelope, serde_json::to_vec(&vector["envelope"]).unwrap()).unwrap();
    fs::write(&key, serde_json::to_vec(&vector["public_key"]).unwrap()).unwrap();
    PublicKey::from_json(&fs::read(&key).unwrap()).unwrap();
    let invoke = || {
        cli()
            .arg("verify")
            .arg("--payload")
            .arg(&payload)
            .arg("--envelope")
            .arg(&envelope)
            .arg("--trust-key")
            .arg(&key)
            .args(["--context", "bpqa.interop/v1"])
            .output()
            .unwrap()
    };
    assert!(invoke().status.success());
    fs::write(&payload, b"changed").unwrap();
    let output = invoke();
    assert!(!output.status.success());
    assert!(String::from_utf8_lossy(&output.stderr).contains("verification_failed"));
}
