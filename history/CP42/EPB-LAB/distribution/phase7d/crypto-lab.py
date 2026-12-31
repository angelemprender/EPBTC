#!/usr/bin/env python3
"""CP38 provider measurements; no mining, RPC, network or production keys."""
import argparse, importlib.metadata, json, pathlib, platform, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def inventory():
    out={}
    for name in ("liboqs-python","qiskit","qiskit-aer","qdk","qsharp","qualtran"):
        try:out[name]={"version":importlib.metadata.version(name),"status":"INSTALLED_NOT_EXECUTED"}
        except importlib.metadata.PackageNotFoundError:out[name]={"status":"NOT_INSTALLED"}
    return out
def optional_oqs(rows):
    # Direct optional liboqs verifier on public test fixtures. No binding auto-installer.
    import ctypes as C, ctypes.util
    libname=C.util.find_library("oqs")
    if not libname:raise RuntimeError("liboqs shared library not found; no download attempted")
    lib=C.CDLL(libname)
    lib.OQS_version.restype=C.c_char_p
    lib.OQS_SIG_alg_is_enabled.argtypes=[C.c_char_p];lib.OQS_SIG_alg_is_enabled.restype=C.c_int
    lib.OQS_SIG_new.argtypes=[C.c_char_p];lib.OQS_SIG_new.restype=C.c_void_p
    lib.OQS_SIG_free.argtypes=[C.c_void_p];lib.OQS_SIG_free.restype=None
    lib.OQS_SIG_verify.argtypes=[C.c_void_p,C.c_char_p,C.c_size_t,C.c_char_p,C.c_size_t,C.c_char_p]
    lib.OQS_SIG_verify.restype=C.c_int
    names={"ML-DSA-65":"ML-DSA-65","ML-DSA-87":"ML-DSA-87","SLH-DSA-SHAKE-128f":"SLH_DSA_PURE_SHAKE_128F"}
    results=[]
    for row in rows:
        alg=row['algorithm']
        if alg not in names:continue
        method=names[alg].encode()
        if not lib.OQS_SIG_alg_is_enabled(method):
            results.append({"algorithm":alg,"status":"NOT_SUPPORTED_BY_INSTALLED_LIBOQS"})
            continue
        f=row["public_fixture"];p,m,s=(bytes.fromhex(f[k]) for k in ("public_key_hex","message_hex","signature_hex"))
        verifier=lib.OQS_SIG_new(method)
        if not verifier:raise RuntimeError("independent verifier initialization failed")
        try:
            valid=lib.OQS_SIG_verify(verifier,m,len(m),s,len(s),p)==0
            bad=m+b"!"
            reject=lib.OQS_SIG_verify(verifier,bad,len(bad),s,len(s),p)!=0
        finally:lib.OQS_SIG_free(verifier)
        results.append({"algorithm":alg,"status":"PASS" if valid and reject else "FAIL",
                        "provider_signature_verified":valid,"changed_message_rejected":reject})
    return {"version":lib.OQS_version().decode(),"scope":"one directional public fixture interoperability, not full ACVP conformance","results":results}
def main():
    p=argparse.ArgumentParser();p.add_argument('--samples',type=int,default=20)
    p.add_argument('--oqs-installed',action='store_true',help='Only when independently installed native liboqs is available.')
    a=p.parse_args();result={"status":"FAIL","scope":"CP38 experimental local provider measurements",
        "environment":{"architecture":platform.machine(),"os":platform.system(),"kernel":platform.release(),
                       "python":platform.python_version(),"tool_inventory":inventory()},
        "external_oqs":{"status":"NOT_RUN"},"quantum_horizon":{"5_years":"UNDETERMINED","10_years":"UNDETERMINED","reason":"No independently validated forecast tied to the implementation."}}
    try:
        proc=subprocess.run([str(ROOT/'lab/bin/epb-crypto-benchmark-rehearsal'),str(a.samples)],capture_output=True,text=True,timeout=600,check=True)
        result["provider"]=json.loads(proc.stdout)
        if result["provider"]["status"]!="PASS":raise ValueError("provider result")
        if a.oqs_installed:
            result["external_oqs"]=optional_oqs(result["provider"]["signatures"])
        result["status"]="PASS" if not any(x["status"]=="FAIL" for x in result["external_oqs"].get("results",[])) else "FAIL"
    except Exception as e:result["error_type"]=type(e).__name__;result["error"]=str(e)[:180]
    print(json.dumps(result,indent=2))
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__":sys.exit(main())
