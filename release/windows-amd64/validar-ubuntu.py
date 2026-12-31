#!/usr/bin/env python3
"""Read-only provisioning checks for the dedicated EPBTC Ubuntu WSL instance."""
import grp
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import stat
import subprocess
import sys

WARNING = "cloud-config failed schema validation! You may run 'sudo cloud-init schema --system' to check the details."
SCHEMA_ERRORS = {
    "users.0.groups: [] is not of type 'object'",
    "users.0.groups: [] is not of type 'string'",
    "users.0.groups: [] is too short",
}
MARKER = Path("/etc/epbtc-windows-provisioned")
TAG = "EPBTC-WINDOWS-CP51-v1"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(args, timeout=30):
    return subprocess.run(args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          timeout=timeout, env={**os.environ, "LC_ALL": "C"})


def classify(code, status, allow_legacy, schema=None):
    """Return clean/legacy or fail closed on unknown errors."""
    require(isinstance(status, dict), "Invalid cloud-init JSON status")
    require(status.get("status") == "done" and status.get("errors") == [],
            "cloud-init did not complete without critical errors")
    warnings = status.get("recoverable_errors")
    require(isinstance(warnings, dict), "Missing cloud-init recoverable error status")
    if code == 0:
        require(status.get("extended_status") == "done" and not any(warnings.values()),
                "Unexpected cloud-init status/warnings")
        return "clean"
    require(allow_legacy and code == 2 and status.get("extended_status") == "degraded done"
            and warnings == {"WARNING": [WARNING]} and status.get("detail") == "DataSourceWSL",
            "Unexpected or unapproved cloud-init warning")
    if schema is None:
        return "check-schema"
    schema_code, schema_text = schema
    # Only the exact R2 empty-list schema issue is recoverable. Never ignore
    # arbitrary exit codes, unknown invalid fields, or failed provisioning.
    lines = [line.strip() for line in schema_text.splitlines() if line.strip()]
    prefix = "Error: Cloud config schema errors: "
    matching = [line[len(prefix):] for line in lines if line.startswith(prefix)]
    require(schema_code in (1, 2) and len(matching) == 1 and
            len(matching[0].split(", ")) == 3 and
            set(matching[0].split(", ")) == SCHEMA_ERRORS,
            "R2 schema issue differs from the observed empty groups list")
    for line in lines:
        require(line.startswith(prefix) or line == "Error: Invalid schema: user-data" or
                line == "Invalid user-data /var/lib/cloud/instances/iid-datasource-wsl/cloud-config.txt",
                "Unexpected additional cloud-init schema diagnostic")
    return "legacy"


def verify_sudo_denial(code, stdout, stderr):
    """Require an explicit, exclusive denial from the trusted sudo binary.

    The observed WSL/Ubuntu setup returned 0 even though sudo printed
    an explicit denial. Some builds report 1. Neither code alone is
    sufficient: an allowed, unknown or mixed policy result must fail.
    """
    lines = [line.strip() for line in (stdout + "\n" + stderr).splitlines()
             if line.strip()]
    require(code in (0, 1) and len(lines) == 1 and
            re.fullmatch(r"User epbtc is not allowed to run sudo on [^\s]+\.", lines[0]),
            "Could not verify absence of sudo permissions for EPBTC user "
            "(sudo exit: %s; expected an explicit denial)" % code)


def verify_identity():
    require(os.geteuid() == 0, "Expected root for read-only provisioning checks")
    release = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            release[key] = value.strip('"')
    arch = run(["/usr/bin/dpkg", "--print-architecture"])
    require(release.get("ID") == "ubuntu" and release.get("VERSION_ID") == "24.04"
            and arch.returncode == 0 and arch.stdout.strip() == "amd64",
            "Expected Ubuntu 24.04 AMD64")
    st = MARKER.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and st.st_mode & 0o022 == 0
            and MARKER.read_text().strip() == TAG,
            "Unexpected dedicated instance marker")
    user = pwd.getpwnam("epbtc")
    require(user.pw_uid >= 1000 and user.pw_dir == "/home/epbtc" and
            user.pw_shell == "/bin/bash", "Unexpected dedicated user")
    home = Path(user.pw_dir).lstat()
    require(stat.S_ISDIR(home.st_mode) and home.st_uid == user.pw_uid,
            "Unexpected owner or location for EPBTC home")
    require(grp.getgrgid(user.pw_gid).gr_name == "epbtc" and
            set(os.getgrouplist("epbtc", user.pw_gid)) == {user.pw_gid},
            "Unexpected group membership for EPBTC user")
    password = run(["/usr/bin/passwd", "-S", "epbtc"])
    fields = password.stdout.split()
    require(password.returncode == 0 and len(fields) >= 2 and
            fields[:2] == ["epbtc", "L"], "EPBTC password is not locked")
    sudo = shutil.which("sudo")
    if sudo:
        result = run([sudo, "-n", "-l", "-U", "epbtc"])
        verify_sudo_denial(result.returncode, result.stdout, result.stderr)
        print("PASS: sudo explicitly denies user epbtc (exit: %s)" %
              result.returncode, flush=True)


def main():
    require(len(sys.argv) == 3 and sys.argv[1] in ("--fresh", "--resume") and
            sys.argv[2] in ("es", "en"), "Invalid validator arguments")
    es = sys.argv[2] == "es"
    result = run(["/usr/bin/cloud-init", "status", "--wait", "--format", "json"], 320)
    try:
        status = json.loads(result.stdout)
    except ValueError:
        raise RuntimeError("Unable to read cloud-init JSON status") from None
    print("cloud-init exit:", result.returncode, "| status:", status.get("status"),
          "| extended:", status.get("extended_status"), flush=True)
    disposition = classify(result.returncode, status, sys.argv[1] == "--resume")
    if disposition == "check-schema":
        schema = run(["/usr/bin/cloud-init", "schema", "--system"])
        disposition = classify(result.returncode, status, True,
                               (schema.returncode, schema.stdout + "\n" + schema.stderr))
    verify_identity()
    if disposition == "legacy":
        print("PASS: unica advertencia R2 (groups: []); identidad y permisos verificados. "
              "Se conserva la instancia existente." if es else
              "PASS: sole R2 warning (groups: []); identity and permissions verified. "
              "Existing instance preserved.")
    else:
        print("PASS: cloud-init sin advertencias; identidad y permisos verificados." if es else
              "PASS: clean cloud-init; identity and permissions verified.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        sys.exit(1)
