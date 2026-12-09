#!/usr/bin/env python3
"""Generate navigable indexes from the public manifest; never inspect private files."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALIASES = {
  "2026-1a-in01-17a1091c0e": "01-jogos-digitais",
  "2026-1b-in02-422717550f": "02-sistemas-web",
  "2026-2a-in03-6058ca1b11": "03-machine-learning"
}
MODULES = {
  "01-jogos-digitais": [
    "Módulo 1 — Jogos digitais",
    "2026.1A",
    "Programação de jogos, UX, matemática e negócios."
  ],
  "02-sistemas-web": [
    "Módulo 2 — Sistemas web",
    "2026.1B",
    "Programação web, design de interfaces, matemática e negócios."
  ],
  "03-machine-learning": [
    "Módulo 3 — Machine learning",
    "2026.2A",
    "Aprendizado de máquina e atividades de negócios."
  ]
}
TYPES = {
  "txt": [
    "registro",
    "Registro textual"
  ],
  "zip": [
    "arquivo-compactado",
    "Arquivo compactado"
  ],
  "pdf": [
    "documento",
    "Documento PDF"
  ],
  "docx": [
    "documento-editavel",
    "Documento editável"
  ],
  "jpeg": [
    "imagem",
    "Imagem"
  ],
  "jpg": [
    "imagem",
    "Imagem"
  ],
  "png": [
    "imagem",
    "Imagem"
  ],
  "ipynb": [
    "notebook",
    "Notebook"
  ],
  "py": [
    "codigo",
    "Código Python"
  ],
  "js": [
    "codigo",
    "Código JavaScript"
  ],
  "csv": [
    "dados",
    "Dados CSV"
  ],
  "md": [
    "documento",
    "Documento Markdown"
  ]
}
TITLES = {
  "atividade-ponderada-de-negocios-1": "Atividade ponderada de Negócios 1",
  "atividade-ponderada-de-negocios-2": "Atividade ponderada de Negócios 2",
  "atividade-ponderada-de-negocios-3": "Atividade ponderada de Negócios 3",
  "entrega-da-atividade-da-instrucao-ux": "Entrega da atividade da instrução de UX",
  "projeto-individual-parte-1-exercitando-as-tecnologias-a-serem-utilizad": "Projeto individual, parte 1: tecnologias utilizadas no módulo",
  "atividade-de-ux-reinventando-pong": "Atividade de UX: reinventando Pong",
  "atividade-ponderada-em-sala": "Atividade ponderada em sala",
  "projeto-individual-parte-2-exercitando-logica-de-programacao": "Projeto individual, parte 2: lógica de programação",
  "projeto-individual-parte-3-controles-e-colisoes": "Projeto individual, parte 3: controles e colisões",
  "a-dama-em-apuros-a-representacao-feminina-nos-games": "A dama em apuros: a representação feminina nos games",
  "desafio-01-vetores": "Desafio 01: vetores",
  "projeto-individual-parte-4-entrega-do-projeto": "Projeto individual, parte 4: entrega do projeto",
  "atividade-de-ux-estudo-de-level-design": "Atividade de UX: estudo de level design",
  "desafio-02-funcoes-e-limites": "Desafio 02: funções e limites",
  "atividade-de-ux-criando-huds": "Atividade de UX: criando HUDs",
  "desafio-03-derivadas": "Desafio 03: derivadas",
  "exercicio-de-programacao-entrega-na-semana-6": "Exercício de programação — semana 6",
  "desafio-04-cinematica-unidimensional": "Desafio 04: cinemática unidimensional",
  "atividade-de-ux-em-sala": "Atividade de UX em sala",
  "desafio-05-dinamica": "Desafio 05: dinâmica",
  "exercicio-de-programacao-entrega-na-semana-8": "Exercício de programação — semana 8",
  "aplicando-a-cnv-individualmente-e-nos-grupos": "Aplicando a CNV individualmente e nos grupos",
  "atividade-ponderada-de-design-01-analise-de-interface-e-wireframe": "Atividade ponderada de Design 01: análise de interface e wireframe",
  "atividade-ponderada-de-design-02-guia-de-estilos-e-front-end": "Atividade ponderada de Design 02: guia de estilos e front-end",
  "ponderada-de-programacao-i": "Ponderada de programação I",
  "ponderada-de-programacao-ii": "Ponderada de programação II",
  "ponderada-de-programacao-iii": "Ponderada de programação III",
  "desafio-de-matematica-1": "Desafio de matemática 1",
  "desafio-de-matematica-2": "Desafio de matemática 2",
  "desafio-de-matematica-3": "Desafio de matemática 3",
  "desafio-de-matematica-4": "Desafio de matemática 4",
  "desafio-de-matematica-5": "Desafio de matemática 5",
  "business-exercise-1": "Business exercise 1",
  "business-exercise-2": "Business exercise 2",
  "computing-graded-assignment-1": "Computing graded assignment 1",
  "computing-graded-assignment-2-predictive-model-contest-due-in-week-9": "Computing graded assignment 2: predictive model contest"
}
MARKER = "a50cf61cf38654f98ad2c1a5621a64ab0a0bbea573ce3e5d46b36c2c1ca1ee7e"

def title(s):
    s = re.sub(r'-[0-9a-f]{10}$', '', s)
    return TITLES.get(s, s[:1].upper() + s[1:].replace('-', ' '))

def file_type(p):
    return TYPES.get(Path(p).suffix.lstrip('.').lower(), ('arquivo', 'Arquivo'))

def public_path(relative, h):
    p = Path(relative)
    if len(p.parts) != 6 or p.parts[0] != 'acervo':
        raise ValueError('Caminho de acervo inválido')
    module, unit, activity = p.parts[1:4]
    if not all(re.fullmatch(r'[a-z0-9-]+', x) for x in (module, unit, activity)):
        raise ValueError('Identificador de atividade inválido')
    if not re.fullmatch(r'[0-9a-f]{64}', h) or not re.fullmatch(r'\.[a-z0-9]{1,12}', p.suffix.lower()):
        raise ValueError('Hash ou extensão inválidos')
    return Path('portfolio') / ALIASES.get(module, module) / unit / activity / (file_type(p)[0] + '-' + h[:16] + p.suffix.lower())

def kind(files):
    if all(h == MARKER for _, h in files): return 'Registro em sala'
    if any(not n.endswith('.txt') for n, _ in files): return 'Com anexo'
    return 'Registro textual'

def info(m):
    return MODULES.get(m, (title(m), '—', 'Atividades acadêmicas.'))

def unit_title(u):
    return u.replace('unidade-', 'Unidade ')

def render(approved):
    by = {}
    for p,h in sorted(approved.items()):
        parts = Path(p).parts
        if len(parts) != 5 or parts[0] != 'portfolio' or not all(re.fullmatch(r'[a-z0-9-]+', x) for x in parts[1:4]) or not re.fullmatch(r'[a-z0-9-]+\.[a-z0-9]{1,12}', parts[4]) or not re.fullmatch(r'[0-9a-f]{64}', h):
            raise ValueError('Caminho ou hash inválido no manifesto')
        _,m,u,a,n = parts
        by.setdefault(m, {}).setdefault(u, {}).setdefault(a, []).append((n,h))
    def rows(m):
        return [(u,a,by[m][u][a]) for u in sorted(by[m]) for a in sorted(by[m][u])]
    all_rows = [x for m in sorted(by) for x in rows(m)]
    docs = {}
    def put(path, lines):
        docs[path] = '\n'.join(lines) + '\n'
    root_lines = ['# Catálogo de atividades','','[← Portfólio principal](../README.md)','','Navegue por módulo, unidade e atividade. Os nomes dos arquivos indicam o formato; o identificador curto preserva a rastreabilidade.','',f'**{len(all_rows)} atividades catalogadas · {len(approved)} arquivos · {sum(kind(x[2]) == "Registro em sala" for x in all_rows)} registros apenas de realização em sala.**','','| Módulo | Período | Atividades | Arquivos |','| --- | --- | ---: | ---: |']
    for m in sorted(by):
        rr = rows(m)
        root_lines.append(f'| [{info(m)[0]}]({m}/README.md) | {info(m)[1]} | {len(rr)} | {sum(len(x[2]) for x in rr)} |')
    root_lines += ['', '**Como interpretar:** “Com anexo” significa que há pelo menos um arquivo não textual; “Registro textual” não garante que a entrega integral esteja disponível; “Registro em sala” é uma confirmação curta, não uma solução.','','O catálogo descreve o material publicado, não a totalidade das atividades realizadas. Consulte [o manifesto](manifest.json) para os hashes de integridade.']
    put('portfolio/README.md', root_lines)
    for m in sorted(by):
        rr = rows(m)
        label,period,desc = info(m)
        ml = [f'# {label}','','[← Todos os módulos](../README.md)','',f'**Período:** {period} · **{len(rr)} atividades** · **{sum(len(x[2]) for x in rr)} arquivos**','',desc,'','| Unidade | Atividade | Material | Arquivos |','| --- | --- | --- | ---: |']
        for u,a,files in rr:
            ml.append(f'| [{unit_title(u)}]({u}/README.md) | [{title(a)}]({u}/{a}/README.md) | {kind(files)} | {len(files)} |')
        put(f'portfolio/{m}/README.md', ml)
        for u in sorted(by[m]):
            ul = [f'# {unit_title(u)} — {label}','','[← Módulo](../README.md) · [Todos os módulos](../../README.md)','','| Atividade | Material | Arquivos |','| --- | --- | ---: |']
            for a in sorted(by[m][u]):
                files = by[m][u][a]
                ul.append(f'| [{title(a)}]({a}/README.md) | {kind(files)} | {len(files)} |')
                al = [f'# {title(a)}','',f'[← {unit_title(u)}](../README.md) · [Módulo](../../README.md) · [Catálogo](../../../README.md)','',f'**{label}** · {unit_title(u)} · {kind(files)}','','## Materiais disponíveis','','| Arquivo | Tipo |','| --- | --- |']
                for n,h in files:
                    desc_file = 'Registro de realização em sala (sem entrega anexada neste arquivo)' if h == MARKER else file_type(n)[1]
                    al.append(f'| [{n}]({n}) | {desc_file} |')
                al += ['', 'Os arquivos são preservados como publicados; os nomes descrevem o formato, não uma validação do conteúdo ou da versão original. Os hashes completos constam no [manifesto](../../../manifest.json).']
                put(f'portfolio/{m}/{u}/{a}/README.md', al)
            put(f'portfolio/{m}/{u}/README.md', ul)
    return docs

def generate(root=ROOT):
    manifest = root/'portfolio'/'manifest.json'
    data = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {'arquivos':{}}
    docs = render(data['arquivos'])
    for path, content in docs.items():
        out = root/path
        if any(p.is_symlink() for p in (out,*out.parents) if p != root.parent):
            raise ValueError('Symlink rejeitado no catálogo')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content, encoding='utf-8')
    return docs

if __name__ == '__main__':
    print(f'{len(generate())} páginas de navegação geradas.')
