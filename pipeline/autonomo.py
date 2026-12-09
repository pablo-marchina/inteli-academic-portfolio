#!/usr/bin/env python3
"""Read-only autonomous collection through the authenticated visible Adalove UI."""
import argparse, asyncio, hashlib, json, os, re, shutil, tempfile, time, zipfile
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from playwright.async_api import async_playwright
from acervo import Archive, START, HOST, atomic, dump, read, safe_url, key

# Exact labels observed in the user's diagnostics and authenticated run.
CLASS_RE = re.compile(r'\b(20\d{2}-[\w]+-T\d+)\s*[-–]\s*(GRAD\s+[^\n]+?\s*[-–]\s*20\d{2}-[\w]+)\b', re.I)
HEX = re.compile(r'^[a-f0-9]{32}$',re.I)
KNOWN_IDS={'1b38f16bf0a34068a5f60c2b5c0170ea','628d28b267e4427da22c97f6adae7571','b609191cce644184aeef7ebf193ec807'}
# Read visible DOM and mark only validated candidates, avoiding position-based absolute paths.
SCAN = r'''(mode) => {
 const vis=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden' && !e.closest('[aria-hidden=true]');
 const norm=s=>String(s??'').replace(/\s+/g,' ').trim(); const txt=e=>norm(e.innerText);
 const mark=(e,i)=>{e.setAttribute('data-ada-auto',mode+'-'+i);return '[data-ada-auto="'+mode+'-'+i+'"]'};
 document.querySelectorAll('[data-ada-auto]').forEach(e=>e.removeAttribute('data-ada-auto'));
 const all=[...document.querySelectorAll('body *')].filter(vis);
 if(mode==='rows') {
  const ishead=e=>/^(atividades?|atividade) unidade status pontos notas? feedback$/i.test(txt(e));
  const headers=all.filter(ishead).filter(e=>!Array.from(e.children).some(ishead));
  let groups=[];
  for(const h of headers){
   let table=h.closest('table,[role=table],[role=grid]');
   if(table){let rows=[...table.querySelectorAll('tr,[role=row]')].filter(vis).filter(e=>!ishead(e)&&!e.querySelector('th,[role=columnheader]'));if(rows.length)groups.push(rows);}
   for(let p=h.parentElement,n=0;p&&n<5;p=p.parentElement,n++){
    let candidates=[...p.children].filter(vis).filter(e=>!ishead(e)&&!e.contains(h));
    for(let c of candidates){let r=[...c.children].filter(vis);if(r.length&&r.every(x=>x.children.length>=3))groups.push(r);}
    if(candidates.length&&candidates.every(x=>x.children.length>=3))groups.push(candidates);
   }
  }
  const parsed=groups.map(g=>g.map(e=>{let cells=[...e.querySelectorAll(':scope > td,:scope > [role=cell],:scope > [role=gridcell]')];if(!cells.length)cells=[...e.children].filter(vis);let t=cells[0];return {e,t,title:t?txt(t):'',unit:cells[1]?txt(cells[1]):'',status:cells[2]?txt(cells[2]):''};})).filter(g=>g.length&&g.every(x=>x.title&&/^(\d{1,3}|[-–—])$/.test(x.unit)&&x.t!==x.e)&&new Set(g.map(x=>x.title+'|'+x.unit)).size===g.length);
  parsed.sort((a,b)=>b.length-a.length);if(!parsed.length)return [];
  const g=parsed[0];if(parsed.some(x=>x.length===g.length&&x.some((r,i)=>r.title!==g[i].title||r.unit!==g[i].unit)))return [];
  return g.map((x,i)=>({title:x.title,unit:x.unit,status:x.status,selector:mark(x.t,i)}));
 }
 if(mode==='response'){
  const dialogs=all.filter(e=>e.matches('[role=dialog],dialog,[aria-modal=true]')); if(dialogs.length!==1)return []; const pool=all.filter(e=>dialogs[0].contains(e));
  const labels=pool.filter(e=>/^(?:resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission)\s*:/i.test(txt(e))&&!Array.from(e.children).some(c=>vis(c)&&/^(?:resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission)\s*:/i.test(txt(c))));
  const found=[];
  for(const label of labels){
   if(!/^(?:resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission)\s*:$/i.test(txt(label)) && !/^(?:resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission)\s*:/i.test(txt(label)))continue;
   for(let p=label,n=0;p&&n<7;p=p.parentElement,n++){
    const t=(p.innerText||'').trim();if(!/^(?:resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission)\s*:/i.test(t))break;
    if(/(^|\n)\s*(Pergunta|Question|Descrição|Description|Feedback|Nota|Grade|Critérios de avaliação|Assessment criteria|Rubric)\s*:/im.test(t))break;
    if(p.matches('body,main,[role=dialog],dialog'))break;
    if(t.replace(/^(?:resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission)\s*:/i,'').trim()||p.querySelector('a[href],a[download],input[type=file]')){
      // Prefer the outer response-only container when it includes more of the same response.
      let q=p;while(q.parentElement&&q.parentElement!==document.body&& !q.parentElement.matches('main,[role=dialog],dialog,section')&&/^(?:resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission)\s*:/i.test((q.parentElement.innerText||'').trim())&&!/(^|\n)\s*(Pergunta|Question|Descrição|Description|Feedback|Nota|Grade|Critérios de avaliação|Assessment criteria|Rubric)\s*:/im.test(q.parentElement.innerText||'')){q=q.parentElement;}
      if(!found.some(x=>x===q||x.contains(q)))found.push(q);break;
    }
   }
  }
  if(found.length!==1)return [];
  const e=found[0];return [{selector:mark(e,0),text:e.innerText,links:[...e.querySelectorAll('a[href]')].filter(vis).map(a=>({url:a.href,label:txt(a)})),attachments:[...e.querySelectorAll('a[download],button,[role=button]')].filter(vis).filter(a=>a.hasAttribute('download')||/^(baixar|download)(\s+(arquivo|anexo|entrega))?$/i.test(txt(a)||a.getAttribute('aria-label')||'')).map((a,i)=>({selector:mark(a,i+1),name:txt(a)}))}];
 }
 if(mode==='classes'){
  const pattern=/20\d{2}-[\w]+-T\d+\s*[-–]\s*GRAD\s+[\w.-]+\s*[-–]\s*20\d{2}-[\w]+/i;
  const leaves=all.filter(e=>pattern.test(txt(e))&&txt(e).length<260&&!Array.from(e.children).some(c=>vis(c)&&pattern.test(txt(c))));
  const seen=new Set(),out=[];
  for(const e of leaves){const title=txt(e).match(pattern)[0];const target=e.closest('button,[role=button],[role=tab],a[href]')||e; if(seen.has(target))continue;seen.add(target);out.push({title,selector:mark(target,out.length)});}
  return out;
 }
 return [];
}'''

