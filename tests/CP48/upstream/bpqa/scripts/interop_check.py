#!/usr/bin/env python3
"""Independent BPQA/1 framing checks. Test credentials only; no production key storage."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

PROFILES = {
    "sig.ed25519.v1": ("single", ["ed25519"]),
    "sig.dual.ed25519.ml-dsa-65.v1": ("dual_required", ["ed25519", "ml-dsa-65"]),
    "sig.ml-dsa-65.v1": ("single", ["ml-dsa-65"]),
    "sig.slh-dsa-shake-128f.v1": ("single", ["slh-dsa-shake-128f"]),
}
OID = {
    "ed25519": bytes.fromhex("2b6570"),
    "ml-dsa-65": bytes.fromhex("608648016503040312"),
    "slh-dsa-shake-128f": bytes.fromhex("60864801650304031b"),
}
def require(condition, message):
    if not condition:
        raise ValueError(message)
def b64(data):
    return base64.b64encode(data).decode("ascii")
def unb64(text):
    value = base64.b64decode(text, validate=True)
    require(b64(value) == text, "noncanonical base64")
    return value
def frame(data):
    return struct.pack(">I", len(data)) + data
def fingerprint(algorithm, public):
    return "sha256:" + hashlib.sha256(
        b"BPQA-KEY-ID-V1\0" + frame(algorithm.encode()) + frame(public)
    ).hexdigest()
def transcript(envelope, message):
    require(envelope["format"] == "bpqa-signature", "wrong format")
    require(envelope["version"] == 1, "wrong version")
    mode, algorithms = PROFILES[envelope["profile"]]
    require(mode == envelope["mode"], "mode mismatch")
    require([c["algorithm"] for c in envelope["components"]] == algorithms, "component mismatch")
    result = b"BPQA-SIGNATURE-V1\0" + struct.pack(">I", 1)
    result += frame(envelope["profile"].encode())
    result += bytes([1 if mode == "single" else 2])
    result += frame(envelope["context"].encode())
    result += struct.pack(">I", len(envelope["components"]))
    for component in envelope["components"]:
        result += frame(component["algorithm"].encode()) + frame(component["key_id"].encode())
    return result + struct.pack(">Q", len(message)) + message
def public_document(algorithm, raw):
    return {"format": "bpqa-public-key", "version": 1, "algorithm": algorithm,
            "key_id": fingerprint(algorithm, raw), "public_key": b64(raw)}
def envelope_for(profile, context, key):
    mode, algorithms = PROFILES[profile]
    require(algorithms == [key["algorithm"]], "single profile expected")
    return {"format": "bpqa-signature", "version": 1, "profile": profile, "mode": mode,
            "context": context, "components": [{"algorithm": key["algorithm"],
            "key_id": key["key_id"], "signature": ""}]}
def run(command, expected_success=True):
    result = subprocess.run([str(x) for x in command], capture_output=True, text=True, timeout=60)
    require((result.returncode == 0) == expected_success,
            f"unexpected command status: {command[0]}: {result.stderr.strip()}")
    return result.stdout
def rust_verify(binary, root, work, message, envelope, key, success=True):
    payload = work / "payload.bin"
    signature = work / "signature.json"
    public = work / "public.json"
    payload.write_bytes(message)
    signature.write_text(json.dumps(envelope))
    public.write_text(json.dumps(key))
    return run([binary, "verify", "--payload", payload, "--envelope", signature,
                "--trust-key", public, "--context", envelope["context"],
                "--policy", root / "policy/default.json"], success)
def der(tag, value):
    n = len(value)
    if n < 128:
        length = bytes([n])
    else:
        size = (n.bit_length() + 7) // 8
        length = bytes([128 + size]) + n.to_bytes(size, "big")
    return bytes([tag]) + length + value
def spki(algorithm, public):
    return der(0x30, der(0x30, der(0x06, OID[algorithm])) + der(0x03, b"\0" + public))
def read_tlv(data, offset=0):
    tag = data[offset]
    n = data[offset + 1]
    start = offset + 2
    if n & 128:
        count = n & 127
        require(count > 0 and count <= 4, "invalid DER length")
        n = int.from_bytes(data[start:start+count], "big")
        start += count
    end = start + n
    require(end <= len(data), "truncated DER")
    return tag, data[start:end], end
def public_from_spki(encoded):
    tag, sequence, end = read_tlv(encoded)
    require(tag == 0x30 and end == len(encoded), "invalid SPKI")
    tag, _, position = read_tlv(sequence)
    require(tag == 0x30, "invalid AlgorithmIdentifier")
    tag, bit_string, position = read_tlv(sequence, position)
    require(tag == 0x03 and position == len(sequence) and bit_string[0] == 0, "invalid BIT STRING")
    return bit_string[1:]
def openssl_verify(work, algorithm, public, message, signature, success=True):
    public_path = work / "public.der"
    message_path = work / "transcript.bin"
    signature_path = work / "raw.signature"
    public_path.write_bytes(spki(algorithm, public))
    message_path.write_bytes(message)
    signature_path.write_bytes(signature)
    run(["openssl", "pkeyutl", "-verify", "-pubin", "-keyform", "DER", "-inkey", public_path,
         "-rawin", "-in", message_path, "-sigfile", signature_path], success)
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default="target/debug/bpqa", type=Path)
    parser.add_argument("--demo-dir", type=Path)
    parser.add_argument("--openssl", action="store_true",
                        help="Require OpenSSL 3.5+ and check ML-DSA and SLH-DSA in both directions")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    binary = args.binary.resolve()
    vector = json.loads((root / "tests/vectors/ed25519-v1.json").read_text())
    message = unb64(vector["message"])
    key, envelope = vector["public_key"], vector["envelope"]
    public = unb64(key["public_key"])
    require(fingerprint("ed25519", public) == key["key_id"], "fingerprint mismatch")
    require(envelope["context"] == "bpqa.interop/v1", "wrong vector domain")
    encoded = transcript(envelope, message)
    require(encoded.hex() == vector["transcript_hex"], "transcript mismatch")
    Ed25519PublicKey.from_public_bytes(public).verify(unb64(envelope["components"][0]["signature"]), encoded)
    checks = ["rust_to_python_ed25519"]
    with tempfile.TemporaryDirectory(prefix="bpqa-interop-") as directory:
        work = Path(directory)
        private = Ed25519PrivateKey.from_private_bytes(bytes(range(32, 64)))  # PUBLIC TEST SEED
        raw_public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        python_key = public_document("ed25519", raw_public)
        python_envelope = envelope_for("sig.ed25519.v1", "bpqa.interop/v1", python_key)
        python_envelope["components"][0]["signature"] = b64(private.sign(transcript(python_envelope, message)))
        rust_verify(binary, root, work, message, python_envelope, python_key)
        checks.append("python_to_rust_ed25519")
        rust_verify(binary, root, work, message + b"changed", python_envelope, python_key, False)
        checks.append("rust_cli_rejects_altered_python_payload")
        if args.openssl:
            require(args.demo_dir is not None, "--openssl requires --demo-dir")
            demo = args.demo_dir.resolve()
            trusted = {k["key_id"]: k for k in json.loads((demo / "trusted-public-keys.json").read_text())}
            for filename, payload in [
                ("document.classical.signature.json", "document.bin"),
                ("document.dual.signature.json", "document.bin"),
                ("document.slh.signature.json", "document.bin"),
                ("software-update.signature.json", "software-update.bin"),
            ]:
                received = json.loads((demo / filename).read_text())
                data = (demo / payload).read_bytes()
                signed = transcript(received, data)
                for component in received["components"]:
                    signer = trusted[component["key_id"]]
                    raw = unb64(signer["public_key"])
                    require(fingerprint(component["algorithm"], raw) == component["key_id"], "untrusted fingerprint")
                    openssl_verify(work, component["algorithm"], raw, signed, unb64(component["signature"]))
                    checks.append("rust_to_openssl_" + component["algorithm"] + "_" + received["profile"])
            for algorithm, openssl_name, profile in [
                ("ml-dsa-65", "ML-DSA-65", "sig.ml-dsa-65.v1"),
                ("slh-dsa-shake-128f", "SLH-DSA-SHAKE-128f", "sig.slh-dsa-shake-128f.v1"),
            ]:
                private_path = work / "ephemeral.private.pem"
                public_path = work / "openssl.public.der"
                run(["openssl", "genpkey", "-algorithm", openssl_name, "-out", private_path])
                private_path.chmod(0o600)
                run(["openssl", "pkey", "-in", private_path, "-pubout", "-outform", "DER", "-out", public_path])
                openssl_key = public_document(algorithm, public_from_spki(public_path.read_bytes()))
                openssl_envelope = envelope_for(profile, "bpqa.interop/v1", openssl_key)
                signed = transcript(openssl_envelope, message)
                message_path, signature_path = work / "to-sign.bin", work / "openssl.signature"
                message_path.write_bytes(signed)
                run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", private_path,
                     "-in", message_path, "-out", signature_path])
                openssl_envelope["components"][0]["signature"] = b64(signature_path.read_bytes())
                rust_verify(binary, root, work, message, openssl_envelope, openssl_key)
                checks.append("openssl_to_rust_" + algorithm)
    print(json.dumps({"status": "passed", "checks": checks, "count": len(checks)}, indent=2))
if __name__ == "__main__":
    main()
