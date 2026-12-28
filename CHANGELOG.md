# Changelog

## 1.12.1 — 2026-12-28

- Três nichos de robótica (19 no total): “humanoides” (o antigo “robôs humanoides”, com histórico mantido e busca nova, `robô humanoide`, que traz menos ruído), “treinamento de robôs” (`how robots learn`) e “educação em robótica” (`robotics for kids`).

## 1.11.1 — 2026-12-22

- “Já fiz” gravado no servidor: `python3 -m bombando.marcas feito <id> --projeto <slug> --url <guia>` (também `oculto`, `tirar`, `listar`) grava em `dados/marcas.json` e regenera o painel. A marca vale em qualquer navegador, tira a pauta das Sugestões e mostra o projeto na aba “Já fiz”. A marca do navegador continua vencendo.

## 1.10.1 — 2026-11-30

- Regra do canal pequeno: canal com menos de 50 mil inscritos só aparece (em todas as abas e nas pautas) se o vídeo passar de 100 mil views. Configurável em `canal_pequeno_inscritos` e `canal_pequeno_min_views`.

## 1.9.1 — 2026-11-30

- Aba “Sugestões para fazer”, a primeira do painel: até 12 pautas de vídeos em que o assunto puxou as views, com o motivo, o termo em alta e vídeos de referência. Sem IA nem API; “Já fiz” e “Ocultar” tiram a pauta.

## 1.8.1 — 2026-11-29

- Três rodadas por dia (06:00, 12:00 e 19:00). A foto continua única por dia; vídeos de até 48 h são medidos de novo em toda rodada (tabela `medidas`, teto `max_recentes_por_rodada` = 150, intervalo mínimo de 4 h). A busca “enviados hoje” também grava as views como medição.
- Ganho 24 h, views/h recentes e gráfico usam a hora real das medições (fotos antigas valem 07:15).
- “Bombando 48 h” (antes 24 h): views/h agora (entre as duas últimas medições), desde a publicação, ganho desde a medição anterior, nota e gráfico em cada cartão.
- Inscritos do canal em todos os cartões e numa coluna ordenável; nota também em “Furaram a bolha”.
- Mínimos de views e de inscritos no topo, valendo para todas as abas (substituem a caixa “Mais de 50 mil views”).
- Painel enxuto: sem descrição nem SVG embutidos (o gráfico é desenhado no navegador) e sem vídeos indisponíveis, nunca medidos ou com menos de `painel_min_views` (1.000) fora da janela. Painel real foi de 8,4 MB para 1,3 MB.

## 1.7.1 — 2026-11-27

- Abas no topo do painel: Bombando 24 h, 24 h completa, Bombando completo, Mais quentes, Já fiz, Ocultei e Dicas e configurações.
- “Já fiz” e “Ocultei” viram listas próprias com miniatura e botão de desfazer; a aba de dicas mostra limites, nichos e buscas do `config.json`.

## 1.6.1 — 2026-11-27

- Seção “Bombando nas últimas 24 h”: busca “enviados hoje” por views em cada nicho, prioridade no detalhe e ranking por views/h desde a publicação.

## 1.5.1 — 2026-11-23

- Marque vídeos como feitos ou oculte-os dos destaques. As vagas passam aos próximos do ranking, e as marcações podem ser desfeitas no navegador.

## 1.4.1 — 2026-11-22

- Radar diário passa a buscar 17 nichos, incluindo dez novos temas de IA aplicada.

## 1.3.1 — 2026-11-22

- Destaques com até 10 vídeos que furaram a bolha e os três mais quentes por nicho.
- Tabela por Nota, com corte inicial acima de 50 mil views, filtro por nota mínima e cabeçalhos ordenáveis.
- A nota do painel incorpora views/h recentes, retomada do crescimento e idade com procura atual.

## 1.2.1 — 2026-11-12

- Unit da coleta com `Environment=PATH=%h/.local/bin:…`: yt-dlp instalado por pipx/pip --user fica fora do PATH padrão do systemd (achado do revisor do guia).
- Guia PT/EN/ES, README trilingue e Pages via Actions.

## 1.2.0 — 2026-11-12

- Vídeo mais quente de cada nicho com thumb, views, idade, views/h, × canal, ganho 24h, categoria e gráfico de crescimento.
- Gráfico de crescimento por vídeo (views × horas desde a publicação), mini na tabela e grande ao clicar.
- “Ordenar por” explica a opção escolhida e lista todas; opções novas Views e Mais novos.
- Idade em “d h” a partir de 48 h, com a definição (tempo desde a publicação) no painel.

## 1.1.0 — 2026-11-12

- Linha de base por canal, cache de sete dias, amostras por vídeo e modo `--so-canais`.
- Detecção lexical de pessoas/convidados e classificação “Por que bombou?” com evidências.
- Resumos por nicho, seis categorias, top 5 “Furaram a bolha” e ordenação por × canal.
- Migração do SQLite, fixtures de canais e testes offline do método e dos limites.
- Miniaturas carregadas direto do YouTube (botão para ocultar).

- Correção: yt-dlp sem `youtube:lang=pt` (lia "3,4 mil" como 34 e perdia inscritos).
- "Quem fala" só por formato explícito (entrevista/papo/podcast com Nome, ft./feat., lista de pessoas); "| Nome", "#24" e Title Case solto davam falso positivo.
- Inscritos e mediana sem casa decimal; teto de canais por rodada 120 → 200.

## 1.0.0 — 2026-11-12

- Descoberta por nichos e acompanhamento diário via yt-dlp com limites e isolamento de erros.
- SQLite, métricas, assuntos ponderados e painel offline com filtros e sparklines.
- Fixtures, testes sem rede e units systemd de usuário para coleta e painel.
