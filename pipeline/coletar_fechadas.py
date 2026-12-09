#!/usr/bin/env python3
"""Coleta autorizada somente de turmas fechadas, com bloqueio por filtro e ícone."""
import argparse, asyncio, json, re, time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
from acervo import Archive, HOST, START, read
from autonomo import Collector, title_class
from inventario import inventory, READ, unique_visible, dialog_for, wait_for, save, SEL, STATUS

ICON=json.loads(Path(__file__).with_name('cadeado-fechado.json').read_text())
# Match geometry exactly, ignoring whitespace only. Not color, date or student result.
def geometry(svg):
    return (' '.join((svg.get('viewBox') or '').split()),tuple(' '.join(x.split()) for x in svg.get('paths',[])))
CLOSED=geometry(ICON)
def identity(row):return (row['nome'],row['perfil'],row['inicio'])
def eligible(row):
    return row.get('perfil')=='Aluno' and row.get('status_individual')!='aberta_ou_reaberta' and len(row.get('icone_status',[]))==1 and geometry(row['icone_status'][0])==CLOSED

def match_name(display,name):
    return display==name or display.startswith(name+' - ') or display.startswith(name+' – ')

SELECTED=r'''e=>({name:(e.innerText||'').replace(/\s+/g,' ').trim(),icons:[...e.querySelectorAll('svg')].map(x=>({viewBox:x.getAttribute('viewBox'),paths:[...x.querySelectorAll('path')].map(p=>p.getAttribute('d')||'')}))})'''

class SafetyStop(RuntimeError):pass
class ClosedCollector(Collector):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.selected=None
    async def verify_scope(self):
        self.guard()
        if self.selected is None:raise SafetyStop('Nenhuma turma fechada autorizada para esta execução')
        loc=self.page.locator(SEL)
        # Selector remains in DOM when an activity dialog covers it. Never click it here.
        if await loc.count()!=1:raise SafetyStop('Identidade da turma não verificável')
        snapshot=await loc.evaluate(SELECTED)
        if not match_name(snapshot['name'],self.selected['nome']) or not any(geometry(x)==CLOSED for x in snapshot['icons']):
            raise SafetyStop('Turma selecionada não corresponde à turma fechada ou cadeado não confirmado')
        return snapshot['name']

async def filtered(page):
    dialog=await dialog_for(page)
    if dialog is None:return None
    status=await unique_visible(dialog.locator(STATUS))
    if status is None or (await status.inner_text()).strip()!='Fechada' or await status.get_attribute('aria-expanded')=='true':return None
    return dialog

async def stable_read(page,seconds=20):
    prior=None; repeats=0;end=time.monotonic()+seconds
    while time.monotonic()<end:
        dlg=await filtered(page)
        if dlg is None:raise SafetyStop('Filtro Fechada não confirmado durante seleção')
        result=await dlg.evaluate(READ)
        rows=result.get('rows',[])
        if rows and not result.get('invalid') and not result.get('error'):
            sig=json.dumps(rows,sort_keys=True,ensure_ascii=False)
            repeats=repeats+1 if sig==prior else 1;prior=sig
            if repeats>=3:return dlg,rows
        else:repeats=0;prior=None
        await asyncio.sleep(.4)
    raise SafetyStop('Tabela fechada não estabilizou')