STRUCTURE = r'''() => {
 const vis=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden';
 const norm=s=>String(s??'').replace(/\s+/g,' ').trim();
 const allowed=/^(Turmas|Ver todas|Notas|Avaliação|Organização|Feedback|Conteúdo|Grupo|Fechar|close|Next Page|Previous Page|First Page|Last Page|Resposta|Respostas|Minha entrega|Sua entrega|Entrega(?:s)?|Entrega do grupo|Artefato(?:s)?|Anexo(?:s)?|Arquivo(?:s)?|Baixar|Download|Informações Gerais|Repositório|Link|Pasta do grupo|Submissão|Pergunta|Descrição|Não há entrega|Sem entrega|Limpar filtros|Minhas atividades|Atividades por unidade)\s*:?$/i;
 const path=e=>{let out=[];for(let i=0;e&&i<6;i++,e=e.parentElement)out.push(e.tagName.toLowerCase()+(e.getAttribute('role')?'[role='+e.getAttribute('role')+']':''));return out;};
 const controls=[...document.querySelectorAll('button,[role=button],[role=tab],h1,h2,h3,h4,[role=heading]')].filter(vis).map(e=>({label:norm(e.innerText||e.getAttribute('aria-label')||e.title),path:path(e),disabled:e.disabled===true||e.getAttribute('aria-disabled')==='true'})).filter(x=>allowed.test(x.label)||/^[a-f0-9]{32}$/i.test(x.label));
 const labels=[...document.querySelectorAll('body *')].filter(vis).filter(e=>e.children.length===0&&allowed.test(norm(e.innerText))).map(e=>({label:norm(e.innerText),path:path(e)})).slice(0,100);
 const classLabels=[...new Set((document.body.innerText.match(/20\d{2}-[\w]+-T\d+\s*[-–]\s*GRAD\s+[\w.-]+\s*[-–]\s*20\d{2}-[\w]+/gi)||[]))];
 const panels=[...document.querySelectorAll('[role=dialog],dialog,[aria-modal=true]')].filter(vis).map(d=>({tags:[...d.querySelectorAll('h1,h2,h3,h4,h5,h6,button,a,input,textarea,[role=tab],table')].filter(vis).map(e=>({tag:e.tagName.toLowerCase(),label:allowed.test(norm(e.innerText||e.getAttribute('aria-label')))?norm(e.innerText||e.getAttribute('aria-label')):'[omitido]',type:e.getAttribute('type')||undefined,host:e.tagName==='A'?(()=>{try{return new URL(e.href).hostname}catch{return ''}})():undefined})).slice(0,150)}));
 return {controls,labels,classLabels,dialogs:panels.length,panels};
}'''

