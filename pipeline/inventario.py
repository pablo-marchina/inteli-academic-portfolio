#!/usr/bin/env python3
"""Inventário somente de turmas fechadas. Nunca clica em linhas de turma."""
import argparse, asyncio, json, os, re, time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright, Error as PWError
HOST='adalove.inteli.edu.br'
START='https://'+HOST+'/academic-life'
REPORT=Path.home()/'adalove-inventario-confirmado-v3.json'
SEL='div.sc-bRimrq'
STATUS='#select-status'
HEADERS=['Status','Perfil','Início','Nome da turma']
READ=r'''dialog => {
 const n=s=>typeof s==='string'?s.replace(/\s+/g,' ').trim():'';
 const text=e=>n(e.innerText||e.textContent);
 const vis=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden' && !e.closest('[hidden],[aria-hidden=true]');
 const all=s=>[...dialog.querySelectorAll(s)].filter(vis);
 const hs=['Status','Perfil','Início','Nome da turma'];
 const norm=s=>n(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 const key=s=>hs.find(h=>norm(s)===norm(h));
 const shape=e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute('role'),cls:n(e.getAttribute('class')).slice(0,150),children:[...e.children].map(c=>({tag:c.tagName.toLowerCase(),role:c.getAttribute('role'),cls:n(c.getAttribute('class')).slice(0,150),kind:key(text(c))||(/^\d{2}\/\d{2}\/\d{4}$/.test(text(c))?'data':text(c)==='Aluno'?'Aluno':text(c)?'texto':'vazio')})).slice(0,8)});
 // Use the exact RDT structure observed in the authenticated diagnostic.
 const tables=all('.rdt_Table[role="table"]');
 const diag={table_count:tables.length, tables:tables.map(shape).slice(0,4)};
 if(tables.length!==1)return {error:'Tabela RDT ausente ou ambígua',diag};
 const root=tables[0], headers=[...root.querySelectorAll('.rdt_TableHeadRow')].filter(vis), bodies=[...root.querySelectorAll('.rdt_TableBody[role="rowgroup"]')].filter(vis);
 if(headers.length!==1||bodies.length!==1)return {error:'Cabeçalho ou corpo RDT ausente ou ambíguo',diag};
 const cols=[...headers[0].children].filter(e=>e.classList.contains('rdt_TableCol'));
 // Sort buttons and nested labels may add text; inspect the exact label within each column.
 const heads=cols.map(c=>{const labels=[...new Set([c,...c.querySelectorAll('*')].map(e=>key(text(e))).filter(Boolean))];return labels.length===1?labels[0]:null;});
 diag.heads=heads;diag.header_text=cols.map(text);diag.header_shape=shape(headers[0]);
 if(cols.length!==4||heads.some(h=>!h)||new Set(heads).size!==4)return {error:'Colunas RDT não confirmadas',diag};
 const idx=h=>heads.indexOf(h);
 const els=[...bodies[0].children].filter(e=>e.matches('.rdt_TableRow[role="row"]'));
 diag.row_count=els.length;
 if(!els.length)return {error:'Corpo RDT sem linhas; lista vazia não homologada',diag};
 const rows=[];let invalid=0;
 for(const r of els){const c=[...r.children].filter(e=>e.matches('.rdt_TableCell[role=cell]'));if(c.length!==4){invalid++;continue;} const s=c[idx('Status')],nameCell=c[idx('Nome da turma')];
   const name=n(nameCell.getAttribute('title')||nameCell.querySelector('[title]')?.getAttribute('title')||text(nameCell)), profile=text(c[idx('Perfil')]),date=text(c[idx('Início')]);
   if(!name||!profile||!/^\d{2}\/\d{2}\/\d{4}$/.test(date)){invalid++;continue;}
   const evidence=[text(s),...[s,...s.querySelectorAll('*')].flatMap(e=>['title','aria-label','data-testid','data-icon'].map(a=>n(e.getAttribute(a))).filter(Boolean)),...[...s.querySelectorAll('title')].map(text)].filter(Boolean);
   const joined=evidence.join(' '), open=/(?:\babert[ao]s?\b|\breabert[ao]s?\b|unlock|lockopen|lock-open)/i.test(joined), closed=/(?:\bfechad[ao]s?\b|lockclosed|lock-closed|\blocked\b|\blockicon\b)/i.test(joined);
   rows.push({nome:name,perfil:profile,inicio:date,status_individual:open?'aberta_ou_reaberta':closed?'fechada':'nao_confirmado',evidencia_status:[...new Set(evidence)],icone_status:[...s.querySelectorAll('svg')].map(e=>({class:e.getAttribute('class'),testid:e.getAttribute('data-testid'),viewBox:e.getAttribute('viewBox'),paths:[...e.querySelectorAll('path')].slice(0,8).map(p=>n(p.getAttribute('d')).slice(0,1500))})).slice(0,3)});
 }
 // Fail if other role=row elements in the body were not recognized.
 invalid+=[...bodies[0].querySelectorAll('[role=row]')].filter(r=>!els.includes(r)).length;
 return {rows,invalid,diag,range:text(dialog).match(/\b\d+\s*[-–]\s*\d+\s+(?:de|of)\s+\d+\b/i)?.[0]||null};
}
'''

