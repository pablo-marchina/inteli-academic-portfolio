#!/usr/bin/env python3
"""Complemento da v1.2: somente links GitLab pendentes de turmas fechadas."""
import asyncio, io, json, re, zipfile
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from pathlib import Path
from urllib.parse import urlsplit, unquote, quote
from collections import Counter
from playwright.async_api import async_playwright
from acervo import Archive, read, dump, digest, START, HOST
from coletar_fechadas import eligible, match_name
from inventario import inventory, wait_for, unique_visible, SEL

GIT='git.inteli.edu.br'
BASE='https://'+GIT+'/api/v4/'
class Pending(RuntimeError): pass

def parse_link(url):
    p=urlsplit(url)
    if p.scheme!='https' or p.netloc!=GIT or p.username or p.password: raise Pending('host_nao_permitido')
    raw=p.path.strip('/'); root, sep, tail=raw.partition('/-/')
    parts=[unquote(x) for x in root.split('/')]
    if len(parts)<2 or any(not re.fullmatch(r'[\w.-]+',x) or x in ('.','..','-') for x in parts): raise Pending('caminho_invalido')
    if parts[0] in ('users','groups','explore','dashboard','admin','help','search','projects','api'): raise Pending('nao_e_projeto')
    parts[-1]=parts[-1].removesuffix('.git')
    if not parts[-1] or parts[-1] in ('.','..','-'): raise Pending('caminho_invalido')
    if not sep: return '/'.join(parts), 'root', None, None
    mode, _, rest=tail.partition('/')
    if mode=='commit' and re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}',rest): return '/'.join(parts),mode,rest,None
    if mode not in ('blob','tree'): raise Pending('tipo_gitlab_nao_suportado')
    # Explicit SHA or URL-encoded ref only: do not guess boundaries of branch names.
    ref, slash, sub=rest.partition('/'); ref=unquote(ref); sub=unquote(sub)
    if not ref or not re.fullmatch(r'[\w./-]+',ref) or any(x in ('','.','..') for x in ref.split('/')): raise Pending('referencia_invalida')
    if sub and any(x in ('','.','..') for x in sub.split('/')): raise Pending('subcaminho_invalido')
    if mode=='blob' and not sub: raise Pending('arquivo_nao_identificado')
    return '/'.join(parts),mode,ref,sub or None

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def validate_token(token):
    token=token.strip()
    if not token or not token.isascii() or any(ord(c)<33 or ord(c)>126 for c in token):
        raise Pending('token_vazio_ou_invalido')
    return token

def api_sync(endpoint, token, params=None, binary=False):
    url=BASE+endpoint
    if params:url+='?'+urlencode(params)
    p=urlsplit(url)
    if p.scheme!='https' or p.netloc!=GIT or not p.path.startswith('/api/v4/') or p.fragment:
        raise Pending('endpoint_nao_permitido')
    req=Request(url,headers={'PRIVATE-TOKEN':token,'Accept':'application/octet-stream' if binary else 'application/json'},method='GET')
    try:
        with build_opener(NoRedirect()).open(req,timeout=60) as r:
            if r.status!=200:raise Pending('HTTP_'+str(r.status))
            data=r.read(256*1024*1024+1)
            if len(data)>256*1024*1024:raise Pending("limite_download")
    except HTTPError as exc:
        code=exc.code;exc.close();raise Pending('HTTP_'+str(code)) from None
    except URLError as exc:
        kind=type(exc.reason).__name__
        raise Pending('TRANSPORTE_'+kind) from None
    if binary:return data
    try:return json.loads(data)
    except (ValueError,UnicodeError):raise Pending('resposta_API_nao_JSON') from None

async def request(ctx,endpoint,token,params=None,binary=False):
    return await asyncio.to_thread(api_sync,endpoint,token,params,binary)

def check_zip(body):
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            if not z.infolist() or len(z.infolist())>20000 or sum(x.file_size for x in z.infolist())>512*1024*1024 or z.testzip() is not None: raise Pending('ZIP_invalido')
    except (zipfile.BadZipFile,RuntimeError,NotImplementedError) as e: raise Pending('ZIP_invalido') from e

async def recover(ctx,url,token=None):
    project,mode,ref,sub=parse_link(url)
    meta=await request(ctx,'projects/'+quote(project,safe=''),token)
    if not isinstance(meta,dict) or meta.get('path_with_namespace')!=project or type(meta.get('id')) is not int: raise Pending('identidade_projeto_nao_confirmada')
    prefix='projects/'+str(meta['id'])+'/repository/'
    if mode=='root': ref=meta.get('default_branch')
    if not ref: raise Pending('referencia_ausente')
    # Branch-containing URLs without a SHA can be ambiguous when a path follows.
    # Resolve only exact default-branch or explicit full SHA; otherwise preserve for review.
    if mode in ('blob','tree') and sub and not re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}',ref):
        # Only explicitly encoded branch separator is unambiguous; default branch alone is not sufficient
        # if another branch shares its prefix. Require a full SHA for paths.
        raise Pending('ref_com_subcaminho_requer_SHA')
    commit=await request(ctx,prefix+'commits/'+quote(ref,safe=''),token)
    sha=commit.get('id') if isinstance(commit,dict) else None
    if not isinstance(sha,str) or not re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}',sha): raise Pending('commit_nao_confirmado')
    if mode=='blob':
        data=await request(ctx,prefix+'files/'+quote(sub,safe='')+'/raw',token,{'ref':sha},True)
        name=Path(sub).name
    else:
        params={'sha':sha}
        if sub: params['path']=sub
        data=await request(ctx,prefix+'archive.zip',token,params,True);check_zip(data)
        name=project.split('/')[-1]+'-'+sha[:12]+'.zip'
    return data,name,{'projeto_id':meta['id'],'commit':sha,'tipo':mode,'versao_original_comprovada':False,'referencia_url_commit':bool(re.fullmatch(r'[0-9a-fA-F]{40}|[0-9a-fA-F]{64}',ref))}