async def visible_dialogs(page):
    return await page.locator('[role=dialog],dialog,[aria-modal=true]').filter(visible=True).count()

async def dismiss_panel(page):
    # Close only explicit close controls, scoped to a dialog whenever possible.
    for _ in range(4):
        dialogs=page.locator('[role=dialog],dialog,[aria-modal=true]').filter(visible=True)
        if await dialogs.count():
            d=dialogs.last
            buttons=d.get_by_role('button',name=re.compile(r'^(Fechar|close)$',re.I)).filter(visible=True)
            if not await buttons.count():return False
            try:await buttons.first.click(timeout=4000)
            except Exception:return False
        else:
            close=page.get_by_role('button',name='Fechar',exact=True).filter(visible=True)
            if not await close.count():return True
            if await close.count()!=1:return False
            try:await close.click(timeout=4000)
            except Exception:return False
        await asyncio.sleep(.25)
    return not await visible_dialogs(page) and not await page.get_by_role('button',name='Fechar',exact=True).filter(visible=True).count()

async def roster_scope(page):
    # The original authenticated map shows a second heading Turmas and paginator.
    selector=await page.evaluate(r'''() => {
      const vis=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden';
      const norm=e=>(e.innerText||'').replace(/\s+/g,' ').trim();
      const name=e=>(e.getAttribute('aria-label')||e.title||norm(e)).trim();
      document.querySelectorAll('[data-ada-roster]').forEach(e=>e.removeAttribute('data-ada-roster'));
      const title=/20\d{2}-[\w]+-T\d+\s*[-–]\s*GRAD\s+[\w.-]+\s*[-–]\s*20\d{2}-[\w]+/i;
      const headings=[...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading],span,div')].filter(e=>vis(e)&&norm(e)==='Turmas'&&![...e.children].some(c=>vis(c)&&norm(c)==='Turmas'));
      let found=[];
      for(const h of headings){
        for(let p=h.parentElement,i=0;p&&p!==document.body&&i<14;p=p.parentElement,i++){
          const buttons=[...p.querySelectorAll('button,[role=button]')].filter(vis);
          const pager=buttons.some(b=>/^(Next Page|Previous Page|First Page|Last Page)$/i.test(name(b)));
          const close=buttons.some(b=>/^(Fechar|close)$/i.test(name(b)));
          const dialog=p.matches('[role=dialog],dialog,[aria-modal=true]');
          if(title.test(norm(p)) && ((pager&&close)||(dialog&&close))){found.push(p);break;}
        }
      }
      found=[...new Set(found)];found=found.filter(e=>!found.some(x=>x!==e&&e.contains(x)));
      if(found.length!==1)return '';found[0].setAttribute('data-ada-roster','1');return '[data-ada-roster="1"]';
    }''')
    return page.locator(selector) if selector else None


def external_url(url):
    # Preserve only Google Drive's resource key when present; never store arbitrary tokens.
    base=safe_url(url)
    if not base:return ''
    p=urlsplit(url)
    if p.hostname in ('drive.google.com','docs.google.com'):
        q=urlencode([(k,v) for k,v in parse_qsl(p.query) if k.lower()=='resourcekey'])
        return urlunsplit((p.scheme,p.netloc,p.path,q,''))
    return base

