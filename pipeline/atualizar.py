#!/usr/bin/env python3
"""Atualização local e incremental. Nenhum push, commit ou alteração acadêmica."""
import argparse, asyncio, getpass, hashlib, json, os, re, shutil, subprocess, tempfile, time, unicodedata
from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
from acervo import Archive, read, dump, digest, key, HOST, START
from autonomo import drive_download, docs_export, class_parts
from coletar_fechadas import ClosedCollector, run_closed, SafetyStop, eligible, match_name
from inventario import wait_for, unique_visible, SEL
import gitlab
import organizar
ROOT=Path(__file__).resolve().parent.parent

def norm(s):return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().casefold()
def excluded(title):
    t=norm(title)
    if 'beecrowd' in t:return 'excluido_beecrowd'
    if re.match(r'^\s*art\s*\.?\s*\d',t) or re.search(r'\bartefatos?\b|\bcoletiv[oa]s?\b|\bgroup\b|\bgrupos?\b|\bteam\b|\bequipe\b',t):return 'excluido_coletivo_ou_ambiguo'
    return None

def baseline(root):
    p=root/'revisao'/'baseline.json'; old=root/'revisao'/'relatorio-consolidacao.json'
    if p.exists():return read(p)
    if not old.exists():
        data={'atividades':[]};dump(p,data);return data
    data=read(old);dump(p,data);return data

def baseline_index(b):return {(r['turma'],r['atividade'],r['unidade']):r for r in b['atividades']}
class Incremental(ClosedCollector):
    def __init__(self,*args,baseline_data,todas_fechadas=False,**kw):
        super().__init__(*args,**kw);self.initial=baseline_index(baseline_data);self.todas_fechadas=todas_fechadas
    def class_policy(self,r):return self.todas_fechadas or ('pensamento computacional' not in norm(r['nome']) and 'beecrowd' not in norm(r['nome']))
    def activity_policy(self,group,row,old):
        if self.todas_fechadas:return 'collect'
        k=(group,row['title'],row['unit'])
        # Historical individually catalogued activities were explicitly retained by the user.
        if k in self.initial:return 'historico_preservado'
        reason=excluded(row['title'])
        if reason:return reason
        if old.get('estado') in ('pendente','historico_preservado','erro'):return 'tentativa_anterior_preservada'
        return 'collect'

async def external(ctx,c,allowed,token):
    # Only new activities; no attempts on the explicitly closed historical backlog.
    previous=c.initial
    for path in sorted(c.archive.root.glob('atividades/**/metadata.json')):
        m=read(path);group=m['turma'];match=re.fullmatch(r'(.*) \[unidade ([^\]]+)\]',m['atividade'])
        if group not in allowed or not match:continue
        title,unit=match.groups()
        if not c.todas_fechadas and ((group,title,unit) in previous or excluded(title)):continue
        record=c.state['turmas'].get(group,{}).get('atividades',{}).get(key(unit+'|'+title),{})
        if record.get('estado')!='parcial' and not (c.todas_fechadas and m.get('links')):continue
        for u in dict.fromkeys(m.get('links',[])):
            entry=m.get('recuperacao_externa',{}).get(u,{})
            if entry.get('estado')=='baixado':continue
            if entry.get('estado')=='pendente' and not (c.todas_fechadas or (entry.get('motivo')=='token_necessario' and token)):continue
            try:
                p=urlsplit(u);prov={}
                if p.scheme!='https' or p.username or p.password:raise gitlab.Pending('url_nao_suportada')
                if p.netloc==gitlab.GIT:
                    if not token:raise gitlab.Pending('token_necessario')
                    data,name,prov=await gitlab.recover(None,u,token)
                    with tempfile.TemporaryDirectory() as d:
                        f=Path(d)/'download';f.write_bytes(data);out=c.archive.add_file(path.parent,f,name)
                    prov['origem']='gitlab_api'
                elif p.netloc=='drive.google.com':out=await drive_download(ctx,u,path.parent,c.archive)
                elif p.netloc=='docs.google.com':out=await docs_export(ctx,u,path.parent,c.archive)
                else:raise gitlab.Pending('tipo_nao_suportado')
                entry={'estado':'baixado','arquivo':out.relative_to(path.parent).as_posix(),'sha256':digest(out),**prov}
            except Exception as e:entry={'estado':'pendente','motivo':str(e) if isinstance(e,gitlab.Pending) else type(e).__name__}
            c.archive.update(path.parent,lambda x:x.setdefault('recuperacao_externa',{}).update({u:entry}));print('EXTERNO',entry['estado'],entry.get('motivo',''),flush=True)

