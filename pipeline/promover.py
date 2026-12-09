#!/usr/bin/env python3
"""Copia um arquivo consolidado explicitamente aprovado para portfolio/, sem git add."""
import argparse, hashlib, json, os, re, shutil, tempfile
from pathlib import Path
from acervo import read, dump, digest
ROOT=Path(__file__).resolve().parent.parent

def promote(root,relative,confirmed):
    if not confirmed:raise ValueError('Confirme autoria, direitos e ausência de dados privados antes de promover')
    rel=Path(relative)
    if rel.is_absolute() or '..' in rel.parts or not rel.parts or rel.parts[0]!='acervo':raise ValueError('Informe caminho relativo dentro de acervo/')
    src=root/rel
    if not src.is_file() or any(p.is_symlink() for p in (src,*src.parents) if p!=root.parent) or not src.resolve().is_relative_to((root/'acervo').resolve()):raise ValueError('Arquivo inválido')
    report=read(root/'revisao'/'relatorio-consolidacao.json');entries=[f for a in report['atividades'] for f in a['arquivos'] if f['caminho']==rel.as_posix()]
    if len(entries)!=1 or entries[0]['sha256']!=digest(src):raise ValueError('Arquivo fora do catálogo ou hash divergente')
    # Strip original name, which may contain personal names; use deterministic neutral label.
    outrel=Path('portfolio')/rel.parts[1]/rel.parts[2]/rel.parts[3]/(entries[0]['sha256'][:16]+src.suffix.lower())
    if not re.fullmatch(r'\.[a-z0-9]{1,12}',src.suffix.lower()):raise ValueError('Extensão inválida')
    out=root/outrel;manifest=root/'portfolio'/'manifest.json'
    if manifest.is_symlink() or any(p.is_symlink() for p in (out,*out.parents) if p!=root.parent):raise ValueError('Symlink rejeitado')
    items=read(manifest) if manifest.exists() else {'arquivos':{}}
    if out.exists() and digest(out)!=entries[0]['sha256']:raise ValueError('Conflito de conteúdo')
    out.parent.mkdir(parents=True,exist_ok=True)
    if not out.exists():
        fd,tmp=tempfile.mkstemp(dir=out.parent);os.close(fd)
        try:
            shutil.copyfile(src,tmp)
            if digest(Path(tmp))!=entries[0]['sha256']:raise ValueError('Cópia divergente')
            os.link(tmp,out)
        finally:Path(tmp).unlink(missing_ok=True)
    items['arquivos'][outrel.as_posix()]=entries[0]['sha256'];dump(manifest,items);return outrel

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('arquivo');p.add_argument('--confirmo-autoria-e-divulgacao',action='store_true');a=p.parse_args();print(promote(ROOT,a.arquivo,a.confirmo_autoria_e_divulgacao))
if __name__=='__main__':main()