async def button(page,name):
    return page.get_by_role('button',name=name,exact=True).or_(page.get_by_role('tab',name=name,exact=True)).filter(visible=True)
async def click_named(page,name,optional=False):
    b=await button(page,name)
    if await b.count()!=1:
        if optional:return False
        raise RuntimeError('Controle ausente ou ambíguo: '+name)
    if not await b.is_enabled() or await b.get_attribute('aria-disabled')=='true':return False
    await b.click(timeout=8000);return True
async def wait_scan(page,mode,seconds=10):
    until=time.monotonic()+seconds
    while True:
        data=await page.evaluate(SCAN,mode)
        if data:return data
        if time.monotonic()>=until:return []
        await asyncio.sleep(.3)
async def title_class(page):
    def extract(text):
        return list(dict.fromkeys((m.group(1)+' - '+m.group(2)).strip()[:180] for m in CLASS_RE.finditer(text)))
    headings=await page.get_by_role('heading').filter(visible=True).all_inner_texts()
    h=extract('\n'.join(headings))
    if len(h)==1:return h[0]
    lines=(await page.locator('body').inner_text()).splitlines()
    # The selected class is displayed before Informações Gerais in the real UI.
    for i,line in enumerate(lines):
        if line.strip().casefold()=='informações gerais':
            nearby=extract('\n'.join(lines[max(0,i-12):i]))
            if nearby:return nearby[-1]
    all_titles=extract('\n'.join(lines))
    return all_titles[0] if len(all_titles)==1 else ''

def class_parts(title):
    m=CLASS_RE.search(title)
    if not m:return ('periodo-nao-identificado','modulo-nao-identificado',title)
    mod=re.search(r'\bGRAD\s+(\w+)',m.group(2),re.I)
    return (m.group(1).rsplit('-T',1)[0],mod.group(1) if mod else 'modulo-nao-identificado',title)

