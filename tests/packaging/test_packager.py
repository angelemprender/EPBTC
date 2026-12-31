import importlib.util, pathlib, tempfile, subprocess, os
P=pathlib.Path(__file__).parent/'EPBTC_INSTALADORES_KIT/GENERAR_INSTALADORES.py'
spec=importlib.util.spec_from_file_location('packager',P)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def expect_fail(f):
    try: f()
    except ValueError: return
    raise AssertionError('Accepted invalid input')
with tempfile.TemporaryDirectory() as s:
    w=pathlib.Path(s); r=w/'fixture'; r.mkdir(); out=w/'delivery'; out.mkdir()
    for n in m.FILES-{'SHA256SUMS'}:
        p=r/n;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text('INERT TEST FIXTURE - '+n+'\n')
    (r/'SHA256SUMS').write_text(''.join(m.sha(r/n)+'  '+n+'\n' for n in sorted(m.FILES-{'SHA256SUMS'})))
    expected=m.inventory(r)
    expect_fail(lambda:m.validate(r))
    (r/'vault.gpg').write_text('synthetic excluded file')
    expect_fail(lambda:m.inventory(r)); (r/'vault.gpg').unlink()
    (r/'extra').symlink_to(r/'epbtc');expect_fail(lambda:m.inventory(r));(r/'extra').unlink()
    (r/'empty-extra').mkdir();expect_fail(lambda:m.inventory(r));(r/'empty-extra').rmdir()
    previous=(r/'epbtc').read_bytes();(r/'epbtc').write_text('changed')
    expect_fail(lambda:m.inventory(r));(r/'epbtc').write_bytes(previous)
    paths=m.assemble(r,w,out,'python3 (>= 3.11), gnupg, libc6')
    m.check_packages(paths,w,expected,actual_runtime=False)
    for p in paths:
        info=subprocess.check_output(['dpkg-deb','-f',str(p),'Package','Version','Architecture','Depends'],text=True)
        print(info.strip())
        l=subprocess.check_output(['dpkg-deb','-c',str(p)],text=True)
        assert all('root/root' in line for line in l.splitlines())
        assert all('vault.gpg' not in line for line in l.splitlines())
    assert m.inventory(r)==expected
print('PASS: package build/extract, exact runtime, package metadata, root ownership, no install scripts, disallowed content rejection, hash tampering rejection; INERT FIXTURE ONLY.')