def scope_from(raw,b,todas_fechadas=False):
    r=read(raw/'relatorio-autonomo.json');inv=read(raw/'inventario-fechadas-v11.json');run=r.get('coleta_fechadas_v11',{})
    if not (run.get('completo') and inv.get('completo') and inv.get('filtro_confirmado') and inv.get('turmas') and all(eligible(x) for x in inv['turmas'])):raise ValueError('Última coleta/inventário fechado não completo; acervo atual preservado')
    roster={x['nome'] for x in inv['turmas']};groups=run.get('turmas',{})
    if roster!=set(groups):raise ValueError('Inventário e coleta divergentes')
    allowed=set()
    for n,v in groups.items():
        if v.get('estado')=='excluida_por_escopo':continue
        g=v.get('turma_selecionada','')
        if v.get('estado')!='lista_percorrida' or not match_name(g,n) or not r['turmas'].get(g,{}).get('lista_concluida'):raise ValueError('Turma sem lista concluída')
        allowed.add(g)
    old=baseline_index(b);modules={}
    for a in b['atividades']:
        for f in a.get('arquivos',[]):
            parts=Path(f['caminho']).parts
            if len(parts)>2 and parts[0]=='acervo':modules.setdefault(a['turma'],parts[1]);break
    rows=[]
    metadata={}
    if todas_fechadas:
        for p in (raw/'atividades').rglob('metadata.json'):
            m=read(p);k=(m['turma'],m['atividade'])
            if k in metadata:raise ValueError('Metadado duplicado no acervo bruto')
            metadata[k]=m
    for g in sorted(allowed):
        if not todas_fechadas and ('pensamento computacional' in norm(g) or 'beecrowd' in norm(g)):continue
        period,mod,_=class_parts(g);modules.setdefault(g,organizar.slug(period+'-'+mod)+'-'+hashlib.sha256(g.encode()).hexdigest()[:10])
        for aid,x in r['turmas'][g]['atividades'].items():
            t,u=x['titulo'],x['unidade'];k=(g,t,u);prev=old.get(k)
            cat=None if prev else excluded(t)
            if cat and not todas_fechadas:continue
            status=prev['status_anterior'] if prev else ('resposta_recuperada_reportada' if x.get('estado')=='parcial' else x.get('estado','pendente'))
            category='individual' if not todas_fechadas else ('beecrowd_ou_programacao' if 'beecrowd' in norm(g+' '+t) or 'pensamento computacional' in norm(g) else 'coletivo_ou_ambiguo' if excluded(t)=='excluido_coletivo_ou_ambiguo' else 'individual_ou_nao_classificado')
            links=prev['links_reportados_anteriormente'] if prev else x.get('links',0)
            if todas_fechadas:
                m=metadata.get((g,t+' [unidade '+u+']'),{})
                links=len(set(m.get('links',[]))) if m else links
                if m.get('textos'):status='resposta_recuperada_reportada'
            rows.append({'turma':g,'atividade':t,'unidade':u,'id_atividade':prev['id_atividade'] if prev else aid,'escopo':category,'status_adalove':status,'links_reportados':links})
    return {'versao':'2.0','atividades':rows,'modulos':{g:modules[g] for g in {a['turma'] for a in rows}}}

def safe_tree(root):
    for p in (root/'acervo',root/'revisao'):
        if p.is_symlink() or any(x.is_symlink() for x in p.rglob('*')):raise ValueError('Symlink em área privada')

def check_retention(previous,candidate):
    """Reject a replacement report that loses a known activity, file or link."""
    old=baseline_index(previous);new=baseline_index(candidate)
    if old.keys()-new.keys():raise ValueError('Regressão: atividades anteriores ausentes; relatório preservado')
    for k,a in old.items():
        n=new[k]
        files=lambda x:{(f['caminho'],f['sha256']) for f in x.get('arquivos',[])}
        if files(a)-files(n):raise ValueError('Regressão: arquivos anteriores ausentes ou divergentes; relatório preservado')
        links=lambda x:{l['id'] for l in x.get('links',[])}
        if links(a)-links(n):raise ValueError('Regressão: links anteriores ausentes; relatório preservado')
        verified=lambda x:{l['id'] for l in x.get('links',[]) if l.get('estado')=='verificado_localmente'}
        if verified(a)-verified(n):raise ValueError('Regressão: links verificados anteriormente perderam verificação')

