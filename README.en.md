# YouTube bombando — the trending radar

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

[![The trending radar](guia/assets/banner-en.jpg)](https://inematds.github.io/youtube-bombando/guia/en/)

## What it is

**youtube-bombando** is a small system that runs by itself on your computer every morning. It searches YouTube for the week's videos on the topics you choose, records each one's views for 7 days and builds a panel showing what is growing fastest. For each video, it compares the views with the channel's own usual numbers and tells you whether the signal comes from the **content**, from **who posts** (a big channel) or from **who speaks** (a guest). It's for people who make videos or want to start a channel. All it needs is Python and a free tool that reads YouTube; no key, no paid API.

## 📖 User guide

Full guide (landing + step by step): **https://inematds.github.io/youtube-bombando/guia/en/**

## Requirements

Python 3.9+ and the standard library, with no pip, API or keys. The real collection uses the `yt-dlp` executable available on the PATH; the tests don't run it. Linux with user systemd is needed only to install the timer. Real searches need internet; fixtures mode and the panel work offline.
## Getting started locally

```bash
python3 -m unittest discover -s tests -v
python3 bombando/rodada.py --fixtures tests/fixtures
# Open dados/teste/painel/index.html in the browser, including via file://.
python3 bombando/rodada.py --so-painel
```

Fixtures are fixed examples, labeled as such in the panel; their age grows as time goes by. They write to `dados/teste/`, with a database and panel separate from production. Repeating the run on the same day keeps the single daily snapshot and the channel cache. Unit tests use isolated temporary directories.

Real collection (run it when you want to query YouTube):

```bash
python3 bombando/rodada.py
python3 bombando/rodada.py --nicho 'claude code'
```

## How much it costs

Nothing: the guide, the kit and the tools it uses are free. There's no subscription, no API key, no credits and no usage fees. All you need is a computer with internet access, turned on when the collection runs.

- **📦 What you use:** Python and yt-dlp run on your computer: they search YouTube for the videos, record the views, do the math and build the panel. No AI usage.

## What’s in the kit

This kit helps you find out which videos and topics are growing on YouTube in the topics you choose, and decide what to record. Here’s what you get:

**The main pieces**

- **[Video collector](bombando/coleta.py)**: searches YouTube for the week's videos and the ones uploaded today for each topic on your list.
- **[Views tracking](bombando/detalhe.py)**: records each video's views for 7 days and measures the ones published less than 48 hours ago more often.
- **[Comparison with the channel](bombando/canais.py)**: works out the channel's usual numbers from its latest videos, to show which ones went beyond that.
- **[Why it blew up](bombando/metricas.py)**: tells you whether the signal comes from the content, from who posts or from who speaks. It's a clue, not proof.
- **[Panel in the browser](bombando/painel.py)**: shows video ideas, trending videos, growth charts and tables with filters.
- **[Topic list and limits](config.json)**: stores the topics, the names of well-known people and the search limits. It comes filled in and you can edit it.

**What comes with it**

- **[Done and hidden marker](bombando/marcas.py)**: keeps track of the videos you've already used or want to hide, and the mark holds in any browser.
- **[Routine installer](deploy/instalar.sh)**: schedules the collection three times a day and keeps the panel open on your local network. Requires Linux with systemd.
- **[Example to try out](tests/fixtures)**: includes fixed data that builds a demo panel without internet, separate from your own.
- **[Automated tests](tests)**: check the calculations, the collection and the panel with sample data, without accessing YouTube.
- **[Project specification (in Portuguese)](ESPEC.md)**: explains the rules and the parts of the system, so you or your AI can understand it before changing anything.

## Daily installation

```bash
bash deploy/instalar.sh
systemctl --user list-timers youtube-bombando.timer
journalctl --user -u youtube-bombando.service
```

The installer replaces `@REPO@` in the units, copies them to `~/.config/systemd/user/`, reloads systemd, enables the timer and starts/restarts the panel server. It can be run again. Collection happens **three times a day, at 06:00, 12:00 and 19:00 in the machine's time zone**, with `Persistent=true` (catches up on a missed run), a 90-minute cap, 1 GB of memory and Nice 10. The timer depends on the user manager being active; running after logout requires linger set up by the administrator.

Panel at `http://localhost:8795`; the server listens on `0.0.0.0` as the spec requires and is also reachable on the local network. To stop it:

```bash
systemctl --user disable --now youtube-bombando.timer youtube-bombando-painel.service
```

Installation and real collection are not part of the offline tests.

## Configuration

Edit `config.json`. Each item in `nichos` contains `nome`, `busca` and `ativo` (boolean). A video can belong to several niches without duplicating its snapshots. Deactivating a niche stops new searches but keeps its history; videos already found keep being tracked until the end of the window.

| Field | Default | Purpose |
|---|---:|---|
| `por_nicho_busca` | 40 | Maximum results per weekly search |
| `canal_pequeno_inscritos` | 50000 | Channels below this are “small” |
| `canal_pequeno_min_views` | 100000 | Views a small-channel video needs to show up in any tab |
| `por_nicho_24h` | 15 | Maximum results of the “uploaded today” search, sorted by views |
| `dias_acompanhar` | 7 | Window since first discovery |
| `max_detalhes_por_rodada` | 250 | Cap on detail queries |
| `max_canais_por_rodada` | 120 (this repo uses 200) | Cap on channel query attempts per run |
| `pausa_s` | 1.5 | Minimum interval between the end of one call and the start of the next |
| `idioma` | pt | Reserved; not passed to yt-dlp (with `lang=pt` it reads "3,4 mil" as 34) |
| `regiao` | BR | Country given to yt-dlp's geo-bypass mechanism |

The region doesn't guarantee geolocated results; YouTube also takes the connection into account. The weekly filter is the search parameter requested from YouTube. The system keeps the results returned by the extractor.

Each subprocess has a 120-second timeout, a 20-second socket and limited retries. Errors are logged per niche/video and the run continues. Videos explicitly private/removed are marked unavailable; timeout and 429 don't trigger that mark. Snapshots already collected today are skipped. The cap prioritizes the speed from the last snapshot; since it only stores the day, it uses noon UTC as the reference for that priority, with ties broken by discovery and ID. Videos with no snapshots yet have zero speed priority.

## Metrics and score

**Panel tabs** (fixed at the top; each one's address can be bookmarked): `#sugestoes` (video ideas for you to record, built from the collected data with no AI; opens by default) · `#bombando24` (48 h highlights) · `#completa24` (table with only videos under 48 h old, sorted by the 48 h score) · `#completo` (broke out of the bubble, full table, topics and why it blew up) · `#maisquentes` · `#jafiz` · `#ocultei` (marked videos, with “Voltar aos destaques” (Back to highlights)) · `#dicas` (how to read the panel, current limits, niches and searches, run schedule). Marks are stored in the browser.

**Blowing up in the last 48 h** (“Bombando nas últimas 48 h”, section at the top of the panel): each niche has a second search, “uploaded today” sorted by views (`sp=CAMSAggC`). The videos it finds jump ahead in the detail queue, so they get date and views in the same run, and the views from the search itself already count as a measurement. The section includes videos published less than 48 h ago (`janela_recentes_h`); those with no date, but found by the search within the window, enter with views ÷ (hours since found + 24), a floor. These videos are measured again in every run (6 AM, 12 PM and 7 PM), with their own cap (`max_recentes_por_rodada`, 150) and a minimum interval of 4 h (`intervalo_recentes_h`). **Views/h now** = difference in views between the latest measurement and the previous one at least 2 h apart, divided by the actual hours. Score: `ln(1 + views/h now) + ln(1 + multiplier)`; without two measurements, views/h since publication is used. Each card shows views, age, views/h now and since publication, gain since the previous measurement, subscribers, score and the chart of the measurements. Up to 3 per niche; the “Já fiz” (Done) and “Ocultar” (Hide) marks apply here too.

**Minimums at the top:** right below the tabs, “Views mínimas” (Minimum views) and “Inscritos mínimos” (Minimum subscribers) apply to everything (48 h highlights, broke out of the bubble, hottest and both tables) and are saved in the browser. With a subscriber minimum, channels with no known number are left out. They replace the old “Mais de 50 mil views” (More than 50K views) checkbox in the table. Subscribers appear on every card and in a sortable table column.

**Lean panel:** the panel only embeds what helps you decide: videos in the 48 h window, videos with at least `painel_min_views` views (1,000) and the 10 best of each niche. Unavailable videos, never-measured ones and small ones outside the window are left out; only their title is kept, for the “Já fiz” (Done) and “Ocultei” (Hidden) lists. Description and raw history don't go into the HTML. Everything stays in the database, and the metrics (z-score, topics, why it blew up) are computed before the cut. On 11/29/2026 this took the panel from 8.4 MB to 1.3 MB.

**Server-side “Já fiz” (Done) (1.11.1):** besides the browser mark, `python3 -m bombando.marcas feito <id> --projeto <slug> --url <guide>` writes to `dados/marcas.json` and regenerates the panel; the mark works in any browser and the “Já fiz” tab shows the project. The browser mark wins; “Voltar aos destaques” (Back to highlights) undoes the server mark only in that browser. `listar`, `oculto` and `tirar` also exist.

Dates are stored in UTC. `timestamp` takes precedence over `upload_date`; the latter represents midnight UTC, an approximation when the time isn't provided.

- **Age (h):** hours from publication to panel generation, floored at zero for future dates.
- **Speed:** views from the latest snapshot / `max(idade_h, 1)`; it's the average since publication, not the instantaneous speed.
- **24h gain:** `(today's views − views from the previous snapshot) × 24 / real hours between snapshots`. With no snapshot today or no previous one, it's missing. Drops in the count are kept.
- **Multiplier:** views / subscribers. Missing or zero subscribers leave the metric missing.
- **Score:** `z-score(speed within the niche) + ln(1 + multiplier)`. The z-score uses population standard deviation; with zero deviation or missing speed, it's zero. A missing multiplier contributes zero. The score can be negative. Under “All”, it uses the highest score among the video's niches; when a niche is selected, it uses that niche's score. Unavailable videos go to the end and are left out of statistics and highlights.

Zero and missing are different: `—` means unknown data. Search views stay in the database as an initial estimate, separate from the snapshots. The table shows the confirmed snapshots. The **growth chart** (the “Growth” column, click to enlarge, and in the hottest video of each niche) puts views on the vertical axis and hours since publication on the horizontal. It starts at 0 views at publication; the dashed segment goes up to the 1st measurement (only the average, there are no points in between) and the solid line connects the real measurements, each at the time it was actually taken (old snapshots, with no time, count as 07:15). Videos up to 48 h old get one point per run. The chart is drawn in the browser from the embedded points.

**Sort by** (the panel explains the chosen option below the selector):

| Option | What it measures |
|---|---|
| Score | z-score of views/h within the niche + ln(1 + multiplier): the hottest right now |
| Speed | views ÷ age in hours; favors new videos |
| 24h gain | views gained since the previous measurement (needs 2 days of collection) |
| Multiplier | views ÷ subscribers; above 1× it went beyond the size of the channel |
| × channel | views ÷ median of the channel's latest videos; ≥ 3× burst the bubble |
| Views | total views, regardless of age or channel |
| Newest | lowest age first |

**Age** = time since the video was published on YouTube (not since the system found it); shown in hours up to 48 h and then in days + hours.

**Hot topics:** top 30 videos by score in each niche (and an overall top 30 without duplicate IDs). With at least 5 videos, a term must appear in two titles; in smaller groups, one is enough. It extracts words and adjacent bigrams, removes PT/EN stopwords, one-letter words and standalone numbers. Each term gets one contribution per title, equal to the video's speed. It shows the 15 highest weights. It's a lexical heuristic, with no AI or semantic interpretation.

## Why did it blow up? — method and limits

The main signal is **fator_canal = views / median views of the channel itself**.
It queries the channel's latest 20 videos once and stores the sample in SQLite.
The median excludes the video being analyzed and uploads less than 3 days old.
When an entry's date isn't available, it excludes that entry if it is
among the first two in the list. Unknown views are left out; zero is valid.
Each video has its median and `n_amostra` recalculated from the cache, even
when there are several videos from the same channel. In the `canais` table, median and size
represent the priority video in the collection; `amostra` keeps the data for the others.

The cache is valid for up to 7 days inclusive; it's only renewed after that. The channels of
tracked videos (available, within `dias_acompanhar`) with the highest score get
priority. The cap counts attempts, including failures. Errors keep the previous cache
and go to the log. The cache date appears in `canal_atualizado` in the data.
There's no extra call for the description: it's stored when it comes with the details.

`pessoas` in `config.json` is the editable list of well-known names. The detector
looks for full names, case-insensitive, in the title and in the
available description, plus format signals: `com Nome Sobrenome`, `ft.`,
`feat.`, interview, podcast, talk, `| Nome Sobrenome`, `- NOME SOBRENOME`
and `#123`. The matched snippet comes with the reason. A mention doesn't prove
participation; the method is a heuristic, not a demonstration of causality.

Size by subscribers from the latest snapshot (or from the channel, if missing): small
below 10 thousand; medium from 10 thousand to 500 thousand inclusive; large above 500 thousand.
With no subscribers, size is unknown. Rules, in this order:

| Condition | Category |
|---|---|
| No confirmed views or missing/zero median | No data |
| Factor ≥ 3 and guest person/format | Content + who speaks |
| Factor ≥ 3 without guest person/format | Content |
| Factor ≥ 1.5 and guest person/format | Who speaks |
| Factor < 1.5 and large channel | Who posts |
| All other cases | Mixed |

The combined rule comes first so it isn't absorbed by “Who speaks”. The thresholds
are constants at the top of `metricas.py`. Missing values are never estimated from subscribers.
The reasons show factor, median, size and guest evidence.

The overall and per-niche summary considers available videos with confirmed views,
without duplication within each group. The legend shows counts and percentages of
videos and views in the **six categories**, including the combined one separately so
its views aren't counted twice. With no total views, percentages are zero. The
conclusion gives priority to insufficient data (≥ 50% of views without a baseline); then,
a strict majority (> 50%) of content (pure + combined), who posts or who speaks;
with no majority, it reports mixed signals. “Burst the bubble” lists up to 5 videos with
factor ≥ 3 from small/medium channels, sorted by factor.

To fill in only the baselines, keeping discovery and
snapshots intact (real channel queries):

```bash
python3 bombando/rodada.py --so-canais
python3 bombando/rodada.py --so-canais --nicho 'claude code'
# Fully offline variant, using the demo database:
python3 bombando/rodada.py --so-canais --fixtures tests/fixtures
```

`--so-canais` and `--so-painel` are mutually exclusive. In channels mode, no
query needed (valid cache or empty selection) counts as success; failure on all
attempted queries returns 1, and partial success returns 0. The panel shows errors.

## Files and operation

`dados/bombando.db` contains videos, niches, links, unique snapshots per `(id, dia)` with the actual time (`instante`), timestamped measurements (`medidas`: detail or search, several per day for videos up to 48 h old), runs and channels with their samples. Opening the database migrates the old schema without deleting data. `dados/.lock` uses non-blocking `flock` to avoid concurrency. `dados/logs/AAAA-MM-DD.log` stores failures and a summary. `painel/index.html` contains inline CSS, JS, data and SVG; `painel/dados.json` has the same data and `painel/historico/AAAA-MM-DD.html` is the last copy from that day. Thumbnails only load after clicking “Carregar miniaturas (internet)” (Load thumbnails); fonts use the system fallback, no CDN.

`--so-painel` keeps the status and time of the last collection and regenerates the metrics. `--nicho NOME` restricts search, tracking and channels, keeping the other data in the panel. The exit code is zero when any niche had a valid search, even with partial errors; no successful niche returns 1. Structural failures (configuration, database or writing) also return 1. A busy lock is a skipped run with code zero.

Fixtures live in `tests/fixtures/buscas.json` (map by search term, with `entries`), `detalhes.json` (map by ID) and `canais.json` (map by channel_id with entries). `{"erro":"mensagem"}` simulates a failure; `"indisponivel":true` simulates removal. There's no network fallback for fixtures.

## The process, from start to finish

1. **🧠 session with Nei — choose the niches.** Command: `python3 -m json.tool config.json`. Check names, searches, limits and `ativo` fields after editing the file.
2. **⚙️ script/timer — check without network.** Command: `python3 -m unittest discover -s tests -v`. Tests metrics, persistence, failures and panel in temporary directories.
3. **⚙️ script/timer — demo the run.** Command: `python3 bombando/rodada.py --fixtures tests/fixtures`. Discovers examples, writes snapshots, queries channel fixtures, computes metrics and generates HTML in `dados/teste/painel/`.
4. **🧠 session with Nei — review the result.** Command: `xdg-open dados/teste/painel/index.html`. Compare niches, scores, history, topics and “Why did it blow up?”.
5. **⚙️ script/timer — query the real videos.** Command: `python3 bombando/rodada.py`. Runs weekly and today (24 h) discovery → new measurement of videos up to 48 h old → daily snapshot of the others → channel baselines → metrics → panel, with lock and logs.
6. **⚙️ script — fill in channels of tracked videos.** Command: `python3 bombando/rodada.py --so-canais`. Respects cache, cap, window and filter, with no discovery or snapshots. To test offline, add `--fixtures tests/fixtures`.
7. **🧠 session with Nei — turn on the routine when you want.** Command: `bash deploy/instalar.sh`. Installs the schedule and the server.
8. **⚙️ script/timer — repeat three times a day.** Command run by the unit: `python3 bombando/rodada.py`. At 06:00 it takes the day's snapshot of all videos within the window; at 12:00 and 19:00 it measures those up to 48 h old again and works ahead on the delayed daily queue. Each run rebuilds the panel and the daily copy.
9. **🧠 session with Nei — adjust and investigate.** Commands: `journalctl --user -u youtube-bombando.service` and `python3 bombando/rodada.py --so-painel`. Review errors, change niches and regenerate the view without a new collection.