class Collector:
    def __init__(self,page,archive,report,host=HOST):
        self.page=page;self.archive=archive;self.report=report;self.host=host
        self.state=read(report) if report.exists() else {'turmas':{},'eventos':[],'cobertura':'nao_comprovada'}
    def save(self):dump(self.report,self.state)
    def event(self,kind,**data):
        self.state['eventos'].append({'tipo':kind,**data});self.save();print(kind, json.dumps(data,ensure_ascii=False),flush=True)
    async def diagnose(self,kind,**data):
        try:structure=await self.page.evaluate(STRUCTURE)
        except Exception:structure={}
        self.event(kind,**data,estrutura=structure)
    async def inspect_pending(self,group,row,tab):
        await self.verify_scope()
        info=await self.page.evaluate(r'''() => {
          const vis=e=>e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden'&&!e.closest('[aria-hidden=true]');
          const ds=[...document.querySelectorAll('[role=dialog]')].filter(vis);
          if(ds.length!==1)return {dialogs:ds.length};
          const d=ds[0],norm=x=>String(x??'').replace(/\s+/g,' ').trim();
          const known=/^(resposta|answer|sua resposta|your answer|minha entrega|sua entrega|my submission|your submission|entrega do grupo|group submission|entrega|submission|pergunta|question|arquivo|file|anexos?|attachments?|sem entrega|não há entrega|no submission|não entregue|not submitted|link|repositório|repository|grupo|group|avaliação|assessment|organização|organization|feedback|rubrica|rubric)\s*:?$/i;
          const labels=[...d.querySelectorAll('*')].filter(vis).filter(e=>!e.children.length).map(e=>norm(e.innerText)).filter(x=>known.test(x));
          const links=[...d.querySelectorAll('a[href]')].filter(vis).map(a=>{try{return new URL(a.href).hostname}catch{return ''}});
          const fields=[...d.querySelectorAll('input,textarea,[contenteditable]')].filter(vis).map(e=>({tag:e.tagName.toLowerCase(),type:e.getAttribute('type'),readonly:e.hasAttribute('readonly'),disabled:!!e.disabled,label:known.test(norm(e.getAttribute('aria-label')))?norm(e.getAttribute('aria-label')):null}));
          return {dialogs:1,labels:[...new Set(labels)],link_hosts:links,fields,images:[...d.querySelectorAll('img')].filter(vis).length,iframes:[...d.querySelectorAll('iframe')].filter(vis).length};
        }''')
        self.event('diagnostico_pendente_v11',turma=group,atividade=row['title'],aba=tab,estrutura=info)
    def guard(self):
        if self.host and urlsplit(self.page.url).hostname!=self.host:raise RuntimeError('Fora do Adalove; reautentique.')
    async def verify_scope(self):
        raise RuntimeError("Use exclusivamente o coletor de turmas fechadas")
    async def close(self):
        await self.verify_scope()
        if not await click_named(self.page,'Fechar'):raise RuntimeError('Não foi possível fechar detalhe.')
        await (await button(self.page,'Fechar')).first.wait_for(state='hidden',timeout=8000)
    async def collect(self,group,row,target):
        self.guard();await self.verify_scope();await self.page.locator(row['selector']).click(timeout=8000)
        # Ensure a detail actually opened; do not click unrelated controls.
        await (await button(self.page,'Fechar')).first.wait_for(state='visible',timeout=8000)
        try:
            await self.verify_scope()
            if not await click_named(self.page,'Avaliação',optional=True):return {'estado':'pendente','motivo':'aba Avaliação indisponível'}
            blocks=await wait_scan(self.page,'response',8)
            if len(blocks)!=1:
                await self.diagnose('resposta_pendente',turma=group,atividade=row['title'])
                await self.inspect_pending(group,row,'avaliacao')
                if re.match(r'^ART\s*\.?\s*\d',row['title'],re.I):
                    await self.verify_scope()
                    if await click_named(self.page,'Organização',optional=True):
                        await asyncio.sleep(.35)
                        await self.inspect_pending(group,row,'organizacao')
                return {'estado':'pendente','motivo':'Resposta ausente ou ambígua'}
            b=blocks[0]; value=b['text'].strip(); links=[]
            for url in [x['url'] for x in b['links']]+re.findall(r'https?://[^\s<>"\']+',value):
                u=external_url(url.rstrip('.,);]'))
                if u and u not in links:links.append(u)
            name='respostas/'+hashlib.sha256(value.encode()).hexdigest()[:20]+'.txt'
            atomic(target/name,value+'\n')
            def update(m):
                m['links']=list(dict.fromkeys(m['links']+links));m['textos']=list(dict.fromkeys(m['textos']+[name]));m['status']='parcial';m.pop('pendencia_coleta',None)
            self.archive.update(target,update)
            errors=[];downloaded=0
            for att in b['attachments']:
                await self.verify_scope()
                try:
                    loc=self.page.locator(att['selector'])
                    async with self.page.expect_download(timeout=12000) as event:await loc.click(timeout=5000)
                    dl=await event.value
                    with tempfile.TemporaryDirectory() as td:
                        tmp=Path(td)/'download';await dl.save_as(tmp);self.archive.add_file(target,tmp,dl.suggested_filename)
                    downloaded+=1
                except Exception as e:errors.append(type(e).__name__)
            return {'estado':'parcial','links':len(links),'downloads':downloaded,'falhas':errors}
        finally:await self.close()
    def activity_policy(self,group,row,old):
        return 'collect'
    async def class_run(self,group):
        self.guard();await self.verify_scope();print('\nTURMA:',group,flush=True)
        record=self.state['turmas'].setdefault(group,{'atividades':{}});record['lista_concluida']=False;self.save()
        if not await click_named(self.page,'Notas',optional=True):raise RuntimeError('Aba Notas ausente/ambígua')
        await asyncio.sleep(.4)
        await self.verify_scope()
        await click_named(self.page,'Limpar filtros',optional=True)
        # Never infer absence from a transient empty UI.
        signatures=set(); period,module,_=class_parts(group)
        for _ in range(100):
            rows=await wait_scan(self.page,'rows')
            if not rows:raise RuntimeError('Tabela de Notas não reconhecida; cobertura pendente')
            signature=tuple((r['title'],r['unit']) for r in rows)
            if signature in signatures:raise RuntimeError('Paginação repetida')
            signatures.add(signature)
            for i,identity in enumerate(signature):
                self.guard();await self.verify_scope();rows=await wait_scan(self.page,'rows',5)
                if tuple((r['title'],r['unit']) for r in rows)!=signature:raise RuntimeError('Lista mudou durante coleta')
                r=rows[i]; aid=key(r['unit']+'|'+r['title']); old=record['atividades'].get(aid,{})
                policy=self.activity_policy(group,r,old)
                if policy!='collect':
                    if not old:record['atividades'][aid]={'titulo':r['title'],'unidade':r['unit'],'estado':policy};self.save()
                    continue
                # Unique identity includes unit; reuse existing results only if files still exist.
                target=self.archive.activity(period,module,group,r['title']+' [unidade '+r['unit']+']',self.page.url)
                m=read(target/'metadata.json')
                if old.get('estado')=='parcial' and not old.get('falhas') and m['textos'] and all((target/p).is_file() for p in m['textos']):continue
                try:result=await self.collect(group,r,target)
                except Exception as e:
                    result={'estado':'erro','motivo':type(e).__name__};record['atividades'][aid]={'titulo':r['title'],'unidade':r['unit'],**result};self.save();raise
                if result['estado']=='pendente':self.archive.update(target,lambda m:m.update(pendencia_coleta=result['motivo']))
                record['atividades'][aid]={'titulo':r['title'],'unidade':r['unit'],**result};self.save();print(f'[{i+1}/{len(rows)}] {r["title"]}: {result}',flush=True)
            nxt=await button(self.page,'Next Page')
            if await nxt.count()>1:raise RuntimeError('Paginação ambígua')
            if await nxt.count()==0 or not await nxt.is_enabled() or await nxt.get_attribute('aria-disabled')=='true':record['lista_concluida']=True;self.save();return
            # Only advance if paginator is structurally associated with the grade table.
            if not await nxt.evaluate(r'e=>{let p=e.parentElement;for(let i=0;p&&i<5;i++,p=p.parentElement){if(/Atividades?\s+Unidade\s+Status\s+Pontos\s+Notas/i.test(p.innerText.replace(/\s+/g," ")))return true;}return false;}'):raise RuntimeError('Next Page não vinculado à tabela')
            await self.verify_scope();await nxt.click(timeout=8000);await asyncio.sleep(.8)
        raise RuntimeError('Limite de páginas atingido')
