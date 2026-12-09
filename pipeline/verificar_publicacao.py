#!/usr/bin/env python3
"""Verifica caminhos rastreados e staged. Não autentica, não envia nada."""
import subprocess, sys, hashlib, json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
ALLOWED={'README.md','.gitignore','requirements.txt','Makefile','LICENSE','portfolio/README.md','portfolio/manifest.json','.github/workflows/ci.yml'}
def git(*a):return subprocess.check_output(['git',*a],cwd=ROOT)
def safe(s):
    p=Path(s)
    return s in ALLOWED or (p.parts[0] in ('pipeline','tests') and len(p.parts)==2 and (p.suffix=='.py' or s=='pipeline/cadeado-fechado.json'))
def main():
    tracked={x.decode() for x in git('ls-files','-z').split(b'\0') if x}
    history=set()
    if subprocess.run(['git','rev-parse','--verify','HEAD'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
        history={x for x in git('log','--all','--pretty=format:','--name-only').decode().splitlines() if x}
    approved={}
    if 'portfolio/manifest.json' in tracked:
        try:
            approved=json.loads(git('show',':portfolio/manifest.json'))['arquivos']
            for path,h in approved.items():
                if not path.startswith('portfolio/') or '..' in Path(path).parts or not re.fullmatch('[0-9a-f]{64}',h) or path not in tracked or hashlib.sha256(git('show',':'+path)).hexdigest()!=h:raise ValueError()
        except (ValueError,KeyError,TypeError,subprocess.CalledProcessError):print('BLOQUEADO: manifesto de promoção inválido');return 1
    bad=sorted(x for x in tracked|history if not safe(x) and x not in approved)
    if bad:print('BLOQUEADO: caminhos fora da lista pública:',len(bad));return 1
    for path in ('acervo/','revisao/','.venv/','.env'):
        if subprocess.run(['git','check-ignore','-q','--',path],cwd=ROOT).returncode:print('BLOQUEADO: proteção ausente:',path);return 1
    print('Caminhos rastreados e histórico passaram na lista de publicação e manifesto. Não é uma auditoria de segredos ou autoria.');return 0
if __name__=='__main__':sys.exit(main())
