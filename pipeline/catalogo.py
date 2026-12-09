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
NOTES = {
  "78f6b4d6f2": [
    "Design Sprint e MVP de caronas",
    "Explica imersão, ideação, seleção, prototipagem e teste. Propõe matching de caronas por compatibilidade de rotas e horários.",
    "Design Sprint, MVP e proposta de valor.",
    "Proposta conceitual; não há implementação ou teste de usuários demonstrado."
  ],
  "c0bfe24971": [
    "Ideação de UX",
    "O registro identifica duas atividades em sala: controle remoto e Crazy 8.",
    "Ideação e Crazy 8.",
    "Duas imagens anexadas; associação individual e conteúdo visual ainda não conferidos."
  ],
  "7874efe43c": [
    "Exercício do peixe",
    "Entrega inicial de programação de jogos; o ZIP contém index.html, peixe.js, Phaser e imagens.",
    "JavaScript, HTML e Phaser (estrutura do ZIP).",
    "Arquivos do exercício presentes; execução não verificada."
  ],
  "be1869fdc8": [
    "Reinventando Pong",
    "O registro identifica concept art, tela digital e relatório para uma releitura de Pong.",
    "Design de jogos e prototipagem visual.",
    "Três PDFs publicados; correspondência individual com os itens ainda não verificada."
  ],
  "04875071e3": [
    "Classificação de eleitores",
    "Implementa classificação de dois exemplos por idade usando if/else e operadores lógicos.",
    "JavaScript, condicionais, operadores lógicos.",
    "Código presente; não é uma implementação jurídica validada e os casos de fronteira não foram testados."
  ],
  "01e105dfd1": [
    "Exercício do pássaro",
    "Anima um pássaro em movimento diagonal, invertendo direção nos limites da cena; usa estados booleanos e loop no eixo vertical.",
    "HTML, JavaScript, Phaser, spritesheets e game loop.",
    "Código e recursos gráficos no ZIP; execução não realizada."
  ],
  "ef3af4d629": [
    "Jogo do alien",
    "A entrega relata alteração do cenário e obstáculos, substituição de voo por salto e plataforma lunar que desaparece ao pousar.",
    "Programação de jogos, controles e colisões; HTML e recursos gráficos.",
    "Arquivo do jogo presente; mecânicas relatadas não foram executadas."
  ],
  "97b145e9e0": [
    "Representatividade e desigualdade",
    "Reflexão escrita sobre desigualdade de oportunidades e a possibilidade de ampliar acesso por meio da tecnologia.",
    "Análise crítica e comunicação escrita.",
    "Texto disponível; estatísticas citadas não foram verificadas nesta auditoria."
  ],
  "0c1dd5dc00": [
    "Vetores",
    "Desafio de vetores registrado como realizado em sala.",
    "Matemática: vetores.",
    "Somente registro; solução não disponível."
  ],
  "c882c4055b": [
    "Hard Trial",
    "Jogo de sobrevivência com plataformas flutuantes, inimigos e movimentação lateral e salto. O ZIP contém cenas inicial, jogo e game over, configuração e sprites.",
    "JavaScript, HTML, Phaser, arquitetura por cenas e recursos 2D.",
    "Código e assets presentes. A entrega relata dificuldade com spritesheets; sem teste de execução ou nota verificada."
  ],
  "20a08563d0": [
    "Estudo de level design",
    "Entrega vinculada ao estudo de design de níveis, com documento editável e versão PDF.",
    "Level design.",
    "Arquivos presentes; conteúdo dos documentos ainda não inspecionado."
  ],
  "7640317e7c": [
    "Funções e limites",
    "Desafio de funções e limites registrado como realizado em aula.",
    "Matemática: funções e limites.",
    "Somente registro; solução não disponível."
  ],
  "e3101d7ac4": [
    "Criação de HUD",
    "Analisa a HUD de Cyberpunk 2077 e descreve prototipagem no Figma, priorização de informações e redução de poluição visual.",
    "Figma, hierarquia de informação, design de interfaces e HUD.",
    "Reflexão, PDF e imagem disponíveis; não comprova implementação funcional."
  ],
  "957085a1fb": [
    "Estratégia do Oceano Azul",
    "Discute não clientes, matriz ERRC e exemplos de diferenciação empresarial, incluindo Embraer e TOTVS.",
    "Estratégia competitiva, ERRC e proposta de valor.",
    "Análise escrita; dados comerciais citados não foram verificados."
  ],
  "afd61f6c8e": [
    "Derivadas",
    "Desafio de derivadas registrado como feito.",
    "Matemática: derivadas.",
    "Somente registro; solução não disponível."
  ],
  "019c2d208b": [
    "Lista de JavaScript 01",
    "Lista com explicações sobre escopo, truthiness, switch, arrays, herança, sobrescrita e correção de funções.",
    "JavaScript, estruturas de dados e orientação a objetos.",
    "Documento Markdown com exemplos e respostas; correção e execução não verificadas."
  ],
  "986cb72ff1": [
    "Cinemática unidimensional",
    "Desafio de cinemática registrado como realizado em sala.",
    "Física: cinemática.",
    "Somente registro; solução não disponível."
  ],
  "7d4f687b52": [
    "UX em sala",
    "Atividade de UX registrada como realizada em sala.",
    "UX.",
    "Somente registro; material produzido não disponível."
  ],
  "d9b118306d": [
    "Gestão iterativa de riscos",
    "Relaciona gestão de riscos ao Scrum e ao projeto Masterclass, relatando KPIs por sprint e playtests.",
    "Scrum, gestão de riscos, KPIs e testes com usuários.",
    "Reflexão disponível; KPIs são metas relatadas, não resultados independentes."
  ],
  "6338087b9b": [
    "Dinâmica",
    "Desafio de dinâmica registrado como realizado em sala.",
    "Física: dinâmica.",
    "Somente registro; solução não disponível."
  ],
  "252e9a1365": [
    "Lista de JavaScript 02",
    "Lista comentada com expressões booleanas, loops, análise de crédito e regras de frete.",
    "JavaScript, lógica, estruturas de controle e regras de negócio.",
    "Documento Markdown presente; execução e correção não verificadas."
  ],
  "ae88c0dc7c": [
    "Negócios — atividade 1",
    "Atividade de negócios registrada como realizada em sala.",
    "Negócios.",
    "Somente registro; entrega não disponível."
  ],
  "8cd371cf78": [
    "Comunicação não violenta",
    "Aplica contexto, sentimentos, necessidades e pedidos a um caso de colaboração em equipe e transparência nas entregas.",
    "CNV, comunicação e gestão de equipe.",
    "Reflexão escrita; não constitui avaliação independente dos envolvidos."
  ],
  "60424729f0": [
    "Análise de interface e wireframe",
    "O registro aponta para a atividade de análise de interface e seu repositório.",
    "Design de interface e wireframes.",
    "Somente links na resposta; artefatos não recuperados neste portfólio."
  ],
  "0ce2319938": [
    "Programação web I",
    "Registro de exercício em sala com referência à atividade e ao repositório.",
    "Programação web (tema da atividade).",
    "Somente links na resposta; código não disponível neste portfólio."
  ],
  "fe284494ec": [
    "Matemática — desafio 1",
    "Desafio registrado como realizado em sala.",
    "Matemática.",
    "Somente registro; solução não disponível."
  ],
  "ed514d267f": [
    "Portfólio front-end e guia de estilos",
    "Página pessoal com seções de formação, projetos e habilidades, navegação responsiva, abas, animações e validação de campos.",
    "HTML, CSS e JavaScript; design responsivo.",
    "HTML identificado no ZIP; o original contém endereço de e-mail e requer revisão antes de republicação descompactada. Guia e vídeo mencionados, não conferidos."
  ],
  "d225ffc715": [
    "Negócios — atividade 2",
    "Atividade registrada como realizada em sala.",
    "Negócios.",
    "Somente registro; entrega não disponível."
  ],
  "1396bb2224": [
    "Matemática — desafio 2",
    "Desafio registrado como realizado em sala.",
    "Matemática.",
    "Somente registro; solução não disponível."
  ],
  "6a40b71fcf": [
    "Programação web II",
    "Registro aponta para branch individual em snapshot de projeto coletivo de sistema de provas. O ZIP inclui documentação, protótipos, imagens e arquivos de equipe.",
    "Sistemas web, documentação e modelagem (estrutura do arquivo).",
    "Contribuição individual não isolada; não extrair o projeto coletivo integral nem atribuí-lo a uma única pessoa."
  ],
  "68aeb8672a": [
    "Matemática — desafio 3",
    "Desafio registrado como realizado em sala.",
    "Matemática.",
    "Somente registro; solução não disponível."
  ],
  "97456f4ef7": [
    "Matemática — desafio 4",
    "Desafio registrado como realizado em sala.",
    "Matemática.",
    "Somente registro; solução não disponível."
  ],
  "f6059292e7": [
    "Programação web III",
    "O registro identifica folha de ponderada em sala; o ZIP contém dois PDFs.",
    "Programação web (tema da atividade).",
    "Duas folhas em PDF; não há código identificado no ZIP e os PDFs não foram lidos."
  ],
  "63f9dd76b6": [
    "Matemática — desafio 5",
    "Desafio registrado como realizado em sala.",
    "Matemática.",
    "Somente registro; solução não disponível."
  ],
  "d2e98c441b": [
    "Business exercise 1",
    "Registro de entrega de atividade de negócios em PDF.",
    "Negócios.",
    "PDF disponível; conteúdo ainda não inspecionado."
  ],
  "2c77a8a765": [
    "Computing graded assignment 1",
    "Atividade de computação registrada como realizada em sala.",
    "Computação e machine learning (contexto do módulo).",
    "Somente registro; solução não disponível."
  ],
  "79da01af72": [
    "Business exercise 2",
    "Registro de entrega de atividade de negócios da semana 7.",
    "Negócios.",
    "PDF disponível; conteúdo ainda não inspecionado."
  ],
  "c5357d750f": [
    "Predição probabilística de resultados de partidas",
    "Notebook de competição Kaggle prevê classes A/D/H, combina regressão logística com gradient boosting e implementa verificações de hashes, versões e probabilidades.",
    "Python, NumPy, pandas, scikit-learn, engenharia de atributos, soft labels e ensemble.",
    "Notebook e CSVs presentes; o código declara 3.419 linhas de treino e 1.725 de teste. Não foram reexecutados nem confirmados posição, score ou regras de uso dos dados."
  ]
}
SEMANTIC_NAMES = {
  "78f6b4d6f2/13e0ca7d52380403": "resposta-academica",
  "c0bfe24971/2bbd0f1978f63609": "registro-visual-ideacao-ux",
  "c0bfe24971/aa51442cb7828217": "registro-visual-ideacao-ux",
  "c0bfe24971/338e199d99c989c6": "referencias-entrega",
  "7874efe43c/2116a200481c8e1d": "exercicio-peixe-phaser",
  "7874efe43c/c0ddcb52b82c315d": "registro-visual-exercicio-peixe",
  "7874efe43c/23c37ff22931782c": "referencias-entrega",
  "be1869fdc8/0a2d62fdef89b967": "documento-releitura-pong",
  "be1869fdc8/18ff78854f2094aa": "documento-releitura-pong",
  "be1869fdc8/88e314b6119409b2": "documento-releitura-pong",
  "be1869fdc8/41b0aab925521dab": "referencias-entrega",
  "04875071e3/7973092363be4d50": "classificacao-eleitores-javascript",
  "04875071e3/06ca32eb5eb2db28": "referencias-entrega",
  "01e105dfd1/8ce259be0efc8986": "exercicio-passaro-phaser",
  "01e105dfd1/71fa7f1e684ae512": "referencias-entrega",
  "ef3af4d629/e19dcf0aec5cc2db": "jogo-alien",
  "ef3af4d629/beece68ce3792b50": "resposta-academica",
  "97b145e9e0/17e27fbd7af82b10": "resposta-academica",
  "0c1dd5dc00/8e70c2d7d9f23064": "registro-realizacao",
  "c882c4055b/b2b84c6ce1a7426d": "hard-trial-jogo",
  "c882c4055b/ee6accedc8ae02fd": "resposta-academica",
  "20a08563d0/54c9f134f8ebcb66": "estudo-level-design",
  "20a08563d0/87292fc9610e4581": "estudo-level-design-editavel",
  "20a08563d0/321772dcc216d98e": "referencias-entrega",
  "7640317e7c/51aaa02a872faae9": "registro-realizacao",
  "e3101d7ac4/5eb243519edf63c1": "atividade-hud",
  "e3101d7ac4/1d731517c236aee3": "registro-visual-hud",
  "e3101d7ac4/31bbe7dfbf589ccf": "resposta-academica",
  "957085a1fb/5fa8e19addc81700": "resposta-academica",
  "afd61f6c8e/5cf855d448925597": "registro-realizacao",
  "019c2d208b/10b7d552ef0d82e2": "lista-javascript-01",
  "019c2d208b/9edab50596e8feac": "referencias-entrega",
  "986cb72ff1/a50cf61cf38654f9": "registro-realizacao",
  "7d4f687b52/a50cf61cf38654f9": "registro-realizacao",
  "d9b118306d/2cc1ba89f7275e32": "resposta-academica",
  "6338087b9b/a50cf61cf38654f9": "registro-realizacao",
  "252e9a1365/03d54d341f1b48b5": "lista-javascript-02",
  "252e9a1365/3c705328841094bf": "referencias-entrega",
  "ae88c0dc7c/a50cf61cf38654f9": "registro-realizacao",
  "8cd371cf78/ed3b9cadf44d56dc": "resposta-academica",
  "60424729f0/181338ca6484b1f1": "referencias-entrega",
  "0ce2319938/52f053a25bfb2943": "referencias-entrega",
  "fe284494ec/a50cf61cf38654f9": "registro-realizacao",
  "ed514d267f/4ca3c92281c768ca": "portfolio-front-end",
  "ed514d267f/a10d05b091b6678b": "referencias-entrega",
  "d225ffc715/a50cf61cf38654f9": "registro-realizacao",
  "1396bb2224/a50cf61cf38654f9": "registro-realizacao",
  "6a40b71fcf/c8dee39d73350811": "snapshot-projeto-coletivo",
  "6a40b71fcf/3e2b5ebe749f3db9": "referencias-entrega",
  "68aeb8672a/a50cf61cf38654f9": "registro-realizacao",
  "97456f4ef7/a50cf61cf38654f9": "registro-realizacao",
  "f6059292e7/1c81ad64fcedc9b2": "folhas-ponderada-programacao-iii",
  "f6059292e7/01635e0ebaecdabd": "referencias-entrega",
  "63f9dd76b6/a50cf61cf38654f9": "registro-realizacao",
  "d2e98c441b/392716db5ca366d3": "business-exercise-01",
  "d2e98c441b/65a64a606d21a9d0": "referencias-entrega",
  "2c77a8a765/a50cf61cf38654f9": "registro-realizacao",
  "79da01af72/f0f89a3574f29444": "business-exercise-02",
  "79da01af72/5ddf7844525ee86f": "referencias-entrega",
  "c5357d750f/b0111198660dab33": "competicao-preditiva-kaggle",
  "c5357d750f/daa0eac8ca79232e": "referencias-entrega"
}
PRESENCE = set(["0c1dd5dc00","7640317e7c","afd61f6c8e","986cb72ff1","7d4f687b52","6338087b9b","ae88c0dc7c","fe284494ec","d225ffc715","1396bb2224","68aeb8672a","97456f4ef7","63f9dd76b6","2c77a8a765"])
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
    return Path('portfolio') / ALIASES.get(module, module) / unit / activity / (SEMANTIC_NAMES.get(activity[-10:] + '/' + h[:16], file_type(p)[0]) + '-' + h[:16] + p.suffix.lower())