def consolidate(root,raw,b,todas_fechadas=False):
    safe_tree(root);scope=scope_from(raw,b,todas_fechadas)
    temp=Path(tempfile.mkdtemp(prefix='snapshot-',dir=root/'revisao'));stage=temp/'resultado'
    try:
        report=organizar.build(raw,stage,scope)
        if report['resumo']['erros_integridade_ou_metadados']:raise ValueError('Falhas de integridade/metadados: snapshot rejeitado')
        check_retention(b,report)
        previous=root/'revisao'/'relatorio-consolidacao.json'
        if previous.exists():check_retention(read(previous),report)
        files=[(p,root/p.relative_to(stage)) for p in (stage/'acervo').rglob('*') if p.is_file()]
        # Preflight entire merge. Existing README files from v1 are preserved.
        for p,out in files:
            if out.exists() and out.name!='README.md' and (not out.is_file() or digest(p)!=digest(out)):raise ValueError('Conflito com acervo existente')
        for p,out in files:
            if out.exists():continue
            out.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(dir=out.parent,prefix='.copy-');os.close(fd)
            try:
                shutil.copyfile(p,tmp)
                if digest(Path(tmp))!=digest(p):raise ValueError('Cópia divergente')
                os.link(tmp,out) # atomic create, never overwrite
            finally:Path(tmp).unlink(missing_ok=True)
        prev=root/'revisao'/'relatorio-consolidacao.json'
        if prev.exists():dump(root/'revisao'/'historico'/(hashlib.sha256(prev.read_bytes()).hexdigest()+'.json'),read(prev))
        for name in ('relatorio-consolidacao.json','escopo.json'):dump(root/'revisao'/name,read(stage/'revisao'/name))
        print(json.dumps(report['resumo'],ensure_ascii=False,indent=2));return report
    finally:shutil.rmtree(temp,ignore_errors=True)

async def collect(a,b):
    archive=Archive(a.origem);profile=a.perfil;profile.mkdir(parents=True,exist_ok=True);profile.chmod(0o700)
    token=gitlab.validate_token(getpass.getpass('Token GitLab read_api (não armazenado): ')) if a.token else None
    if token:
        u=await gitlab.request(None,'user',token)
        if not isinstance(u,dict) or not u.get('id'):raise ValueError('Autenticação GitLab não confirmada')
    async with async_playwright() as pw:
        opts=dict(headless=False,accept_downloads=True)
        if a.chromium:opts['executable_path']=a.chromium
        ctx=await pw.chromium.launch_persistent_context(str(profile),**opts)
        try:
            page=await ctx.new_page();c=Incremental(page,archive,a.origem/'relatorio-autonomo.json',baseline_data=b,todas_fechadas=a.todas_fechadas)
            await page.goto(START,wait_until='domcontentloaded');print('Faça login se necessário. Somente turmas fechadas serão selecionadas.',flush=True)
            async def ready():return urlsplit(page.url).hostname==HOST and bool(await unique_visible(page.locator(SEL)))
            if not await wait_for(ready,600):raise SafetyStop('Seletor não confirmado')
            allowed=await run_closed(page,c,a.origem/'inventario-fechadas-v11.json')
            if not c.state['coleta_fechadas_v11']['completo']:raise SafetyStop('Coleta incompleta; consolidação não executada')
            if not a.sem_externos:await external(ctx,c,allowed,token)
            archive.catalog()
        finally:await ctx.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('modo',choices=['atualizar','consolidar']);p.add_argument('--origem',type=Path,default=Path.home()/'inteli-academic-portfolio-autonomo');p.add_argument('--perfil',type=Path,default=Path.home()/'.adalove-acervo/perfil');p.add_argument('--chromium');p.add_argument('--token',action='store_true');p.add_argument('--sem-externos',action='store_true');p.add_argument('--todas-fechadas',action='store_true',help='Inclui todas as categorias das turmas fechadas; acervo exclusivamente privado');a=p.parse_args();a.origem=a.origem.expanduser().resolve();a.perfil=a.perfil.expanduser().resolve()
    for x,y in [(ROOT,a.origem),(ROOT,a.perfil),(a.origem,a.perfil)]:
        if x==y or x in y.parents or y in x.parents:raise SystemExit('Origem, perfil e repositório devem estar separados')
    safe_tree(ROOT);(ROOT/'revisao').mkdir(exist_ok=True);b=baseline(ROOT)
    lock=ROOT/'revisao'/'atualizacao.lock'
    try:fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:raise SystemExit('Atualização em curso ou lock antigo; confira antes de remover manualmente')
    try:
        if a.modo=='atualizar':asyncio.run(collect(a,b))
        consolidate(ROOT,a.origem,b,a.todas_fechadas)
    except Exception as e:print('INTERROMPIDO:',type(e).__name__,str(e) if isinstance(e,(ValueError,SafetyStop)) else 'consulte os relatórios locais');raise SystemExit(1)
    finally:os.close(fd);lock.unlink(missing_ok=True)
if __name__=='__main__':main()
