# Handoff — 2026-11-30 — youtube-bombando: seção 24 h, abas e próxima aba de sugestões

## Projeto e escopo
youtube-bombando, raiz ~/projetos/youtube-bombando. O Nei pediu a busca separada das últimas 24 h (feita na v1.6.1), abas no topo do painel (v1.7.1) e agora "no topo, sugestões ou uma aba sugerindo os vídeos que eu poderia fazer". Regras do projeto: Python padrão, sem API, coleta só por yt-dlp, testes offline com fixtures.

## Objetivo atual
Nova aba de sugestões de vídeos para o Nei fazer. Pronta quando: aparece no painel, é montada a partir dos dados já coletados (sem API nem modelo), tem teste offline e foi conferida no navegador.

## Estado aceito
- [confirmed] Busca "enviados hoje" por views (sp=CAMSAggC), achado_24h e prioridade no detalhe — `bombando/fonte.py`, `bombando/coleta.py`, `bombando/detalhe.py` — evidência: commit 0dc6de3
- [confirmed] Abas no topo do painel (Bombando 24 h, 24 h completa, completo, mais quentes, já fiz, ocultei, dicas) — `bombando/painel.py` — evidência: commit fc0b6f8
- [confirmed] Outra sessão publicou depois a 1.8.1 (três rodadas por dia, Bombando 48 h, inscritos, painel enxuto) — evidência: commits cebbd98, a5bd8b6, 2e82bc3

## Proposto / tentado, não confirmado
- nenhum

## Decisões
- Busca de 24 h ordenada por views, não por relevância — devolve views na própria busca (testado em 27/11).
- Sugestões sem modelo nem API: heurística sobre assuntos em alta, vídeos que furaram a bolha e vídeos de 24/48 h ainda não marcados.

## Não fazer (restrições e travas)
- Sem pip, API ou chaves; coleta só por subprocesso yt-dlp — fonte: `CLAUDE.md`
- Testes sempre offline com fixtures — fonte: `CLAUDE.md`
- Não versionar banco, logs nem o painel gerado — fonte: `CLAUDE.md`
- Commits com autor inematds; push é a publicação — fonte: ~/.claude/CLAUDE.md

## Arquivos alterados
- `bombando/painel.py` — abas e seção de 24 h (depois reescrito em parte pela 1.8.1)
- `bombando/metricas.py`, `bombando/fonte.py`, `bombando/coleta.py`, `bombando/detalhe.py`, `bombando/rodada.py`, `bombando/banco.py` — busca e nota de 24 h
- `tests/test_rodada_fixtures.py`, `tests/fixtures/buscas24h.json` — testes novos
- Fora do projeto: nenhum

## Memória e regras duráveis tocadas
- nenhuma

## Verificação
- Rodado (27/11): `python3 -m unittest discover -s tests` → 38 testes ok
- Rodado (27/11): rodada real do timer às 07:15 → 17 nichos, 246 novos, 250 fotos, 5 erros; 103 vídeos na seção de 24 h
- Rodado (27/11): agent-browser em http://127.0.0.1:8795 → abas trocando seções, "Já fiz" listando o vídeo marcado, sem rolagem lateral em 390 px
- Não rodado: testes depois da 1.8.1 — feitos por outra sessão

## Estado em execução
- Processos em segundo plano: nenhum
- Servidores / portas: painel em http://127.0.0.1:8795 (youtube-bombando-painel.service)
- Worktrees / branches abertos: nenhum

## Perguntas abertas e adiados
- Aberta: marcações iguais em qualquer navegador e editar nichos pelo painel — sugeridas em 27/11, sem resposta.

## Pela metade
- Aba de sugestões — parou em: pedido recebido em 30/11 — falta: implementar, testar e publicar.

## Próxima ação exata
Ler o `bombando/painel.py` atual (1.8.1) e implementar a aba "Sugestões" com teste offline; commit e push depois de conferir no navegador.

## Mapa de retomada
- `bombando/painel.py` — onde ficam as abas
- `bombando/metricas.py` — notas, assuntos e furaram_bolha
- `CHANGELOG.md` — o que mudou na 1.8.1
- `tests/test_rodada_fixtures.py` — testes de painel

## Perguntas-teste
1. Qual é a tarefa atual e o critério de pronto? → aba de sugestões de vídeos, sem API, com teste e conferida no navegador — fonte: só nesta conversa — chave: `sugest`
2. Qual foi a última decisão e por quê? → busca de 24 h por views, porque traz as views na busca — fonte: commit 0dc6de3 — chave: `CAMSAggC`
3. O que não pode mudar? → sem API nem pip, coleta só por yt-dlp — fonte: `CLAUDE.md` — chave: `yt-dlp`
4. O que está pela metade? → a aba de sugestões — fonte: só nesta conversa — chave: `sugest`
5. Qual é a próxima ação, por quê, e ela precisa de aprovação? → implementar a aba no painel.py; não precisa, é código local com push autorizado pelo fluxo — fonte: `CLAUDE.md` — chave: `painel.py`

## Checagem de compartilhamento
- Sem segredos, tokens, cookies, dados pessoais ou endpoints privados: sim


<!-- handoff-estado:inicio -->
## Estado gravado pelo script (não editar)

Gravado por handoff-grava.py no momento do handoff. `--conferir` compara com o projeto agora.

- commit: 2e82bc31eb3d5e76d6bf2e484c82c932d28d00ef · branch: main
- arquivos sujos fora de handoffs/: 0
- `bombando/fonte.py` · sha256:c422f9266748 · citado
- `bombando/coleta.py` · sha256:b5d9502ed27b · citado
- `bombando/detalhe.py` · sha256:c9ae69f2560a · citado
- `bombando/painel.py` · sha256:95c28fa125c7 · citado
- `CLAUDE.md` · sha256:2839d5547f82 · citado
- `bombando/metricas.py` · sha256:2dc04e604866 · citado
- `bombando/rodada.py` · sha256:f0bd1a61694a · citado
- `bombando/banco.py` · sha256:3655efacb8c4 · citado
- `tests/test_rodada_fixtures.py` · sha256:da2d8e176c37 · citado
- `tests/fixtures/buscas24h.json` · sha256:af05e84eb55a · citado
- `CHANGELOG.md` · sha256:a60efd8e8b8e · citado
<!-- handoff-estado:fim -->
