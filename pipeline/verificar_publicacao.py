#!/usr/bin/env python3
"""Verifica caminhos rastreados e staged. Não autentica, não envia nada."""
import subprocess, sys, hashlib, json, re, zipfile, io
from pathlib import Path
from catalogo import render
ROOT=Path(__file__).resolve().parent.parent
ALLOWED={'README.md','.gitignore','requirements.txt','Makefile','LICENSE','portfolio/README.md','portfolio/manifest.json','docs/coleta-e-publicacao.md','.github/workflows/ci.yml'}
def git(*a):return subprocess.check_output(['git',*a],cwd=ROOT)
def safe(s):
    p=Path(s)
    return s in ALLOWED or (p.parts[0] in ('pipeline','tests') and len(p.parts)==2 and (p.suffix=='.py' or s=='pipeline/cadeado-fechado.json'))
def main():
    tracked={x.decode() for x in git('ls-files','-z').split(b'\0') if x}
    history=set()
    if subprocess.run(['git','rev-parse','--verify','HEAD'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
        history={x for x in git('log','--all','--pretty=format:','--no-renames','--name-only').decode().splitlines() if x}
    approved={}; legacy={}; generated={}; derived={}
    if 'portfolio/manifest.json' in tracked:
        try:
            data=json.loads(git('show',':portfolio/manifest.json'));approved=data['arquivos'];legacy=data.get('caminhos_anteriores',{});derived=data.get('derivados',{})
            for path,h in approved.items():
                if not path.startswith('portfolio/') or '..' in Path(path).parts or not re.fullmatch('[0-9a-f]{64}',h) or path not in tracked or hashlib.sha256(git('show',':'+path)).hexdigest()!=h:raise ValueError()
            for path,meta in derived.items():
                archive=meta['arquivo'];member=meta['membro']
                if path not in tracked or path in approved or archive not in approved or not archive.endswith('.zip') or not path.startswith(str(Path(archive).parent)+'/codigo-fonte/') or '..' in Path(path).parts or Path(member).is_absolute() or '..' in Path(member).parts:raise ValueError('Derivado inválido')
                with zipfile.ZipFile(io.BytesIO(git('show',':'+archive))) as z:
                    if z.read(member)!=git('show',':'+path):raise ValueError('Derivado divergente')
            generated=render(approved,derived)
            for path,body in generated.items():
                if path not in tracked or git('show',':'+path).decode('utf-8')!=body:raise ValueError('Catálogo desatualizado')
            for old,new in legacy.items():
                if old in tracked or new not in approved or not re.fullmatch(r'portfolio/[a-z0-9-]+/unidade-[a-z0-9-]+/[a-z0-9-]+/(?:[a-z0-9-]+-)?[0-9a-f]{16}\.[a-z0-9]{1,12}',old) or not Path(old).stem.endswith(approved[new][:16]) or Path(old).suffix!=Path(new).suffix:raise ValueError('Caminho histórico inválido')
                if old in history:
                    found=False
                    for commit in git('log','--all','--full-history','--format=%H','--',old).decode().splitlines():
                        blob=subprocess.run(['git','show',commit+':'+old],cwd=ROOT,capture_output=True)
                        if blob.returncode==0:
                            found=True
                            if hashlib.sha256(blob.stdout).hexdigest()!=approved[new]:raise ValueError('Hash histórico divergente')
                    if not found:raise ValueError('Histórico não verificável')
        except (ValueError,KeyError,TypeError,subprocess.CalledProcessError,zipfile.BadZipFile):print('BLOQUEADO: manifesto de promoção inválido');return 1
    bad=sorted(x for x in tracked|history if not safe(x) and x not in approved and x not in generated and x not in derived and not (x in legacy and x not in tracked))
    if bad:print('BLOQUEADO: caminhos fora da lista pública:',len(bad));return 1
    for path in ('acervo/','revisao/','.venv/','.env'):
        if subprocess.run(['git','check-ignore','-q','--',path],cwd=ROOT).returncode:print('BLOQUEADO: proteção ausente:',path);return 1
    print('Caminhos rastreados e histórico passaram na lista de publicação e manifesto. Não é uma auditoria de segredos ou autoria.');return 0
if __name__=='__main__':sys.exit(main())