def kind(files):
    if all(h == MARKER or n.startswith('registro-realizacao-') for n, h in files): return 'Registro em sala'
    if any(not n.endswith('.txt') for n, _ in files): return 'Com anexo'
    return 'Registro textual'

def info(m):
    return MODULES.get(m, (title(m), '—', 'Atividades acadêmicas.'))

def unit_title(u):
    return u.replace('unidade-', 'Unidade ')

def render(approved, derived=None):
    derived = derived or {}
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
                note = NOTES.get(a[-10:])
                if note:
                    al[-3:-3] = ['## Problema e solução', '', note[1], '', '**Tecnologias e competências:** ' + note[2], '', '**Evidência e limites:** ' + note[3], '']
                for n,h in files:
                    desc_file = 'Registro de realização em sala (sem entrega anexada neste arquivo)' if h == MARKER or n.startswith('registro-realizacao-') else file_type(n)[1]
                    al.append(f'| [{n}]({n}) | {desc_file} |')
                prefix = f'portfolio/{m}/{u}/{a}/'
                sources = sorted(p[len(prefix):] for p in derived if p.startswith(prefix))
                if sources:
                    al += ['', '## Código e materiais extraídos', '', 'Cópias verificáveis dos membros do ZIP; consulte o manifesto para a origem.']
                    al += ['- [' + p + '](' + p + ')' for p in sources]
                al += ['', 'Os arquivos são preservados como publicados; os nomes descrevem o formato, não uma validação do conteúdo ou da versão original. Os hashes completos constam no [manifesto](../../../manifest.json).']
                put(f'portfolio/{m}/{u}/{a}/README.md', al)
            put(f'portfolio/{m}/{u}/README.md', ul)
    return docs

def generate(root=ROOT):
    manifest = root/'portfolio'/'manifest.json'
    data = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {'arquivos':{}}
    docs = render(data['arquivos'], data.get('derivados', {}))
    for path, content in docs.items():
        out = root/path
        if any(p.is_symlink() for p in (out,*out.parents) if p != root.parent):
            raise ValueError('Symlink rejeitado no catálogo')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content, encoding='utf-8')
    return docs

if __name__ == '__main__':
    print(f'{len(generate())} páginas de navegação geradas.')
