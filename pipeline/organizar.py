#!/usr/bin/env python3
"""Consolidação local; nenhuma rede, nenhuma alteração na origem, nenhum git add/push."""
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

HERE=Path(__file__).resolve().parent

def read(p): return json.loads(p.read_text(encoding='utf-8'))
def dump(p,x): p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def slug(s): return re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()).strip('-')[:70] or 'arquivo'
def key(a): return (a['turma'],a['atividade']+' [unidade '+a['unidade']+']')
def contained(base,rel):
 if not isinstance(rel,str) or not rel or '\\' in rel: raise ValueError('caminho_invalido')
 p=Path(rel)
 if p.is_absolute() or '..' in p.parts: raise ValueError('caminho_invalido')
 target=base/p
 for parent in [target,*target.parents]:
  if parent==base:break
  if parent.is_symlink():raise ValueError('symlink_rejeitado')
 if not target.is_file() or not target.resolve().is_relative_to(base.resolve()):raise ValueError('arquivo_ausente_ou_fora_da_origem')
 return target

def title(s): return str(s).replace('\n',' ').replace('\r',' ').replace('|','\\|').replace('<','&lt;').replace('>','&gt;')
def safe_basename(s):
 p=Path(s); ext=p.suffix.lower();ext=ext if re.fullmatch(r'\.[a-z0-9]{1,12}',ext) else ''
 return slug(p.stem)+ext

