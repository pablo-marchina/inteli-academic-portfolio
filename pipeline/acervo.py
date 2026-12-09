#!/usr/bin/env python3
"""Local, supervised archive of the student's own submissions."""
import argparse, asyncio, csv, hashlib, json, os, re, shutil, tempfile, unicodedata
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

START = 'https://adalove.inteli.edu.br/academic-life'
HOST = 'adalove.inteli.edu.br'

def slug(s):
    base = unicodedata.normalize('NFKD', s).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+','-',base).strip('-')[:70] or 'sem-nome'

def key(s):
    return slug(s) + '-' + hashlib.sha256(s.encode()).hexdigest()[:10]

def safe_name(s):
    s = re.sub(r'[\\/\x00-\x1f\x7f<>:"|?*]', '_', s).strip(' .')[:180]
    return s if s and s not in ('.','..') else 'arquivo'

def safe_url(s):
    try:
        p = urlsplit(s)
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password: return ''
        return urlunsplit((p.scheme,p.netloc,p.path,'',''))
    except ValueError: return ''

def atomic(path, s):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.tmp-')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: f.write(s)
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)

def dump(path, data): atomic(path,json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def read(path): return json.loads(path.read_text(encoding='utf-8'))
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

class Archive:
    def __init__(self, root):
        self.root=root.resolve(); self.root.mkdir(parents=True,exist_ok=True)
        if not (self.root/'README.md').exists():
            atomic(self.root/'README.md','# Acervo acadêmico Inteli\n\nAcervo privado de entregas próprias. Consulte `catalogo.csv`. Revise autoria, permissões e dados pessoais antes de publicar.\n')
        if not (self.root/'.gitignore').exists():
            atomic(self.root/'.gitignore','.env\n.env.*\n*.pem\n*.key\n.tmp-*\n__pycache__/\n')
    def activity(self, period, module, group, title, url):
        path=self.root/'atividades'/key(period)/key(module)/key(group)/key(title)
        path.mkdir(parents=True,exist_ok=True)
        meta=path/'metadata.json'
        if not meta.exists():
            dump(meta,dict(periodo=period,modulo=module,turma=group,atividade=title,origem=safe_url(url),status='pendente',arquivos=[],links=[],textos=[]))
            atomic(path/'README.md',f'# {title}\n\nPeríodo: {period}\n\nMódulo: {module}\n\nTurma: {group}\n\nEntregas próprias: `arquivos/`, `respostas/` e `metadata.json`.\n')
        return path
    def update(self,path,fn):
        m=read(path/'metadata.json'); fn(m); dump(path/'metadata.json',m)
    def add_file(self,path,source,name):
        sha=digest(source); destdir=path/'arquivos'; destdir.mkdir(exist_ok=True)
        name=safe_name(name); dest=destdir/name
        existing=read(path/'metadata.json')['arquivos']
        for item in existing:
            if item['sha256']==sha and item['nome_original']==name:
                old=path/item['caminho']
                if old.is_file() and digest(old)==sha: return old
        if dest.exists() and digest(dest)!=sha:
            dest=destdir/(dest.stem+'-'+sha[:12]+dest.suffix)
        if dest.exists() and digest(dest)!=sha: raise RuntimeError('Conflito de arquivo: '+str(dest))
        if not dest.exists(): shutil.copyfile(source,dest)
        item=dict(nome_original=name,caminho=dest.relative_to(path).as_posix(),sha256=sha,bytes=dest.stat().st_size)
        self.update(path,lambda m: m['arquivos'].append(item) if item not in m['arquivos'] else None)
        return dest
    def catalog(self):
        rows=[]; errors=[]
        for p in sorted(self.root.glob('atividades/**/metadata.json')):
            m=read(p)
            for f in m['arquivos']:
                target=p.parent/f['caminho']
                if not target.is_file() or digest(target)!=f['sha256']: errors.append(str(target.relative_to(self.root)))
            rows.append(dict(periodo=m['periodo'],modulo=m['modulo'],turma=m['turma'],atividade=m['atividade'],status=m['status'],arquivos=len(m['arquivos']),links=len(m['links']),textos=len(m['textos']),pasta=p.parent.relative_to(self.root).as_posix()))
        dump(self.root/'catalogo.json',dict(atividades=rows,erros_integridade=errors))
        with (self.root/'catalogo.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['periodo','modulo','turma','atividade','status','arquivos','links','textos','pasta']); w.writeheader(); w.writerows(rows)
        return rows,errors

