import json, pathlib, textwrap, hashlib, gzip, base64, ast
ROOT=pathlib.Path('.')
old=json.loads((ROOT/'.cp45-pqc/evidence-final/7d-results.json').read_text())
fixtures=[{'algorithm': x['algorithm'],'public_fixture':x['public_fixture']} for x in old['crypto']['provider']['signatures'] if x['algorithm']!='Ed25519']
raw=json.dumps(fixtures,separators=(',',':')).encode()
data=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
fsha=hashlib.sha256(raw).hexdigest()
cells=[]
def md(t):
 cells.append({'cell_type':'markdown','metadata':{},'source':textwrap.dedent(t).strip().splitlines(keepends=True)})
def code(t):
 t=textwrap.dedent(t).strip()+'\n';ast.parse(t)
 cells.append({'cell_type':'code','metadata':{},'source':t.splitlines(keepends=True),'execution_count':None,'outputs':[]})
md("""# EPBTC / BPQA — laboratorio postcuántico en Google Colab (CP46)
**Objetivo:** completar pruebas criptográficas independientes a partir del CP44. CPU, sin minería, sin nodo, sin puertos, sin GPU y sin credenciales del fundador.
Ejecutar en un runtime gratuito CPU de Colab. La instalación es temporal; descarga el informe final antes de cerrar.
1. Instalar OQS con versiones fijas, compilación limitada a dos procesos y algoritmos pertinentes.
2. Confirmar firmas públicas sintéticas generadas por BPQA en el ensayo CP38 (fuentes criptográficas comprobadas contra CP42).
3. Comparar resultados de OQS con muestras públicas de NIST ACVP: firma externa pura, encapsulación determinista y decapsulación de ML-KEM-768.
4. Exportar resultados y versiones. Las herramientas de estimación se instalan solo si se activa la opción correspondiente; no simular una ruptura real.
**Importante:** NIST sobre OQS no equivale a validación ACVP del proveedor BPQA ni certificación. Los vectores de NIST son pruebas públicas, no claves de producción. La migración confirmada en bloques permanece en el laboratorio Mint.
No se incluye el código fuente privado, el génesis, la minería, la billetera ni directorios de la cadena. No montamos Drive dentro del runtime. 
Fuentes: [reglas Colab](https://research.google.com/colaboratory/faq.html), [liboqs](https://github.com/open-quantum-safe/liboqs), [liboqs-python](https://github.com/open-quantum-safe/liboqs-python), [ACVP](https://github.com/usnistgov/ACVP-Server), [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final).""")
code("""
import os, sys, platform, pathlib, json, subprocess, hashlib, time, tempfile, urllib.request, gzip, base64, datetime, hmac, shutil, re, importlib.metadata, zipfile
ROOT = pathlib.Path(tempfile.mkdtemp(prefix="epbtc-pq-colab-"))
REPORT = {"scope":"CP46: OQS independent verification of BPQA CP38 public fixtures and selected official NIST sample vectors; no mining, no live node",
          "started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(), 
          "environment":{"python":sys.version,"platform":platform.platform(),"cpu_count":os.cpu_count()},
          "stages":{}, "cases":[], "datasets":{}, "limitations":["No validation certificate; no full ACVP; BPQA direct NIST adapter not executed; no block migration; 5/10-year horizon undetermined."]}
def stage(name, status, **extra):
    REPORT["stages"][name]={"status":status, **extra}
    print(name, status, extra)
def save():
    (ROOT/"results.json").write_text(json.dumps(REPORT,indent=2,ensure_ascii=False))
def command(args, timeout=120, cwd=None, env=None):
    start=time.monotonic()
    completed=subprocess.run(args,cwd=cwd,env=env,timeout=timeout,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    log=ROOT/("command-"+str(time.time_ns())+".log")
    log.write_text(completed.stdout)
    if completed.returncode: raise RuntimeError(f"{args[0]} exit {completed.returncode}; {completed.stdout[-800:]}")
    return completed.stdout.strip(),round(time.monotonic()-start,3)
stage("environment","PASS",workspace=str(ROOT))
save()
""")
md("""## 1 — Instalar liboqs y su interfaz Python
Se utiliza liboqs/liboqs-python 0.17.0, compilación mínima de los cuatro algoritmos de interés. No se ejecuta código de minería. Si falla, se registra ERROR; no se intenta instalar indiscriminadamente otras herramientas.""")
code("""
OQS_READY=False
try:
    for dep in ("git","cmake","cc"):
        if not shutil.which(dep): raise RuntimeError(f"Falta herramienta de compilación {dep}")
    source=ROOT/"liboqs"
    prefix=ROOT/"oqs-install"
    command(["git","clone","--depth","1","--branch","0.17.0","https://github.com/open-quantum-safe/liboqs.git",str(source)],timeout=180)
    commit,_=command(["git","rev-parse","HEAD"],cwd=source)
    algs="KEM_ml_kem_768;SIG_ml_dsa_65;SIG_ml_dsa_87;SIG_slh_dsa_pure_shake_128f"
    command(["cmake","-S",str(source),"-B",str(ROOT/"build"),"-DCMAKE_BUILD_TYPE=Release",
             "-DBUILD_SHARED_LIBS=ON","-DOQS_BUILD_ONLY_LIB=ON",f"-DOQS_MINIMAL_BUILD={algs}",
             f"-DCMAKE_INSTALL_PREFIX={prefix}","-DCMAKE_INSTALL_LIBDIR=lib"],timeout=180)
    command(["cmake","--build",str(ROOT/"build"),"--parallel","2"],timeout=900)
    command(["cmake","--install",str(ROOT/"build")],timeout=120)
    assert (prefix/"lib/liboqs.so").exists(), "liboqs.so no encontrado"
    command([sys.executable,"-m","pip","install","--disable-pip-version-check","liboqs-python==0.17.0"],timeout=180)
    os.environ["OQS_INSTALL_PATH"]=str(prefix)
    import oqs
    signatures=set(oqs.get_enabled_sig_mechanisms())
    kems=set(oqs.get_enabled_kem_mechanisms())
    mapping={"ML-DSA-65":"ML-DSA-65","ML-DSA-87":"ML-DSA-87","SLH-DSA-SHAKE-128f":"SLH_DSA_PURE_SHAKE_128F"}
    assert set(mapping.values()) <= signatures and "ML-KEM-768" in kems, (signatures,kems)
    OQS_READY=True
    stage("oqs_install","PASS",version=oqs.oqs_version(),python_wrapper=oqs.oqs_python_version(),commit=commit,enabled_signatures=sorted(signatures),enabled_kems=sorted(kems))
except Exception as exc:
    stage("oqs_install","ERROR",error=str(exc))
save()
""")
md("""## 2 — Interoperabilidad BPQA → OQS
Estos son exclusivamente tres registros públicos (mensaje, clave pública y firma) generados por el laboratorio CP38, incluido el hash para validar integridad. Son las mismas muestras utilizadas para la anterior verificación con OpenSSL; OQS constituye una implementación adicional. Para cada firma: aceptación original y rechazo de alteración de mensaje y de firma. No hay material secreto.""")
code(f"""
FIXTURE_DATA = {data!r}
FIXTURE_SHA256 = {fsha!r}
fixtures_raw=gzip.decompress(base64.b64decode(FIXTURE_DATA))
assert hashlib.sha256(fixtures_raw).hexdigest()==FIXTURE_SHA256
FIXTURES=json.loads(fixtures_raw)
REPORT["public_fixture_sha256"]=FIXTURE_SHA256
def result(stage_name, alg, case, expected, observed, **meta):
    row={{"stage":stage_name,"algorithm":alg,"case":case,"expected":expected,"observed":observed,
          "status":"PASS" if expected==observed and type(expected)==type(observed) else "FAIL",**meta}}
    REPORT["cases"].append(row)
def error_case(stage_name,alg,case,exc,**meta):
    REPORT["cases"].append({{"stage":stage_name,"algorithm":alg,"case":case,"status":"ERROR","error":str(exc),**meta}})
def summarize(name):
    from collections import Counter
    tally=dict(Counter(r["status"] for r in REPORT["cases"] if r["stage"]==name))
    status="ERROR" if tally.get("ERROR") else "FAIL" if tally.get("FAIL") else "PASS" if tally.get("PASS") else "NOT_RUN"
    stage(name,status,counts=tally)
if not OQS_READY: stage("bpqa_crosscheck","NOT_RUN",reason="OQS no disponible")
else:
    for x in FIXTURES:
        alg=x["algorithm"]; f=x["public_fixture"]
        m,pk,sig=(bytes.fromhex(f[k]) for k in ("message_hex","public_key_hex","signature_hex"))
        for label,msg,signature,expected in [("valid",m,sig,True),("changed_message",bytes([m[0]^1])+m[1:],sig,False),("changed_signature",m,bytes([sig[0]^1])+sig[1:],False)]:
            try:
                with oqs.Signature(mapping[alg]) as verifier:
                    observed=bool(verifier.verify(msg,signature,pk))
                result("bpqa_crosscheck",alg,label,expected,observed)
            except Exception as exc: error_case("bpqa_crosscheck",alg,label,exc)
    summarize("bpqa_crosscheck")
save()
""")
md("""## 3 — Descargar vectores públicos de NIST
Se fija el *commit* de ACVP-Server obtenido al ejecutar y se registra SHA-256 de cada archivo oficial; no se utilizan vectores fabricados. Los casos restantes se excluyen explícitamente. No se registran claves de prueba ni secretos compartidos en el informe. Límite: hasta 10 válidos y 10 inválidos por variante, hasta 20 por operación KEM; no es validación completa.""")
code("""
NIST_ROOT="https://api.github.com/repos/usnistgov/ACVP-Server/commits/master"
def get_bytes(url,limit=25_000_000):
    request=urllib.request.Request(url,headers={"User-Agent":"EPBTC-lab-CP46","Accept":"application/json"})
    with urllib.request.urlopen(request,timeout=45) as resp:
        buf=resp.read(limit+1)
    if len(buf)>limit: raise ValueError("Dataset exceeds lab size limit")
    return buf
sets={}
try:
    commit=json.loads(get_bytes(NIST_ROOT,1_000_000))["sha"]
    assert re.fullmatch(r"[a-f0-9]{40}",commit)
    REPORT["nist_commit"]=commit
    for name in ("ML-DSA-sigVer-FIPS204","SLH-DSA-sigVer-FIPS205","ML-KEM-encapDecap-FIPS203"):
        try:
            url=f"https://raw.githubusercontent.com/usnistgov/ACVP-Server/{commit}/gen-val/json-files/{name}/internalProjection.json"
            raw=get_bytes(url)
            doc=json.loads(raw)
            if isinstance(doc,list):
                docs=[v for v in doc if isinstance(v,dict) and "testGroups" in v]
                assert len(docs)==1
                doc=docs[0]
            assert isinstance(doc.get("testGroups"),list) and doc["testGroups"]
            sets[name]=doc
            REPORT["datasets"][name]={"url":url,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),
                                      "groups":len(doc["testGroups"]),"cases":sum(len(g.get("tests",[])) for g in doc["testGroups"])}
            print(name,REPORT["datasets"][name]["cases"],"vectores oficiales disponibles")
        except Exception as exc:
            REPORT["datasets"][name]={"status":"ERROR","error":str(exc)}
    stage("nist_download","PASS" if len(sets)==3 else "PARTIAL",datasets=len(sets),commit=commit)
except Exception as exc:
    stage("nist_download","ERROR",error=str(exc))
save()
""")
md("""## 4 — Verificación NIST de firmas (OQS)
Adaptador conservador: interfaz **external**, firma **pure**, contexto explícito donde exista. Se omiten prehash e interfaces internas/mu; no se extrapola la cobertura. Se excluyen campos no soportados antes de seleccionar los casos y se conservan los identificadores NIST y las expectativas booleanas.""")
code("""
def field(t,g,key):
    return t[key] if key in t else g[key]
def hx(t,g,key):
    return bytes.fromhex(field(t,g,key))
def is_pure(g):
    return str(g.get("signatureInterface","")).lower()=="external" and str(g.get("preHash","")).lower()=="pure" and not g.get("externalMu",False)
def compatible_signature_groups(doc, alg):
    for g in doc["testGroups"]:
        if str(g.get("parameterSet","")).lower()!=alg.lower() or not is_pure(g): continue
        for t in g["tests"]:
            if type(t.get("testPassed")) is bool: yield g,t
sig_coverage={}
if OQS_READY:
    for alg,ds in [("ML-DSA-65","ML-DSA-sigVer-FIPS204"),("ML-DSA-87","ML-DSA-sigVer-FIPS204"),("SLH-DSA-SHAKE-128f","SLH-DSA-sigVer-FIPS205")]:
        if ds not in sets: 
            sig_coverage[alg]={"status":"NOT_RUN","reason":"dataset no disponible"};continue
        all_cases=list(compatible_signature_groups(sets[ds],alg))
        # Selección determinista por verdict, con ambas clases si están disponibles.
        sampled=[(g,t) for expected in (True,False) for g,t in [(g,t) for g,t in all_cases if t["testPassed"] is expected][:10]]
        sig_coverage[alg]={"compatible":len(all_cases),"attempted":len(sampled),"not_selected":len(all_cases)-len(sampled)}
        for g,t in sampled:
            try:
                msg=hx(t,g,"message"); pk=hx(t,g,"pk"); signature=hx(t,g,"signature")
                context=bytes.fromhex(t.get("context",g.get("context","")))
                with oqs.Signature(mapping[alg]) as verifier:
                    if context:
                        observed=bool(verifier.verify_with_ctx_str(msg,signature,context,pk))
                    else: observed=bool(verifier.verify(msg,signature,pk))
                result("nist_signatures",alg,t["tcId"],t["testPassed"],observed,tgId=g["tgId"],dataset=ds)
            except Exception as exc:
                error_case("nist_signatures",alg,t.get("tcId"),exc,tgId=g.get("tgId"),dataset=ds)
    summarize("nist_signatures")
    if any(v.get("attempted",0)==0 for v in sig_coverage.values()) and REPORT["stages"]["nist_signatures"]["status"]=="PASS":
        REPORT["stages"]["nist_signatures"]["status"]="PARTIAL"
else: stage("nist_signatures","NOT_RUN",reason="OQS no disponible")
REPORT["signature_coverage"]=sig_coverage
save()
""")
md("""## 5 — NIST ML-KEM-768 (OQS)
Comparación de encapsulación determinista a partir de la semilla pública de prueba y decapsulación con valores oficiales. No guarda claves ni secretos de prueba en los resultados. Las comprobaciones de estructura de clave separadas no se contabilizan.""")
code("""
kem_coverage={}
ds="ML-KEM-encapDecap-FIPS203"
if OQS_READY and ds in sets:
    for operation in ("encapsulation","decapsulation"):
        compatible=[(g,t) for g in sets[ds]["testGroups"] if g.get("parameterSet")=="ML-KEM-768" and str(g.get("function","")).lower()==operation for t in g.get("tests",[])]
        sample=compatible[:20]
        kem_coverage[operation]={"compatible":len(compatible),"attempted":len(sample),"not_selected":len(compatible)-len(sample)}
        for g,t in sample:
            try:
                c,k=hx(t,g,"c"),hx(t,g,"k")
                if operation=="encapsulation":
                    ek,m=hx(t,g,"ek"),hx(t,g,"m")
                    with oqs.KeyEncapsulation("ML-KEM-768") as kem:
                        computed_c,computed_k=kem.encap_secret_seed(ek,m)
                    matched=hmac.compare_digest(computed_c,c) and hmac.compare_digest(computed_k,k)
                else:
                    dk=hx(t,g,"dk")
                    with oqs.KeyEncapsulation("ML-KEM-768",secret_key=dk) as kem:
                        computed_k=kem.decap_secret(c)
                    matched=hmac.compare_digest(computed_k,k)
                result("nist_kem","ML-KEM-768",t["tcId"],True,matched,tgId=g["tgId"],operation=operation,dataset=ds)
            except Exception as exc: error_case("nist_kem","ML-KEM-768",t.get("tcId"),exc,tgId=g.get("tgId"),operation=operation,dataset=ds)
    summarize("nist_kem")
    if any(v["attempted"]==0 for v in kem_coverage.values()) and REPORT["stages"]["nist_kem"]["status"]=="PASS":
        REPORT["stages"]["nist_kem"]["status"]="PARTIAL"
else: stage("nist_kem","NOT_RUN",reason="OQS o dataset no disponible")
REPORT["kem_coverage"]=kem_coverage
save()
""")
md("""## 6 — Herramientas complementarias, opcionales
QDK, Qiskit, Aer y Qualtran no son necesarios para verificar firmas. Pueden instalarse **solo si se necesita modelar un circuito**; el botón Ejecutar todo conserva esta sección desactivada. QDK es autónomo, no necesita una cuenta Azure para el estimador local. Sin un circuito y un modelo de amenaza fundamentados no se puede calcular un horizonte de 5/10 años. CBOMkit es un escáner separado; no subimos el repositorio privado ni afirmamos su cobertura de Rust. Se conserva el inventario manual CP44. Ver [QDK](https://learn.microsoft.com/en-us/azure/quantum/intro-to-resource-estimation), [CBOMkit](https://github.com/cbomkit/cbomkit).""")
code("""
# Cambiar a True únicamente para preparar el entorno de simulación/estimación.
INSTALL_OPTIONAL = False
if INSTALL_OPTIONAL:
    tools={"qdk":"qdk[qre]","qiskit":"qiskit","qiskit-aer":"qiskit-aer","qualtran":"qualtran"}
    for dist,pkg in tools.items():
        try:
            output,seconds=command([sys.executable,"-m","pip","install","--disable-pip-version-check",pkg],timeout=420)
            stage("install_"+dist,"INSTALLED",version=importlib.metadata.version(dist),seconds=seconds)
        except Exception as exc: stage("install_"+dist,"ERROR",error=str(exc))
else: stage("quantum_tool_install","NOT_RUN",reason="No modelos de circuitos fundamentados; instalación opcional desactivada")
stage("resource_estimation","NOT_RUN",reason="No se dispone de modelos/circuitos validados específicos de los algoritmos")
stage("cbomkit","NOT_RUN",reason="No se adjunta código fuente privado; cobertura Rust no verificada; conservar inventario manual CP44")
stage("bpqa_direct_nist","NOT_RUN",reason="El adaptador usa OQS, no el proveedor BPQA; requiere ensayo directo con exactas versiones del proveedor")
stage("onchain_migration","NOT_RUN",reason="Reservada al laboratorio local; Colab no se usa para minería")
save()
""")
md("""## 7 — Descargar evidencia
Los valores PASS/FAIL/ERROR/NOT_RUN/PARTIAL se mantienen separados. La salida incluye solo el JSON y registro de integridad (sin código fuente, credenciales, claves privadas ni registros de red). No garantiza certificación NIST, seguridad cuántica durante años, ni aprobación de producción.""")
code("""
REPORT["finished_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
save()
from collections import Counter
print(json.dumps(REPORT["stages"],indent=2,ensure_ascii=False))
print("Conteos de casos:",dict(Counter(c["status"] for c in REPORT["cases"])))
manifest=ROOT/"SHA256SUMS"
manifest.write_text(hashlib.sha256((ROOT/"results.json").read_bytes()).hexdigest()+"  results.json\\n")
out=ROOT/"EPBTC_CP46_COLAB_RESULTADOS.zip"
with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
    for item in (ROOT/"results.json",manifest): z.write(item,item.name)
print("Evidencia:",out)
try:
    from google.colab import files
    files.download(str(out))
except ImportError: print("Fuera de Colab: extraer el ZIP desde el directorio indicado.")
""")
nb={'cells':cells,'metadata':{'colab':{'name':'EPBTC_CP46_LABORATORIO_POSTCUANTICO.ipynb','provenance':[]},'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3'}},'nbformat':4,'nbformat_minor':5}
for i,c in enumerate(cells):c['id']=f'cp46-{i:02d}'
out=ROOT/'deliverables/EPBTC_CP46_LABORATORIO_POSTCUANTICO.ipynb';out.write_text(json.dumps(nb,ensure_ascii=False,indent=1))
print(out,out.stat().st_size, len(cells),'cells')
