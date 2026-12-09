# Coleta e publicação do portfólio

Infraestrutura reprodutível para organizar e atualizar um acervo de produções acadêmicas individuais. A coleta usa a interface autenticada do Adalove e, quando autorizado, downloads das entregas e API de leitura do GitLab.

## Estrutura

```text
pipeline/       # inventário, coleta, API, organização e proteção de publicação
tests/          # testes offline
portfolio/      # produções publicadas e catálogo navegável
acervo/         # acervo local, ignorado pelo Git
revisao/        # metadados, baseline, relatórios e histórico local, ignorados
```

## Reprodução em Linux

Requisitos: Python 3.10+, Git, Chromium/Playwright e acesso autorizado à conta institucional. `make setup` instala o ambiente e o navegador; alternativamente use `make atualizar PYTHON=/caminho/da/venv/bin/python`. O perfil persistente fica fora do repositório (`~/.adalove-acervo/perfil`); a origem bruta fica em `~/inteli-academic-portfolio-autonomo`. Não compartilhe cookies ou tokens.

```bash
make setup
make test
make atualizar-gitlab
```

O comando abre o navegador para login manual se necessário, inventaria somente turmas fechadas, confirma o ícone de cadeado e a identidade de cada turma, percorre Notas, exclui ARTs, Beecrowd e títulos coletivos/ambíguos novos, recupera respostas e links novos, e consolida por SHA-256. Para novas atividades, o filtro por título não comprova autoria individual; mantenha a revisão antes de publicação. Mudanças na interface ou evidência insuficiente interrompem o fluxo. A coleta não envia respostas nem altera registros acadêmicos. O token `read_api` é solicitado localmente e não persistido.

- `make atualizar`: sem token; links GitLab novos ficam pendentes até uma execução com token.
- `make consolidar`: reconstrói o índice e acrescenta arquivos a partir da última coleta completa local, sem rede; não revalida fechamento ao vivo.
- `make verificar-publicacao`: verifica a lista de caminhos da infraestrutura rastreados e histórico; não substitui revisão de segredos, licenças ou autoria.

Ao atualizar uma instalação existente, a baseline privada preserva as atividades anteriormente consolidadas, inclusive pendências encerradas. Novas turmas fechadas e novas atividades são descobertas dinamicamente. Conteúdo existente não é sobrescrito; relatórios anteriores são mantidos. Não há remoção automática. A reconstrução depende do acesso aos serviços e da disponibilidade das fontes; commits GitLab recuperados por referência mutável não comprovam a versão original da entrega. Guarde o acervo bruto e `revisao/` em backup privado; um clone público não contém os arquivos pessoais nem a baseline.

## Publicação

O repositório público contém materiais promovidos, infraestrutura e documentação; o acervo bruto e os relatórios locais são excluídos. Para promover um arquivo específico já revisado e autorizado, execute `python3 pipeline/promover.py acervo/<caminho-do-arquivo> --confirmo-autoria-e-divulgacao`, confira o conteúdo e adicione somente o arquivo promovido e `portfolio/manifest.json` ao Git. O manifesto vincula o arquivo publicável ao SHA-256 consolidado. Antes de publicar trabalhos, verifique autorização institucional, direitos de terceiros e dados pessoais. O pipeline não publica automaticamente. CI executa apenas testes offline, nunca autenticação acadêmica ou coleta.

## Coleta ampliada de turmas fechadas (experimental)

Para incluir também atividades coletivas/ambíguas, Beecrowd e turmas de pensamento computacional no **acervo privado**, execute:

```bash
.venv/bin/python pipeline/atualizar.py atualizar --token --todas-fechadas
```

O modo ampliado tenta novamente pendências e inclui todas as categorias das turmas fechadas confirmadas; não acessa turmas abertas e não comprova participação, conclusão ou autoria por título. Atividades sem material permanecem pendentes. Para reconsolidar com o mesmo escopo use `consolidar --todas-fechadas`. Nenhuma publicação é automática. A consolidação rejeita regressões de atividades, arquivos e links em relação à baseline e ao último relatório local; não restaura material ausente por si só.

## Atualizar a navegação

Os nomes públicos são normalizados por módulo e tipo de arquivo; os identificadores de atividade e de conteúdo permanecem para evitar colisões. Após promover novos arquivos, execute `make catalogo`, revise os índices gerados, faça `git add -- portfolio/` e execute `make verificar-publicacao`. Os caminhos anteriores estão registrados no manifesto e o verificador confere a correspondência com os arquivos atuais. Os índices não comprovam autoria nem conteúdo de anexos.

## Materiais derivados

O manifesto registra em `derivados` a origem exata de cada membro ZIP publicado em `codigo-fonte/`. O verificador compara os bytes com o ZIP original. A promoção de novos originais continua exigindo revisão; a extração não constitui autorização de redistribuição de conteúdo coletivo, dependências ou dados.
