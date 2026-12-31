"""Language-neutral EPBTC recovery payload inside a human-readable UTF-8 text file."""
import datetime as dt
import json
import epbtc_sdk as S

MARK='--- EPBTC RECOVERY DATA v1 ---'
SUITES={1:'Ed25519 + ML-DSA-65',2:'Ed25519 + SLH-DSA-SHAKE-128f',3:'Ed25519 + ML-DSA-87'}
MAX_TEXT=256*1024

def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')

def encode(info,lang='es',created=None):
    en=lang=='en'
    head=['EPBTC WALLET — RECOVERY' if en else 'EPBTC WALLET — RECUPERACIÓN',
          ('Address: ' if en else 'Dirección: ')+info['address'],
          ('Cryptographic suite: ' if en else 'Suite criptográfica: ')+SUITES[info['public']['suite']],
          ('Creation date: ' if en else 'Fecha de creación: ')+(created or ('Unknown (existing wallet)' if en else 'Desconocida (billetera existente)')),
          ('Export date (UTC): ' if en else 'Fecha de exportación (UTC): ')+now(),
          'Keep the recovery password separate. This file contains encrypted recovery material, not plaintext private keys.' if en else 'Guarda la contraseña de recuperación por separado. Este archivo contiene material cifrado, no claves privadas en claro.',
          'To recover: Import wallet > From the network > Load recovery TXT, then enter your recovery password.' if en else 'Para recuperar: Importar billetera > Propias de la red > Cargar recuperación TXT, e introduce tu contraseña de recuperación.',
          'Keep a copy outside this computer. Do not share this file.' if en else 'Conserva una copia fuera de esta computadora. No compartas este archivo.']
    b=('\n'.join(head)+'\n\n'+MARK+'\n'+json.dumps({'created_at':created,'recovery':info},ensure_ascii=True,indent=2,sort_keys=True)+'\n').encode()
    if len(b)>MAX_TEXT:raise ValueError('Archivo de recuperación demasiado grande.')
    return b

def decode(data):
    if len(data)>MAX_TEXT:raise ValueError('Archivo de recuperación demasiado grande.')
    text=data.decode('utf-8-sig')
    # Only canonical machine block is parsed. The human header is never trusted.
    _,sep,raw=text.partition(MARK+'\n')
    if not sep:
        # Accept CRLF from Windows editors.
        _,sep,raw=text.replace('\r\n','\n').partition(MARK+'\n')
    def unique(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError('Archivo de recuperación inválido.')
            d[k]=v
        return d
    try:
        d=json.loads(raw,object_pairs_hook=unique)
        if not sep or set(d)!={'created_at','recovery'}:raise ValueError()
        date=d['created_at']
        if date is not None:
            if not isinstance(date,str) or len(date)>40 or dt.datetime.fromisoformat(date).tzinfo is None:raise ValueError()
        info=d['recovery']
        if set(info)!={'format','genesis','profile','address','public','code'} or info['format']!='epbtc-wallet-recovery-v1' or info['genesis']!=S.GEN or info['profile']!=S.PROFILE:raise ValueError()
        return info,date
    except (ValueError,TypeError,KeyError,AttributeError):
        raise ValueError('Archivo de recuperación inválido.') from None