def build(source,dest,scope,init_git=False):
 modules=scope['modulos']
 source=source.expanduser().resolve();dest=dest.expanduser().resolve()
 if not source.is_dir() or not (source/'atividades').is_dir():raise ValueError('Acervo original não localizado')
 if dest.exists() or dest.is_relative_to(source) or source.is_relative_to(dest):raise ValueError('Destino deve ser novo e separado da origem')
 rows=scope['atividades']; categories={'individual','individual_ou_nao_classificado','coletivo_ou_ambiguo','beecrowd_ou_programacao'}; allowed={key(a):a for a in rows if a['escopo'] in categories}
 if not allowed or len({key(a) for a in rows})!=len(rows) or any(a['turma'] not in modules for a in allowed.values()):raise ValueError('Escopo inválido ou vazio')
 if any(not re.fullmatch(r'[a-z0-9-]+',m) for m in modules.values()) or len(set(modules.values()))!=len(modules):raise ValueError('Mapeamento de módulos inválido')
 found=defaultdict(list); ignored=0; metadata_errors=0
 for p in sorted((source/'atividades').rglob('metadata.json')):
  try:
   p=contained(source,p.relative_to(source).as_posix());m=read(p);k=(m['turma'],m['atividade'])
   if k in allowed:found[k].append((p.parent,m))
   else:ignored+=1
  except (OSError,ValueError,KeyError,TypeError):metadata_errors+=1
 dest.parent.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix='.inteli-organizando-',dir=dest.parent));report={'versao':'2.0','escopo':dict(Counter(a['escopo'] for a in rows)),'atividades':[],'erros':[],'metadados_fora_do_escopo':ignored,'metadados_ilegíveis':metadata_errors,'publicacao_autorizada':False}
 allhash=defaultdict(list)
 try:
  for a in allowed.values():
   record={'id_atividade':a['id_atividade'],'atividade':a['atividade'],'turma':a['turma'],'unidade':a['unidade'],'categoria_provisoria':a['escopo'],'status_anterior':a['status_adalove'],'links_reportados_anteriormente':a['links_reportados'],'arquivos':[],'links':[],'erros':[],'autoria_homologada':False,'publicacao_autorizada':False}
   report['atividades'].append(record); matches=found[key(a)]
   if not matches and a['status_adalove']!='resposta_recuperada_reportada':
    record['estado']='sem_material_recuperado';continue
   if len(matches)!=1:
    record['estado']='metadata_ausente' if not matches else 'metadata_ambigua';continue
   base,m=matches[0]; folder=Path('acervo')/modules[a['turma']]/('unidade-'+slug(a['unidade']))/(slug(a['atividade'])+'-'+a['id_atividade'][-10:]);target=stage/folder
   seen={}; byrel={}
   def add(rel,kind,expected):
    try:
     p=contained(base,rel)
     if not rel.startswith('respostas/' if kind=='resposta' else 'arquivos/'):raise ValueError('subpasta_invalida')
     h=sha(p)
     if kind=='resposta':
      raw=p.read_bytes(); body=raw[:-1] if raw.endswith(b'\n') else raw
      if not body.strip() or not re.fullmatch(r'[0-9a-f]{20}\.txt',p.name) or hashlib.sha256(body).hexdigest()[:20]!=p.stem:raise ValueError('resposta_hash_ou_conteudo_invalido')
     elif not isinstance(expected,str) or h!=expected:raise ValueError('sha256_divergente')
     if h in seen:entry=seen[h];entry['referencias'].append({'tipo':kind,'origem_relativa':rel});byrel[rel]=entry;return
     out=target/('respostas' if kind=='resposta' else 'arquivos')/(h[:16]+'-'+safe_basename(p.name));out.parent.mkdir(parents=True,exist_ok=True)
     if out.exists():raise ValueError('colisao_destino')
     shutil.copyfile(p,out)
     if sha(out)!=h or sha(p)!=h:out.unlink();raise ValueError('copia_divergente')
     entry={'caminho':out.relative_to(stage).as_posix(),'sha256':h,'bytes':out.stat().st_size,'referencias':[{'tipo':kind,'origem_relativa':rel}]};seen[h]=entry;byrel[rel]=entry;record['arquivos'].append(entry);allhash[h].append(entry['caminho'])
    except (ValueError,OSError,TypeError) as e:record['erros'].append({'tipo':kind,'motivo':str(e) if isinstance(e,ValueError) else type(e).__name__})
   for rel in dict.fromkeys(m.get('textos',[])):add(rel,'resposta',None)
   for f in m.get('arquivos',[]):add(f.get('caminho'),'arquivo',f.get('sha256'))
   external=m.get('recuperacao_externa',{})
   for u in dict.fromkeys(m.get('links',[])):
    e=external.get(u,{});rel=e.get('arquivo');entry=byrel.get(rel);ok=e.get('estado')=='baixado' and entry is not None and entry['sha256']==e.get('sha256')
    link={'id':hashlib.sha256(u.encode()).hexdigest()[:16],'host':urlsplit(u).hostname,'estado':'verificado_localmente' if ok else 'nao_recuperado'}
    if ok:
     link['arquivo']=entry['caminho']
     for k in ('projeto_id','commit','tipo','versao_original_comprovada','referencia_url_commit','origem'):
      if k in e:link[k]=e[k]
    elif e.get('estado')=='baixado':record['erros'].append({'tipo':'link','motivo':'download_reportado_nao_verificado'});link['estado']='falha_integridade'
    record['links'].append(link)
   if len(record['links'])!=a['links_reportados']:record['erros'].append({'tipo':'link','motivo':'contagem_de_links_diferente_do_inventario'})
   record['estado']='com_material_verificado' if record['arquivos'] else 'sem_material_recuperado'
   if a['status_adalove']=='resposta_recuperada_reportada' and not any(any(r['tipo']=='resposta' for r in f['referencias']) for f in record['arquivos']):record['erros'].append({'tipo':'resposta','motivo':'resposta_reportada_nao_verificada'})
   if record['arquivos']:
    (target/'README.md').write_text('# '+title(a['atividade'])+'\n\nUnidade '+a['unidade']+' — '+modules[a['turma']]+'\n\nMaterial local verificado por hash. Autoria, versão original e permissão de publicação ainda não homologadas. Consulte o relatório em `revisao/`.\n',encoding='utf-8')
  report['resumo']={'atividades_com_material':sum(r['estado']=='com_material_verificado' for r in report['atividades']),'respostas_verificadas':sum(any(any(x['tipo']=='resposta' for x in f['referencias']) for f in r['arquivos']) for r in report['atividades']),'links_catalogados':sum(len(r['links']) for r in report['atividades']),'links_nao_verificados':sum(l['estado']!='verificado_localmente' for r in report['atividades'] for l in r['links']),'atividades_sem_material':sum(r['estado']!='com_material_verificado' for r in report['atividades']),'arquivos_copiados':sum(len(r['arquivos']) for r in report['atividades']),'sha256_distintos':len(allhash),'links_verificados':sum(l['estado']=='verificado_localmente' for r in report['atividades'] for l in r['links']),'erros_integridade_ou_metadados':sum(len(r['erros'])+(r['estado'] in ('metadata_ausente','metadata_ambigua')) for r in report['atividades'])+metadata_errors}
  report['duplicatas']=[{'sha256':h,'caminhos':paths} for h,paths in allhash.items() if len(paths)>1]
  (stage/'portfolio').mkdir();(stage/'acervo').mkdir(exist_ok=True)
  (stage/'README.md').write_text('# Inteli — Portfólio acadêmico individual\n\nRepositório em preparação, organizado a partir das produções individuais de turmas concluídas.\n\n## Áreas de estudo\n\n- Jogos digitais\n- Sistemas web\n- Machine learning\n\nA seleção publicável estará em `portfolio/` após revisão de autoria, confidencialidade, direitos e segurança. O acervo bruto e os relatórios locais não fazem parte do conteúdo publicável.\n',encoding='utf-8')
  (stage/'portfolio'/'README.md').write_text('# Seleção para portfólio\n\nNenhum material foi liberado automaticamente. Adicione aqui somente produções cuja autoria e autorização de divulgação tenham sido verificadas.\n',encoding='utf-8')
  (stage/'.gitignore').write_text('/acervo/\n/revisao/\n.env\n.env.*\n*.pem\n*.key\n__pycache__/\n',encoding='utf-8')
  dump(stage/'revisao'/'relatorio-consolidacao.json',report)
  dump(stage/'revisao'/'escopo.json',scope)
  lines=['# Catálogo privado','', '| Módulo | Unidade | Atividade | Estado | Arquivos |','|---|---|---|---|---:|']
  for r in report['atividades']:lines.append(f"| {modules[r['turma']]} | {r['unidade']} | {title(r['atividade'])} | {r['estado']} | {len(r['arquivos'])} |")
  (stage/'revisao'/'catalogo.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
  if init_git:
   subprocess.run(['git','init','--initial-branch=main'],cwd=stage,check=True,stdout=subprocess.DEVNULL)
   for x in ['acervo/','revisao/']:
    subprocess.run(['git','check-ignore','-q',x],cwd=stage,check=True)
  if dest.exists():raise ValueError('Destino surgiu durante a execução')
  stage.rename(dest)
  return report
 except BaseException:
  shutil.rmtree(stage,ignore_errors=True);raise