async def select_closed(page,record,expected,host=HOST,seconds=20):
    if urlsplit(page.url).hostname!=host:raise SafetyStop('Domínio não confirmado')
    if not eligible(record):raise SafetyStop('Registro sem prova de cadeado fechado')
    dlg,rows=await stable_read(page,seconds)
    # Return to first page only using the confirmed roster pager.
    first=await unique_visible(dlg.locator('#pagination-first-page'))
    if first and await first.is_enabled() and await first.get_attribute('aria-disabled')!='true':
        await first.click(timeout=8000);await asyncio.sleep(.8)
    seen=set()
    for _ in range(100):
        dlg,rows=await stable_read(page,seconds)
        if any(not eligible(r) or identity(r) not in expected for r in rows):raise SafetyStop('Lista filtrada contém registro desconhecido ou ícone não fechado')
        ids=tuple(identity(r) for r in rows)
        if ids in seen:raise SafetyStop('Paginação sem avanço durante seleção')
        seen.add(ids)
        if identity(record) in ids:
            index=ids.index(identity(record));loc=dlg.locator('.rdt_Table[role=table] .rdt_TableBody[role=rowgroup] > .rdt_TableRow[role=row]').nth(index)
            # Confirm target from the same DOM node, including all four cells and geometry.
            live=await loc.evaluate(r'''e=>{let c=[...e.children].filter(x=>x.matches('.rdt_TableCell[role=cell]'));let t=x=>(x.innerText||'').replace(/\s+/g,' ').trim();return {cells:c.map(t),name:c[3]?(c[3].getAttribute('title')||c[3].querySelector('[title]')?.getAttribute('title')||t(c[3])).trim():'',icons:c[0]?[...c[0].querySelectorAll('svg')].map(x=>({viewBox:x.getAttribute('viewBox'),paths:[...x.querySelectorAll('path')].map(p=>p.getAttribute('d')||'')})):[]}}''')
            if len(live['cells'])!=4 or (live['name'],live['cells'][1],live['cells'][2])!=identity(record) or len(live['icons'])!=1 or geometry(live['icons'][0])!=CLOSED:raise SafetyStop('Linha mudou antes da seleção')
            # The direct cell mapping is valid only for the exact observed header order.
            current=await dlg.evaluate(READ)
            if current.get('diag',{}).get('heads')!=['Status','Perfil','Início','Nome da turma'] or current.get('invalid') or current.get('error') or [identity(x) for x in current.get('rows',[])]!=list(ids) or not all(eligible(x) for x in current['rows']):raise SafetyStop('Tabela mudou antes do clique')
            if await filtered(page) is None or urlsplit(page.url).hostname!=host:raise SafetyStop('Filtro ou domínio mudou')
            await loc.click(timeout=8000)
            async def selected():
                if await dialog_for(page) is not None:return None
                sel=await unique_visible(page.locator(SEL))
                if sel is None:return None
                x=await sel.evaluate(SELECTED)
                return x['name'] if match_name(x['name'],record['nome']) and any(geometry(y)==CLOSED for y in x['icons']) else None
            name=await wait_for(selected,seconds)
            if not name:raise SafetyStop('Após seleção, identidade ou cadeado da turma não confirmados; nenhuma atividade aberta')
            return name
        nxt=await unique_visible(dlg.locator('#pagination-next-page'))
        if nxt is None or await nxt.is_disabled() or await nxt.get_attribute('aria-disabled')=='true':raise SafetyStop('Turma não encontrada na lista atual')
        await nxt.click(timeout=8000);await asyncio.sleep(.8)
    raise SafetyStop('Limite de páginas')

async def run_closed(page,collector,inventory_path,seconds=20):
    report=collector.state.setdefault('coleta_fechadas_v11',{});report.update({'inventario_confirmado':False,'turmas':{},'completo':False});collector.save()
    d=await inventory(page,inventory_path,host=collector.host,seconds=seconds)
    if not d['completo'] or not d['filtro_confirmado'] or not d['turmas'] or any(not eligible(r) for r in d['turmas']):raise SafetyStop('Inventário fechado não confirmado integralmente; nenhuma linha será selecionada')
    records=d['turmas'];expected={identity(r) for r in records};report['inventario_confirmado']=True;report['inventario']=[dict(nome=r['nome'],inicio=r['inicio'],perfil=r['perfil']) for r in records];collector.save()
    print('TURMAS FECHADAS CONFIRMADAS:',len(records),flush=True)
    allowed=set()
    selectable=getattr(collector,"class_policy",lambda r: True)
    for i,r in enumerate(records):
        collector.selected=None
        if i:
            # Do not reload, click opaque controls or select the initially displayed class.
            fresh=await inventory(page,inventory_path,host=collector.host,seconds=seconds)
            if not fresh['completo'] or not fresh['filtro_confirmado'] or {identity(x) for x in fresh['turmas']}!=expected or not all(eligible(x) for x in fresh['turmas']):raise SafetyStop('Inventário mudou: interrompido antes de nova seleção')
        if not selectable(r):
            report['turmas'][r['nome']]={'estado':'excluida_por_escopo'};collector.save();continue
        group=await select_closed(page,r,expected,host=collector.host,seconds=seconds)
        collector.selected=r;await collector.verify_scope();allowed.add(group)
        print(f'TURMA FECHADA {i+1}/{len(records)}: {group}',flush=True)
        report['turmas'][r['nome']]={'turma_selecionada':group,'estado':'em_coleta'};collector.save()
        try:
            await collector.class_run(group)
            report['turmas'][r['nome']]['estado']='lista_percorrida'
        except SafetyStop:raise
        except Exception as e:
            report['turmas'][r['nome']].update(estado='pendente',motivo=str(e).splitlines()[0][:180])
            # Stop if detail still open; avoid unrelated actions or ambiguous close controls.
            if await page.locator('[role=dialog]').filter(visible=True).count():
                collector.save();raise SafetyStop('Janela permaneceu aberta; interrompido sem novos cliques')
            await collector.verify_scope()
        collector.save()
    report['completo']=len(report['turmas'])==len(records) and all(x['estado'] in ('lista_percorrida','excluida_por_escopo') for x in report['turmas'].values());collector.save();return allowed

