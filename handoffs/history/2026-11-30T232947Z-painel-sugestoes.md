# Handoff — 2026-11-30 — youtube-bombando: aba Sugestões para fazer (1.9.1) entregue

## Projeto e escopo
youtube-bombando, raiz ~/projetos/youtube-bombando. Pedido: "no topo, sugestões ou uma aba sugerindo os vídeos que eu poderia fazer".

## Objetivo atual
Entregue: aba "Sugestões para fazer", primeira e padrão, sem IA nem API.

## Estado aceito
- [confirmed] Função `sugestoes` em `bombando/metricas.py` e a aba em `bombando/painel.py` — evidência: commit dbb57e3
- [confirmed] CHANGELOG, VERSION 1.9.1 e READMEs EN/ES — evidência: commit 004761a

## Proposto / tentado, não confirmado
- nenhum

## Decisões
- Pauta = vídeo com × canal ≥ 2 ou sinal de conteúdo, título com palavra da busca do nicho; termo em alta que não repete o nicho; até 3 por nicho, 12 no painel — motivo: tirar ruído da busca e termos genéricos.

## Não fazer (restrições e travas)
- Sem pip, API ou chaves; testes offline — fonte: `CLAUDE.md`

## Arquivos alterados
- `bombando/metricas.py`, `bombando/painel.py`, `tests/test_metricas.py`, `tests/test_rodada_fixtures.py`, `README.md`, `README.en.md`, `README.es.md`, `CHANGELOG.md`, `VERSION`
- Fora do projeto: nenhum

## Memória e regras duráveis tocadas
- nenhuma

## Verificação
- Rodado: `python3 -m unittest discover -s tests` → 47 testes ok
- Rodado: `python3 bombando/rodada.py --so-painel` → 38 pautas; agent-browser em http://127.0.0.1:8795 → aba padrão "Sugestões para fazer" com 12 cartões

## Estado em execução
- Processos em segundo plano: nenhum
- Servidores / portas: painel em http://127.0.0.1:8795
- Worktrees / branches abertos: nenhum

## Perguntas abertas e adiados
- Aberta: marcações iguais em qualquer navegador e editar nichos pelo painel — sem resposta.

## Pela metade
- nada

## Próxima ação exata
Nenhuma obrigatória; esperar o retorno do Nei sobre a qualidade das pautas.

## Mapa de retomada
- `bombando/metricas.py` — função sugestoes
- `bombando/painel.py` — aba e cartão

## Perguntas-teste
1. Qual é a tarefa atual e o critério de pronto? → aba de sugestões, entregue — fonte: commit dbb57e3 — chave: `sugest`
2. Qual foi a última decisão e por quê? → filtrar título pela busca do nicho e termos genéricos — fonte: `README.md` — chave: `nicho`
3. O que não pode mudar? → sem API nem pip — fonte: `CLAUDE.md` — chave: `API`
4. O que está pela metade? → nada — fonte: commit 004761a — chave: `nada`
5. Qual é a próxima ação, por quê, e ela precisa de aprovação? → nenhuma obrigatória — fonte: commit 004761a — chave: `nenhuma`

## Checagem de compartilhamento
- Sem segredos, tokens, cookies, dados pessoais ou endpoints privados: sim


<!-- handoff-estado:inicio -->
## Estado gravado pelo script (não editar)

Gravado por handoff-grava.py no momento do handoff. `--conferir` compara com o projeto agora.

- commit: 004761a68a3267e473d32356a96152e01f1a5094 · branch: main
- arquivos sujos fora de handoffs/: 0
- `bombando/metricas.py` · sha256:4b84346fd0e1 · citado
- `bombando/painel.py` · sha256:81e680a8a746 · citado
- `CLAUDE.md` · sha256:2839d5547f82 · citado
- `tests/test_metricas.py` · sha256:f5466139f229 · citado
- `tests/test_rodada_fixtures.py` · sha256:b466813d34d0 · citado
- `README.md` · sha256:4dfe973bb719 · citado
- `README.en.md` · sha256:f810038f52a6 · citado
- `README.es.md` · sha256:b6239936152a · citado
- `CHANGELOG.md` · sha256:0f00dd521118 · citado
- `VERSION` · sha256:0ab4fa190ca1 · citado
<!-- handoff-estado:fim -->
