"""Launch the separate wallet update against the unmodified installed CP51 runtime."""
import hashlib,json,os,pathlib,subprocess,sys
BASE=pathlib.Path('/usr/lib/epbtc/cp51')
OVERLAY=pathlib.Path(__file__).resolve().parent
PINS={
 'wallet/bin/epb-wallet-rehearsal':'f449ceb78f834e7bedfb15aab7988cff73ab4053cbc73d2c05da9ea1f3887371',
 'node/bin/epb-tunnel-lab':'4e2bfb74f8349922da9bb095c571faa8178c014841ae23653b398ecc4fc2fbe9',
 'node/bin/epb-policy-verify-lab':'595e282883664d02877359ef53c817d5ccf22aa55fb262cbf23803f6ef67db5c',
}
def check():
    if os.getuid()==0:raise ValueError('Ejecuta EPBTC Wallet con tu usuario normal, nunca con sudo.')
    if BASE!=BASE.resolve() or not BASE.is_dir():raise ValueError('Instala primero epbtc-node CP51 original.')
    for rel,digest in PINS.items():
        p=BASE/rel
        if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            raise ValueError('Componente CP51 distinto: '+rel)
    subprocess.run(['/usr/bin/epbtc','verify'],timeout=120,check=True)
def main():
    os.umask(0o077)
    sys.path.insert(0,str(OVERLAY))
    import wallet_i18n as L
    try:
        pref=pathlib.Path.home()/'.local/share/epbtc-wallet/config/language.json'
        lang=json.loads(pref.read_text())['language'] if pref.is_file() and pref.stat().st_size<128 else L.detect()
    except (OSError,ValueError,KeyError,TypeError):lang=L.detect()
    L.set_lang(lang)

    try:check()
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        msg=L.tr(str(exc)) if str(exc) in L.EN else L.tr('No se pudo verificar la instalación CP51.')
        print('EPBTC Wallet:',msg,file=sys.stderr)
        try:
            import tkinter as tk
            from tkinter import messagebox
            r=tk.Tk();r.withdraw();messagebox.showerror('EPBTC Wallet',msg,parent=r);r.destroy()
        except Exception:pass
        raise SystemExit(1)
    sys.path[:0]=[str(OVERLAY),str(BASE/'wallet')]
    import wallet_gui
    wallet_gui.main()
if __name__=='__main__':main()