def save(path,d):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');os.chmod(tmp,0o600);tmp.replace(path)

async def unique_visible(loc):
    found=[loc.nth(i) for i in range(await loc.count()) if await loc.nth(i).is_visible()]
    return found[0] if len(found)==1 else None

async def dialog_for(page):
    return await unique_visible(page.locator('[role=dialog]').filter(has=page.locator(STATUS)).filter(has=page.locator('#select-profile')))

async def wait_for(fn,seconds=20):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        result=await fn()
        if result:return result
        await asyncio.sleep(.25)
    return None

async def inventory(page,report,host=HOST,seconds=20):
    d={'versao':'seletor-confirmado-3.0','modo':'somente_inventario_fechadas','completo':False,'turmas':[],'paginas':[],'filtro_confirmado':False,'motivo':'Execução iniciada; inventário ainda não concluído','etapa':'inicial'}
    def guard():
        if urlsplit(page.url).hostname!=host:raise RuntimeError('Fora do domínio autorizado')
    def stop(reason):
        d['motivo']=reason;d['etapa']='finalizado';save(report,d);return d
    save(report,d)
    try:
        guard();dialog=await dialog_for(page)
        if dialog is None:
            # Classe observada no clique real. Não tenta outros controles.
            async def find_selector():
                guard();loc=await unique_visible(page.locator(SEL));heading=await unique_visible(page.get_by_role('heading',name='Turmas',exact=True));
                if loc is None or heading is None:return None
                if not (await loc.inner_text()).strip() or await loc.locator('svg.injected-svg').count()!=2:return None
                if await loc.evaluate("e=>!!e.closest('[role=dialog],table,[role=row],tr')"):return None
                return loc
            selector=await wait_for(find_selector,seconds)
            if selector is None:return stop('Seletor mapeado não confirmado; nenhum clique realizado')
            guard();await selector.click(timeout=8000)
            dialog=await wait_for(lambda:dialog_for(page),seconds)
        if dialog is None:return stop('Janela de turmas não confirmada')
        guard();status=await unique_visible(dialog.locator(STATUS))
        if status is None:return stop('Filtro de status não confirmado')
        if (await status.inner_text()).strip()!='Fechada':
            await status.click(timeout=8000)
            # MUI renderiza o menu em portal, fora do diálogo.
            async def find_option():
                guard();return await unique_visible(page.get_by_role('listbox').get_by_role('option',name='Fechada',exact=True))
            opt=await wait_for(find_option,seconds)
            if opt is None:return stop('Opção Fechada não confirmada')
            guard();await opt.click(timeout=8000)
        async def filtered_dialog():
            guard();dlg=await dialog_for(page)
            if dlg is None:return None
            s=await unique_visible(dlg.locator(STATUS))
            return dlg if s is not None and (await s.inner_text()).strip()=='Fechada' and await s.get_attribute('aria-expanded')!='true' else None
        dialog=await wait_for(filtered_dialog,seconds)
        if dialog is None:return stop('Filtro Fechada não confirmado após seleção')
        first=await unique_visible(dialog.locator('#pagination-first-page'))
        if first and await first.is_enabled() and await first.get_attribute('aria-disabled')!='true':
            guard();await first.click(timeout=8000);await asyncio.sleep(.8)
        d['filtro_confirmado']=True;d['etapa']='leitura';d['motivo']='Filtro aplicado; aguardando leitura estável';save(report,d)
        print('FILTRO CONFIRMADO: Fechada. Nenhuma turma será selecionada.',flush=True)
        # Aguarda atualização da lista; nunca faz clique em linhas.
        previous=None;seen=set();records={}
        for _ in range(100):
            last=None;stable=0;end=time.monotonic()+seconds;r={}
            while time.monotonic()<end:
                dialog=await filtered_dialog()
                if dialog is None:return stop('Filtro mudou ou janela fechou')
                r=await asyncio.wait_for(dialog.evaluate(READ),timeout=10)
                d['diagnostico']=r.get('diag',{});d['ultima_leitura']={'linhas':len(r.get('rows',[])),'invalidas':r.get('invalid',0),'erro':r.get('error')};save(report,d)
                sig=tuple((x['nome'],x['perfil'],x['inicio'],x['status_individual']) for x in r.get('rows',[]))
                if sig and sig!=previous and not r.get('invalid'):
                    stable=stable+1 if sig==last else 1
                    if stable>=5:break
                else:stable=0
                last=sig;await asyncio.sleep(.4)
            else:
                d['diagnostico']=r.get('diag',{});return stop(r.get('error') or 'Lista vazia, incompleta ou paginação sem avanço; cobertura não confirmada')
            if sig in seen:return stop('Página repetida')
            if any(x['status_individual']=='aberta_ou_reaberta' for x in r['rows']):return stop('Status individual contradiz filtro; inventário interrompido')
            keys=[(x['nome'],x['perfil'],x['inicio']) for x in r['rows']]
            if len(keys)!=len(set(keys)) or any(k in records for k in keys):return stop('Identidades repetidas na lista; cobertura não confirmada')
            seen.add(sig);previous=sig
            for x in r['rows']:
                x['filtro']='Fechada';x['elegibilidade']='confirmada_individualmente' if x['status_individual']=='fechada' else 'pendente_confirmacao_individual';records[(x['nome'],x['perfil'],x['inicio'])]=x
            d['turmas']=list(records.values());d['paginas'].append({'numero':len(seen),'linhas':len(sig),'intervalo':r['range']});save(report,d)
            print(f'Página {len(seen)}: {len(sig)} registros; total {len(records)}',flush=True)
            nxt=await unique_visible(dialog.locator('#pagination-next-page'))
            if nxt is None:return stop('Paginador não confirmado')
            if await nxt.is_disabled() or await nxt.get_attribute('aria-disabled')=='true':
                d['completo']=True;return stop('Última página segundo o paginador; status individual não inferido quando ausente')
            guard();await nxt.click(timeout=8000)
        return stop('Limite de páginas')
    except asyncio.CancelledError:
        stop('Execução cancelada durante o inventário');raise
    except Exception as e:
        return stop(f'Falha controlada: {type(e).__name__}: {str(e).splitlines()[0][:180]}')

