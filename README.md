# YouTube bombando — radar do que bomba

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

[![Radar do que bomba](guia/assets/banner.jpg)](https://inematds.github.io/youtube-bombando/guia/)

## O que é

O **youtube-bombando** é um pequeno sistema que roda sozinho no seu computador, toda manhã. Ele procura no YouTube os vídeos da semana nos assuntos que você escolher, anota as views de cada um por 7 dias e monta um painel com o que está crescendo mais rápido. Para cada vídeo, ele compara as views com o normal do próprio canal e diz se o sinal é de **conteúdo**, de **quem posta** (canal grande) ou de **quem fala** (convidado). É para quem grava vídeo ou quer começar um canal. Precisa só de Python e de uma ferramenta grátis que lê o YouTube; não usa chave nem API paga.

## 📖 Guia de uso

Guia completo (landing + passo a passo): **https://inematds.github.io/youtube-bombando/guia/**

## Requisitos

Python 3.9+ e biblioteca padrão, sem pip, API ou chaves. A coleta real usa o executável `yt-dlp` disponível no PATH; os testes não o executam. Linux com systemd de usuário é necessário apenas para a instalação do timer. A pesquisa real requer internet; o modo fixtures e o painel funcionam offline.
## Começar localmente

```bash
python3 -m unittest discover -s tests -v
python3 bombando/rodada.py --fixtures tests/fixtures
# Abra dados/teste/painel/index.html no navegador, inclusive via file://.
python3 bombando/rodada.py --so-painel
```

As fixtures são exemplos fixos, identificados no painel; a idade cresce conforme o tempo passa. Elas gravam em `dados/teste/`, com banco e painel separados da produção. Repetir a rodada no mesmo dia preserva a foto única diária e o cache dos canais. Testes unitários usam diretórios temporários isolados.

Coleta real (execute quando quiser consultar o YouTube):

```bash
python3 bombando/rodada.py
python3 bombando/rodada.py --nicho 'claude code'
```

## Instalação diária

```bash
bash deploy/instalar.sh
systemctl --user list-timers youtube-bombando.timer
journalctl --user -u youtube-bombando.service
```

O instalador substitui `@REPO@` nas units, copia para `~/.config/systemd/user/`, recarrega o systemd, ativa o timer e inicia/reinicia o servidor de painel. Pode ser repetido. A coleta ocorre **três vezes por dia, às 06:00, 12:00 e 19:00 no fuso da máquina**, com `Persistent=true` (recupera execução perdida), teto de 90 minutos, memória de 1 GB e Nice 10. O timer depende do gerenciador de usuário estar ativo; execução após logout requer linger configurado pelo administrador.

Painel em `http://localhost:8795`; o servidor escuta `0.0.0.0` conforme a especificação e também fica acessível na rede local. Para parar:

```bash
systemctl --user disable --now youtube-bombando.timer youtube-bombando-painel.service
```

A instalação e a coleta real não fazem parte dos testes offline.

## Configuração

Edite `config.json`. Cada item de `nichos` contém `nome`, `busca` e `ativo` (booleano). Um vídeo pode pertencer a vários nichos sem duplicar suas fotos. Desativar um nicho impede novas buscas, mas preserva seu histórico; vídeos já descobertos continuam sendo acompanhados até o fim da janela.

| Campo | Padrão | Função |
|---|---:|---|
| `por_nicho_busca` | 40 | Máximo de resultados por busca semanal |
| `canal_pequeno_inscritos` | 50000 | Canal abaixo disso é “pequeno” |
| `canal_pequeno_min_views` | 100000 | Views que o vídeo de canal pequeno precisa para aparecer em qualquer aba |
| `por_nicho_24h` | 15 | Máximo de resultados da busca “enviados hoje”, ordenada por views |
| `dias_acompanhar` | 7 | Janela desde a primeira descoberta |
| `max_detalhes_por_rodada` | 250 | Teto de consultas de detalhes |
| `max_canais_por_rodada` | 120 (este repo usa 200) | Teto de tentativas de consulta de canais por rodada |
| `pausa_s` | 1.5 | Intervalo mínimo entre fim e início das chamadas |
| `idioma` | pt | Reservado; não é passado ao yt-dlp (com `lang=pt` ele lê "3,4 mil" como 34) |
| `regiao` | BR | País informado ao mecanismo geo-bypass do yt-dlp |

A região não garante resultados geolocalizados; o YouTube também considera a conexão. O filtro semanal é o parâmetro de pesquisa solicitado ao YouTube. O sistema preserva os resultados devolvidos pelo extrator.

Cada subprocesso tem timeout de 120 segundos, socket de 20 segundos e retries limitados. Erros são registrados por nicho/vídeo e a rodada continua. Vídeos explicitamente privados/removidos ficam indisponíveis; timeout e 429 não provocam essa marcação. Fotos já coletadas hoje são puladas. O teto prioriza a velocidade da última foto; como ela só guarda o dia, usa meio-dia UTC como referência dessa prioridade, com desempate por descoberta e ID. Vídeos ainda sem fotos têm prioridade de velocidade zero.

## Métricas e nota

Datas são armazenadas em UTC. `timestamp` tem preferência sobre `upload_date`; este último representa meia-noite UTC, uma aproximação quando a hora não é fornecida.

- **Idade (h):** horas desde a publicação até a geração do painel, limitada a zero para datas futuras.
- **Velocidade:** views da foto mais recente / `max(idade_h, 1)`; é a média desde a publicação, não a velocidade instantânea.
- **Ganho 24h:** `(views de hoje − views da foto anterior) × 24 / horas reais entre as fotos`. Sem foto de hoje ou sem anterior, fica ausente. Quedas de contagem são preservadas.
- **Multiplicador:** views / inscritos. Inscritos ausentes ou zero deixam a métrica ausente.
- **Nota:** `z-score(velocidade dentro do nicho) + ln(1 + multiplicador)`. O z-score usa desvio padrão populacional; com desvio zero ou velocidade ausente, vale zero. Multiplicador ausente contribui zero. A nota pode ser negativa. Em “Todos”, usa a maior nota entre os nichos do vídeo; ao selecionar um nicho, usa a nota daquele nicho. Indisponíveis ficam no fim e não entram nas estatísticas nem nos destaques.

Zero e ausência são distintos: `—` indica dado desconhecido. Views da busca ficam no banco como estimativa inicial, separadas das fotos. A tabela exibe as fotos confirmadas. O **gráfico de crescimento** (coluna “Crescimento”, clique para ampliar, e no vídeo mais quente de cada nicho) põe as views no eixo vertical e as horas desde a publicação no horizontal. Começa em 0 views na publicação; o trecho tracejado vai até a 1ª medição (só a média, não há pontos no meio) e a linha cheia liga as medições reais, cada uma na hora em que foi feita (as fotos antigas, sem hora, valem 07:15). Vídeos de até 48 h ganham um ponto por rodada. O gráfico é desenhado no navegador a partir dos pontos embutidos.

**Ordenar por** (o painel explica a opção escolhida embaixo do seletor):

| Opção | O que mede |
|---|---|
| Nota | z-score das views/h dentro do nicho + ln(1 + multiplicador): o mais quente agora |
| Velocidade | views ÷ idade em horas; favorece vídeos novos |
| Ganho em 24h | views ganhas desde a medição anterior (precisa de 2 dias de coleta) |
| Multiplicador | views ÷ inscritos; acima de 1× passou o tamanho do canal |
| × canal | views ÷ mediana dos últimos vídeos do canal; ≥ 3× furou a bolha |
| Views | total de views, sem olhar idade nem canal |
| Mais novos | menor idade primeiro |

**Bombando nas últimas 48 h** (seção no topo do painel): cada nicho tem uma segunda busca, “enviados hoje” em ordem de views (`sp=CAMSAggC`). Os vídeos achados por ela passam na frente da fila de detalhe, para ganharem data e views na mesma rodada, e as views da própria busca já viram uma medição. Entram na seção os vídeos com menos de 48 h de publicação (`janela_recentes_h`); sem data, mas achados pela busca dentro da janela, entram com views ÷ (horas desde o achado + 24), um piso. Esses vídeos são medidos de novo em toda rodada (06h, 12h e 19h), com teto próprio (`max_recentes_por_rodada`, 150) e intervalo mínimo de 4 h (`intervalo_recentes_h`). **Views/h agora** = diferença de views entre a última medição e a anterior com pelo menos 2 h de distância, dividida pelas horas reais. Nota: `ln(1 + views/h agora) + ln(1 + multiplicador)`; sem duas medições, vale views/h desde a publicação. Cada cartão mostra views, idade, views/h agora e desde a publicação, ganho desde a medição anterior, inscritos, nota e o gráfico das medições. Até 3 por nicho; as marcações “Já fiz” e “Ocultar” valem aqui também.

**Abas do painel** (fixas no topo; o endereço de cada uma pode virar favorito): `#sugestoes` (pautas para você gravar, abre por padrão) · `#bombando24` (destaques de 48 h) · `#completa24` (tabela só com vídeos de menos de 48 h, ordenada pela nota de 48 h) · `#completo` (furaram a bolha, tabela inteira, assuntos e por que bombou) · `#maisquentes` · `#jafiz` · `#ocultei` (vídeos marcados, com “Voltar aos destaques”) · `#dicas` (como ler o painel, limites atuais, nichos e buscas, horário da rodada). As marcações ficam no navegador.

**Sugestões para fazer** (sem IA nem API, só os dados coletados): entram vídeos em que o assunto puxou as views (× canal ≥ 2 ou sinal de conteúdo) e cujo título tem alguma palavra da busca do nicho (PT/EN, sem acento, “AI” = “IA”). Pontuação: nota de 48 h (ou do painel) + ln(1 + × canal) + 0,5 por vídeo que divide o mesmo termo em alta (até 4) + 0,5 se está acelerando (views/h agora > 1,2× a média). O termo da pauta é o par de palavras em alta mais forte do título que não seja só o nome do nicho. Um termo vira uma pauta só, até 3 por nicho; o painel mostra 12, tirando as marcadas e as abaixo dos mínimos do topo.

**Mínimos do topo:** logo abaixo das abas, “Views mínimas” e “Inscritos mínimos” valem para tudo (Bombando 48 h, furaram a bolha, mais quentes e as duas tabelas) e ficam guardados no navegador. Com mínimo de inscritos, canal sem número conhecido fica de fora. Substituem a antiga caixa “Mais de 50 mil views” da tabela. Inscritos aparecem em todos os cartões e numa coluna ordenável da tabela.

**Painel enxuto:** o painel só embute o que ajuda a decidir: vídeos da janela de 48 h, vídeos com pelo menos `painel_min_views` views (1.000) e os 10 melhores de cada nicho. Saem os indisponíveis, os nunca medidos e os pequenos fora da janela; deles fica só o título, para as listas “Já fiz” e “Ocultei”. Descrição e histórico bruto não vão para o HTML. Tudo continua no banco, e as métricas (z-score, assuntos, por que bombou) são calculadas antes do corte. Em 29/11/2026 isso levou o painel de 8,4 MB para 1,3 MB.

**“Já fiz” no servidor (1.11.1):** além da marcação do navegador, `python3 -m bombando.marcas feito <id> --projeto <slug> --url <guia>` grava em `dados/marcas.json` e regenera o painel; a marca vale em qualquer navegador e a aba “Já fiz” mostra o projeto. A marca do navegador vence; “Voltar aos destaques” desfaz a do servidor só naquele navegador. `listar`, `oculto` e `tirar` também existem.

**Idade** = tempo desde que o vídeo foi publicado no YouTube (não desde que o sistema o achou); aparece em horas até 48 h e depois em dias + horas.

**Assuntos em alta:** top 30 vídeos por nota em cada nicho (e top 30 geral sem duplicar IDs). Com pelo menos 5 vídeos, um termo precisa aparecer em dois títulos; em grupos menores, basta um. Extrai palavras e bigramas adjacentes, remove stopwords PT/EN, palavras de uma letra e números isolados. Cada termo recebe uma contribuição por título, igual à velocidade do vídeo. Exibe os 15 maiores pesos. É uma heurística lexical, sem IA ou interpretação semântica.

## Por que bombou? — método e limites

O sinal principal é **fator_canal = views / mediana de views do próprio canal**.
Consulta os últimos 20 vídeos do canal uma vez e guarda a amostra em SQLite.
A mediana exclui o próprio vídeo analisado e publicações com menos de 3 dias.
Quando a data de uma entrada não está disponível, exclui essa entrada se estiver
entre as duas primeiras da lista. Views desconhecidas não entram; zero é válido.
Cada vídeo tem sua mediana e `n_amostra` recalculados a partir do cache, inclusive
quando há vários vídeos do mesmo canal. Na tabela `canais`, mediana e tamanho
representam o vídeo prioritário na coleta; `amostra` preserva os dados para os demais.

O cache vale até 7 dias inclusive; só é renovado após esse prazo. Os canais dos
vídeos acompanhados (disponíveis, dentro de `dias_acompanhar`) de maior nota têm
prioridade. O teto conta tentativas, inclusive falhas. Erros preservam o cache
anterior e ficam no log. A data do cache aparece em `canal_atualizado` nos dados.
Não há chamada extra para descrição: ela é guardada quando chega no detalhe.

`pessoas` em `config.json` é a lista editável de nomes conhecidos. O detector
procura nomes completos sem diferenciar maiúsculas e minúsculas, no título e na
descrição disponível, além de sinais de formato: `com Nome Sobrenome`, `ft.`,
`feat.`, entrevista, podcast, palestra, `| Nome Sobrenome`, `- NOME SOBRENOME`
e `#123`. O trecho encontrado acompanha o motivo. Uma menção não comprova
participação; o método é uma heurística, não uma demonstração de causalidade.

Porte por inscritos da foto mais recente (ou do canal, se ausentes): pequeno
abaixo de 10 mil; médio de 10 mil a 500 mil inclusive; grande acima de 500 mil.
Sem inscritos, o porte é desconhecido. Regras, nesta ordem:

| Condição | Categoria |
|---|---|
| Sem views confirmadas ou mediana ausente/zero | Sem dados |
| Fator ≥ 3 e pessoa/formato de convidado | Conteúdo + quem fala |
| Fator ≥ 3 sem pessoa/formato de convidado | Conteúdo |
| Fator ≥ 1,5 e pessoa/formato de convidado | Quem fala |
| Fator < 1,5 e canal grande | Quem posta |
| Demais casos | Misto |

A regra combinada vem primeiro para não ser absorvida por “Quem fala”. Os limiares
são constantes no topo de `metricas.py`. Ausência nunca é estimada por inscritos.
Os motivos mostram fator, mediana, porte e evidência de convidado.

O resumo geral e por nicho considera vídeos disponíveis com views confirmadas,
sem duplicação dentro de cada grupo. A legenda mostra contagens e percentuais de
vídeos e views nas **seis categorias**, incluindo a combinada separadamente para
não contar suas views duas vezes. Sem views totais, percentuais são zero. A
conclusão prioriza insuficiência de dados (≥ 50% das views sem base); depois,
maioria estrita (> 50%) de conteúdo (puro + combinado), quem posta ou quem fala;
sem maioria, informa sinais mistos. “Furaram a bolha” lista até 5 vídeos com
fator ≥ 3 de canais pequenos/médios, ordenados pelo fator.

Para preencher apenas as linhas de base já existentes, mantendo descoberta e
fotos intactas (consulta real de canais):

```bash
python3 bombando/rodada.py --so-canais
python3 bombando/rodada.py --so-canais --nicho 'claude code'
# Variante inteiramente offline, usando o banco de demonstração:
python3 bombando/rodada.py --so-canais --fixtures tests/fixtures
```

`--so-canais` e `--so-painel` são mutuamente exclusivos. No modo canais, nenhuma
consulta necessária (cache válido ou seleção vazia) é sucesso; falha em todas as
consultas tentadas retorna 1, e sucesso parcial retorna 0. O painel mostra erros.

## Arquivos e operação

`dados/bombando.db` contém vídeos, nichos, ligações, fotos únicas por `(id, dia)` com a hora real (`instante`), medições com hora (`medidas`: detalhe ou busca, várias por dia para vídeos de até 48 h), rodadas e canais com suas amostras. A abertura do banco migra o esquema antigo sem apagar dados. `dados/.lock` usa `flock` não bloqueante para evitar concorrência. `dados/logs/AAAA-MM-DD.log` guarda falhas e resumo. `painel/index.html` contém CSS, JS, dados e SVG inline; `painel/dados.json` tem os mesmos dados e `painel/historico/AAAA-MM-DD.html` é a última cópia daquele dia. Miniaturas só carregam após clicar em “Carregar miniaturas (internet)”; fontes usam fallback de sistema, sem CDN.

`--so-painel` mantém o status e horário da última coleta e regenera as métricas. `--nicho NOME` restringe busca, acompanhamento e canais, preservando os outros dados no painel. O código de saída é zero quando algum nicho teve busca válida, mesmo com erros parciais; nenhum nicho bem-sucedido retorna 1. Falhas estruturais (configuração, banco ou escrita) também retornam 1. Lock ocupado é execução ignorada com código zero.

As fixtures ficam em `tests/fixtures/buscas.json` (mapa por termo de busca, com `entries`), `detalhes.json` (mapa por ID) e `canais.json` (mapa por channel_id com entries). `{"erro":"mensagem"}` simula falha; `"indisponivel":true` simula remoção. Não há fallback de fixtures para rede.

## Quanto custa

Nada: o guia, o kit e as ferramentas que ele usa são gratuitos. Não há assinatura, chave de API, crédito nem cobrança por uso. Você só precisa de um computador com internet, ligado na hora da coleta.

- **📦 O que você usa:** Python e yt-dlp rodam no seu computador: buscam os vídeos no YouTube, guardam as views, fazem as contas e montam o painel. Não gasta IA.

## O que vem no kit

Este kit serve para você descobrir quais vídeos e assuntos estão crescendo no YouTube nos temas que escolher, e decidir o que gravar. Para isso, você recebe:

**As peças principais**

- **[Coletor de vídeos](bombando/coleta.py)**: procura no YouTube os vídeos da semana e os enviados hoje em cada assunto da sua lista.
- **[Acompanhamento das views](bombando/detalhe.py)**: anota as views de cada vídeo por 7 dias e mede mais vezes os publicados há menos de 48 horas.
- **[Comparação com o canal](bombando/canais.py)**: calcula o normal de views do canal, pelos últimos vídeos dele, para mostrar quem passou disso.
- **[Por que bombou](bombando/metricas.py)**: aponta se o sinal vem do conteúdo, de quem posta ou de quem fala. É uma pista, não uma prova.
- **[Painel no navegador](bombando/painel.py)**: mostra sugestões de pauta, vídeos em alta, gráficos de crescimento e tabelas com filtros.
- **[Lista de assuntos e limites](config.json)**: guarda os assuntos, os nomes de pessoas conhecidas e os limites da busca. Já vem preenchida e você edita.

**O que vem junto**

- **[Marcador de já fiz e ocultei](bombando/marcas.py)**: registra os vídeos que você já usou ou quer esconder, e a marca vale em qualquer navegador.
- **[Instalador da rotina](deploy/instalar.sh)**: agenda a coleta três vezes por dia e deixa o painel aberto na rede local. Pede Linux com systemd.
- **[Exemplo para testar](tests/fixtures)**: traz dados fixos que montam um painel de demonstração sem internet, separado do seu.
- **[Testes automáticos](tests)**: conferem as contas, a coleta e o painel com dados de exemplo, sem acessar o YouTube.
- **[Especificação do projeto](ESPEC.md)**: explica as regras e as partes do sistema, para você ou a sua IA entender antes de mudar.

## O processo, do início ao fim

1. **🧠 sessão com o Nei — escolher os nichos.** Comando: `python3 -m json.tool config.json`. Conferir nomes, buscas, limites e campos `ativo` depois de editar o arquivo.
2. **⚙️ script/timer — verificar sem rede.** Comando: `python3 -m unittest discover -s tests -v`. Testa métricas, persistência, falhas e painel em diretórios temporários.
3. **⚙️ script/timer — demonstrar a rodada.** Comando: `python3 bombando/rodada.py --fixtures tests/fixtures`. Descobre exemplos, grava fotos, consulta fixtures dos canais, calcula métricas e gera HTML em `dados/teste/painel/`.
4. **🧠 sessão com o Nei — revisar o resultado.** Comando: `xdg-open dados/teste/painel/index.html`. Comparar nichos, notas, histórico, assuntos e “Por que bombou?”.
5. **⚙️ script/timer — consultar os vídeos reais.** Comando: `python3 bombando/rodada.py`. Executa descoberta semanal e de hoje (24 h) → nova medição dos vídeos de até 48 h → foto diária dos demais → linha de base dos canais → métricas → painel, com lock e logs.
6. **⚙️ script — preencher canais de vídeos acompanhados.** Comando: `python3 bombando/rodada.py --so-canais`. Respeita cache, teto, janela e filtro sem descoberta ou fotos. Para testar offline, acrescentar `--fixtures tests/fixtures`.
7. **🧠 sessão com o Nei — ativar a rotina quando desejar.** Comando: `bash deploy/instalar.sh`. Instala o agendamento e o servidor.
8. **⚙️ script/timer — repetir três vezes por dia.** Comando executado pela unit: `python3 bombando/rodada.py`. Às 06:00 tira a foto do dia de todos os vídeos da janela; às 12:00 e 19:00 mede de novo os de até 48 h e adianta a fila diária atrasada. Cada rodada refaz o painel e a cópia do dia.
9. **🧠 sessão com o Nei — ajustar e investigar.** Comandos: `journalctl --user -u youtube-bombando.service` e `python3 bombando/rodada.py --so-painel`. Revisar erros, mudar nichos e regenerar a visualização sem nova coleta.