async def drive_download(ctx,url,target,archive):
    p=urlsplit(url)
    if p.hostname!='drive.google.com' or not re.fullmatch(r'/file/d/[\w-]+(?:/view)?/?',p.path):raise RuntimeError('Formato Drive não suportado automaticamente')
    page=await ctx.new_page()
    try:
        await page.goto(url,wait_until='domcontentloaded',timeout=30000)
        if urlsplit(page.url).hostname!='drive.google.com':raise RuntimeError('Drive requer autenticação')
        labels=re.compile(r'^(download|baixar|fazer download)$',re.I)
        loc=page.get_by_role('button',name=labels).or_(page.get_by_role('link',name=labels)).filter(visible=True)
        await loc.first.wait_for(state='visible',timeout=12000)
        if await loc.count()!=1:raise RuntimeError('Download Drive ambíguo')
        async with page.expect_download(timeout=30000) as event:await loc.click(timeout=8000)
        dl=await event.value
        with tempfile.TemporaryDirectory() as td:
            tmp=Path(td)/'download';await dl.save_as(tmp);return archive.add_file(target,tmp,dl.suggested_filename)
    finally:await page.close()

async def docs_export(ctx,url,target,archive):
    p=urlsplit(url);m=re.fullmatch(r'/document/d/([\w-]+)(?:/(?:edit|view|preview))?/?',p.path)
    if p.scheme!='https' or p.hostname!='docs.google.com' or not m:raise RuntimeError('Formato Google Docs não suportado')
    doc=m.group(1);export='https://docs.google.com/document/d/'+doc+'/export?format=docx'
    # Use the authenticated browser context; access restrictions are respected.
    r=await ctx.request.get(export,timeout=30000)
    try:
        if not r.ok:raise RuntimeError('Google Docs: HTTP '+str(r.status))
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'documento.docx';f.write_bytes(await r.body())
            if not zipfile.is_zipfile(f):raise RuntimeError('Google Docs retornou página ou formato inválido; verifique acesso')
            with zipfile.ZipFile(f) as z:
                if 'word/document.xml' not in z.namelist():raise RuntimeError('Exportação não é DOCX')
            return archive.add_file(target,f,'documento-'+doc[:12]+'.docx')
    finally:await r.dispose()