async def main(args):
    args.profile.mkdir(parents=True,exist_ok=True);args.profile.chmod(0o700)
    async with async_playwright() as pw:
        opts={'headless':False,'accept_downloads':False}
        if args.chromium:opts['executable_path']=args.chromium
        ctx=await pw.chromium.launch_persistent_context(str(args.profile),**opts);page=await ctx.new_page()
        try:
            await page.goto(START,wait_until='domcontentloaded',timeout=30000)
            print('Faça login se necessário. Nenhuma turma será aberta.',flush=True)
            async def ready():
                try:
                    return urlsplit(page.url).hostname==HOST and bool(await unique_visible(page.get_by_role('heading',name='Turmas',exact=True)))
                except PWError:return False
            if not await wait_for(ready,600):
                save(args.relatorio,{'completo':False,'motivo':'Vida acadêmica não confirmada'});return
            d=await inventory(page,args.relatorio)
            print('INVENTÁRIO:',len(d['turmas']),d['motivo'],'\nRelatório:',args.relatorio,flush=True)
        finally:
            await page.close();await ctx.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',type=Path,default=Path.home()/'.adalove-acervo/perfil');p.add_argument('--relatorio',type=Path,default=REPORT);p.add_argument('--chromium');asyncio.run(main(p.parse_args()))
