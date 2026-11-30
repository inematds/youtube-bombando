"""Métricas reproduzíveis; valores ausentes continuam ausentes."""
import json
import math
import re
import statistics
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

STOPWORDS = set('''a o as os um uma uns umas de da do das dos e é em no na nos nas
por para com sem que se ao aos à às como mais muito sua seu seus suas eu você voce
me meu minha este esta esse essa isso isto the a an and or of to in on for with
is are was were how what why this that it your you my our from by at be i we
hoje novo nova video vídeo sobre não nao já ja can do does vs
ou cada usar quando qual quais quem onde tudo todo toda todos todas fazer faz fiz
ser ter tem está esta estão foi vai vou pode podem precisa agora aqui ali pra pro
até ate mas mesmo só so bem tão tao dia dias vez coisa coisas entre depois antes
nunca sempre ainda então entao porque porquê lo la ele ela eles elas nós nos vc
get new now all not just will has have more most best top part parte ep shorts'''.split())
from .quemfala import detectar
from .canais import linha_base

FATOR_CONTEUDO = 3
FATOR_CONVIDADO = 1.5
PORTE_PEQUENO = 10_000
PORTE_GRANDE = 500_000
CATEGORIAS = ('Conteúdo', 'Quem fala', 'Quem posta', 'Conteúdo + quem fala', 'Misto', 'Sem dados')

MIN_VIDEOS_POR_TERMO = 2  # termo de um título só não é "assunto em alta"


def numero(valor):
    if isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor):
        return max(0, valor)
    return None


def instante_de(foto):
    """Hora real da foto; as antigas, sem hora, foram tiradas às 07:15 de Brasília (10:15 UTC)."""
    if foto.get('instante'):
        return datetime.fromisoformat(foto['instante'])
    return datetime.fromisoformat(foto['dia'] + 'T10:15:00+00:00')


def calcular(publicado, fotos, agora):
    idade = None
    if publicado:
        instante = datetime.fromisoformat(publicado)
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=timezone.utc)
        idade = max(0, (agora - instante).total_seconds() / 3600)
    fotos = sorted(fotos, key=lambda foto: foto['dia'])
    ultima = fotos[-1] if fotos else {}
    views, inscritos = numero(ultima.get('views')), numero(ultima.get('inscritos'))
    velocidade = views / max(idade, 1) if views is not None and idade is not None else None
    ganho = None
    if len(fotos) > 1 and ultima['dia'] == agora.date().isoformat():
        anterior = fotos[-2]
        dias = (date.fromisoformat(ultima['dia']) - date.fromisoformat(anterior['dia'])).days
        horas = (instante_de(ultima) - instante_de(anterior)).total_seconds() / 3600
        antes = numero(anterior.get('views'))
        if dias > 0 and horas > 0 and views is not None and antes is not None:
            ganho = (views - antes) * 24 / horas
    return dict(idade_h=idade, views=views, velocidade=velocidade, ganho_24h=ganho,
                multiplicador=views / inscritos if views is not None and inscritos else None)


def velocidade_recente(fotos, hoje):
    """Views/h entre fotos reais, numa janela de até três dias."""
    medidas = sorted((date.fromisoformat(f['dia']), instante_de(f), f['views']) for f in fotos
                     if numero(f.get('views')) is not None)
    if len(medidas) < 2:
        return None
    fim, quando, views = medidas[-1]
    if not 0 <= (hoje - fim).days <= 1:
        return None
    for inicio, desde, antes in medidas[:-1]:
        horas = (quando - desde).total_seconds() / 3600
        if 0 < (fim - inicio).days <= 3 and horas > 0:
            return (views - antes) / horas
    return None


def bonus_relevancia(video):
    ritmo = max(0, video['velocidade_recente'] or 0)
    media = video['velocidade'] or 0
    idade_dias = (video['idade_h'] or 0) / 24
    volume = math.log1p(ritmo / 100)
    retomada = math.log1p(max(0, ritmo - media) / max(100, media))
    permanencia = min(1, ritmo / 100) * min(1, idade_dias / 30)
    return volume + retomada + permanencia


JANELA_RECENTES_H = 48
MIN_HORAS_ENTRE_MEDIDAS = 2  # abaixo disso a diferença de views é ruído


def ritmo_agora(medidas):
    """Views/h entre a última medição e a anterior com pelo menos 2 h de distância."""
    pontos = sorted((datetime.fromisoformat(m['instante']), m['views']) for m in medidas
                    if numero(m.get('views')) is not None)
    if len(pontos) < 2:
        return None, None, None
    fim, views = pontos[-1]
    for inicio, antes in reversed(pontos[:-1]):
        horas = (fim - inicio).total_seconds() / 3600
        if horas >= MIN_HORAS_ENTRE_MEDIDAS:
            return (views - antes) / horas, views - antes, horas
    return None, None, None


def medida_mais_nova(video):
    """Medição com hora mais recente que a última foto (rodadas de 12h/19h), ou None.
    No mesmo instante, a do detalhe vale mais que a da busca."""
    validas = [m for m in video.get('medidas') or [] if numero(m.get('views')) is not None
               and m['instante'] > (video.get('ultima_foto') or '')]
    if not validas:
        return None
    return max(validas, key=lambda m: (m['instante'], m.get('origem') == 'detalhe'))


def atualizar_com_medida(video):
    """Views, velocidade e multiplicador pela medição mais nova, não pela foto da manhã."""
    nova = medida_mais_nova(video)
    if nova is None:
        return
    video['views'] = numero(nova['views'])
    if video['idade_h'] is not None:
        video['velocidade'] = video['views'] / max(video['idade_h'], 1)
    inscritos = numero(nova.get('inscritos')) or video.get('inscritos')
    video['multiplicador'] = video['views'] / inscritos if inscritos else video['multiplicador']


def ultimas_24h(video, agora, janela_h=JANELA_RECENTES_H):
    """Ritmo e nota de um vídeo com menos de `janela_h` horas; None se não for dessa janela.

    Com duas medições (de rodadas diferentes) vale o ritmo entre elas: é o crescimento de
    agora. Sem isso, views/h desde a publicação. Sem data mas achado pela busca "enviados
    hoje" dentro da janela, conta a idade desde o achado + 24 h (piso conservador)."""
    if video.get('indisponivel'):
        return None
    views = video['views'] if video['views'] is not None else numero(video.get('views_busca'))
    medidas = video.get('medidas') or []
    if views is None and medidas:
        nova = max((m for m in medidas if numero(m.get('views')) is not None),
                   key=lambda m: (m['instante'], m.get('origem') == 'detalhe'), default=None)
        views = nova['views'] if nova else None
    idade = video['idade_h']
    if idade is not None:
        if idade >= janela_h:
            return None
        desde = views / max(idade, 1) if views is not None else None
    else:
        achado = video.get('achado_24h')
        if not achado:
            return None
        horas = (agora - datetime.fromisoformat(achado)).total_seconds() / 3600
        if horas >= janela_h:
            return None
        desde = views / (horas + 24) if views is not None else None
    if desde is None:
        return None
    # As fotos diárias também são medições (as antigas sem hora valem 07:15 de Brasília).
    fotos = [dict(instante=instante_de(f).isoformat(), views=f.get('views')) for f in video.get('fotos') or []]
    agora_vh, ganho, horas = ritmo_agora(medidas + fotos)
    ritmo = agora_vh if agora_vh is not None else desde
    return dict(ritmo_24h=ritmo, ritmo_desde=desde, ritmo_agora=agora_vh, ganho_medida=ganho,
                horas_medida=horas, views_48h=views,
                nota_24h=math.log1p(max(0, ritmo)) + math.log1p(video['multiplicador'] or 0))


def assuntos(videos):
    pesos, vistos = defaultdict(float), defaultdict(int)
    for video in sorted(videos, key=lambda v: v['nota'], reverse=True)[:30]:
        tokens = re.findall(r'[^\W_]+', video['titulo'].lower(), re.UNICODE)
        bons = lambda t: len(t) > 1 and t not in STOPWORDS and not t.isnumeric()
        termos = {t for t in tokens if bons(t)}
        termos.update(a + ' ' + b for a, b in zip(tokens, tokens[1:]) if bons(a) and bons(b))
        for termo in termos:
            pesos[termo] += video['velocidade'] or 0
            vistos[termo] += 1
    minimo = MIN_VIDEOS_POR_TERMO if len(videos) >= 5 else 1
    validos = [(t, p) for t, p in pesos.items() if p > 0 and vistos[t] >= minimo]
    return [dict(termo=t, peso=p, videos=vistos[t]) for t, p in sorted(validos, key=lambda x: (-x[1], x[0]))[:15]]


def termos_do_titulo(titulo):
    """Palavras e pares de palavras do título, no mesmo recorte de `assuntos`."""
    tokens = re.findall(r'[^\W_]+', (titulo or '').lower(), re.UNICODE)
    return set(tokens) | {a + ' ' + b for a, b in zip(tokens, tokens[1:])}


def chave_palavra(palavra):
    """Forma solta para comparar PT e EN: sem acento, 'ai' = 'ia', 5 primeiras letras."""
    p = ''.join(c for c in unicodedata.normalize('NFD', palavra.lower()) if unicodedata.category(c) != 'Mn')
    p = 'ia' if p == 'ai' else p
    return p[:5] if len(p) >= 5 else p


def chaves_nicho(nome, busca):
    """Palavras do nome e da busca do nicho (e os pares colados: 'vibe coding' -> 'vibecoding')."""
    tokens = [t for t in re.findall(r'[^\W_]+', f'{nome} {busca}'.lower(), re.UNICODE)
              if t not in STOPWORDS or t in ('ia', 'ai')]
    return {chave_palavra(t) for t in tokens} | {chave_palavra(a + b) for a, b in zip(tokens, tokens[1:])}


def chaves_titulo(titulo):
    return {chave_palavra(t) for t in re.findall(r'[^\W_]+', (titulo or '').lower(), re.UNICODE)}


def canal_pequeno_sem_valor(video, inscritos_limite, min_views):
    """Regra do Nei (30/11/2026): canal com menos de `inscritos_limite` inscritos só tem
    valor se o vídeo passar de `min_views` views. Inscritos desconhecidos não cortam."""
    if not inscritos_limite or video.get('inscritos') is None or video['inscritos'] >= inscritos_limite:
        return False
    views = next((video.get(c) for c in ('views_48h', 'views', 'views_busca') if video.get(c) is not None), None)
    return views is None or views < min_views


FATOR_PAUTA = 2          # views ≥ 2× a mediana do canal: o assunto puxou
SUGESTOES_POR_NICHO = 3
SUGESTOES_TOTAL = 40


def sugestoes(videos, assuntos_por_nicho, nichos_config=None, canal_pequeno=(0, 0)):
    """Pautas para gravar, sem modelo: vídeos em que o ASSUNTO puxou as views.

    Entra quem passou do normal do próprio canal (× canal ≥ 2) ou foi classificado como
    sinal de conteúdo. Ganha pontos quem está quente agora (nota de 48 h ou do painel),
    quem passou mais do normal do canal, quem está acelerando e quem divide um termo em
    alta com outros vídeos do nicho (a confirmação de que não é um caso isolado).
    Um termo vira uma pauta só; no máximo 3 por nicho.

    Com `nichos_config` (lista do config.json), o título precisa ter alguma palavra da
    busca do nicho (a busca do YouTube traz ruído fora do tema), e o termo da pauta não
    pode ser só o nome do nicho ("claude" no nicho claude code não diz nada)."""
    chaves = {n['nome']: chaves_nicho(n['nome'], n.get('busca', '')) for n in (nichos_config or [])}
    candidatos = []
    for v in videos:
        if v.get('indisponivel') or v.get('views') is None or canal_pequeno_sem_valor(v, *canal_pequeno):
            continue
        fator = v.get('fator_canal')
        if not ((fator is not None and fator >= FATOR_PAUTA)
                or (v.get('categoria') or '').startswith('Conteúdo')):
            continue
        base = v['nota_24h'] if v.get('nota_24h') is not None else v.get('nota_painel')
        if base is None:
            continue
        agora_vh, desde = v.get('ritmo_agora'), v.get('ritmo_desde')
        acelerando = bool(agora_vh and desde and agora_vh > 1.2 * desde)
        titulo = termos_do_titulo(v['titulo'])
        do_titulo = chaves_titulo(v['titulo'])
        nichos = [n for n in v['nichos'] if n not in chaves or chaves[n] & do_titulo]
        if not nichos:
            continue
        melhor = None
        for nicho in nichos:
            for item in assuntos_por_nicho.get(nicho, []):
                if item['termo'] not in titulo:
                    continue
                if nicho in chaves and chaves_titulo(item['termo']) <= chaves[nicho] | {'ia'}:
                    continue  # termo que só repete o nicho
                # par de palavras antes de palavra solta; depois o maior peso
                ordem = (' ' in item['termo'], item['peso'])
                if melhor is None or ordem > melhor[2]:
                    melhor = (nicho, item['termo'], ordem)
        nicho, termo = (melhor[0], melhor[1]) if melhor else (nichos[0], None)
        refs = []
        if termo:
            refs = sorted((o for o in videos if o['id'] != v['id'] and not o.get('indisponivel')
                           and nicho in o['nichos'] and termo in termos_do_titulo(o['titulo'])),
                          key=lambda o: (-(o.get('views') or 0), o['id']))
        nota = base + math.log1p(fator or 0) + 0.5 * min(len(refs), 4) + (0.5 if acelerando else 0)
        candidatos.append(dict(id=v['id'], nicho=nicho, termo=termo, confirmacoes=len(refs),
                               refs=[o['id'] for o in refs[:3]], acelerando=acelerando, nota=nota))
    escolhidas, termos, por_nicho = [], set(), defaultdict(int)
    for s in sorted(candidatos, key=lambda s: (-s['nota'], s['id'])):
        chave = (s['nicho'], s['termo'])
        if (s['termo'] and chave in termos) or por_nicho[s['nicho']] >= SUGESTOES_POR_NICHO:
            continue
        termos.add(chave)
        por_nicho[s['nicho']] += 1
        escolhidas.append(s)
        if len(escolhidas) >= SUGESTOES_TOTAL:
            break
    return escolhidas


def montar(db, agora, config=None):
    videos = []
    for linha in db.execute('SELECT * FROM videos ORDER BY id'):
        video = dict(linha)
        video['nichos'] = [r[0] for r in db.execute('SELECT nicho FROM video_nichos WHERE video_id=? ORDER BY nicho', (video['id'],))]
        video['fotos'] = [dict(r) for r in db.execute('SELECT * FROM fotos WHERE id=? ORDER BY dia', (video['id'],))]
        video['medidas'] = [dict(r) for r in db.execute(
            'SELECT instante, views, inscritos, origem FROM medidas WHERE id=? ORDER BY instante', (video['id'],))]
        video['ultima_foto'] = instante_de(video['fotos'][-1]).isoformat() if video['fotos'] else None
        video.update(calcular(video['publicado'], video['fotos'], agora))
        cache = db.execute('SELECT * FROM canais WHERE channel_id=?', (video['channel_id'],)).fetchone()
        base = dict(cache) if cache else {}
        if base.get('amostra') is not None:
            base.update(linha_base(json.loads(base['amostra']), video['id'], agora))
        inscritos = numero(video['fotos'][-1].get('inscritos')) if video['fotos'] else None
        if inscritos is None:
            inscritos = numero(base.get('inscritos'))
        video['inscritos'] = inscritos
        atualizar_com_medida(video)
        video.update(detectar(video['titulo'], video.get('descricao'), (config or {}).get('pessoas')))
        video.update(classificar(video['views'], base.get('mediana_views'), inscritos,
                                video['pessoa'], video['formato_convidado'], video['trecho_convidado']))
        video['n_amostra'] = base.get('n_amostra', 0)
        video['canal_atualizado'] = base.get('atualizado')
        video['notas'] = {}
        video['nota'] = 0
        videos.append(video)
    nichos = [r[0] for r in db.execute('SELECT nome FROM nichos ORDER BY nome')]
    ativos = [v for v in videos if not v['indisponivel']]
    for nicho in nichos:
        grupo = [v for v in ativos if nicho in v['nichos']]
        velocidades = [v['velocidade'] for v in grupo if v['velocidade'] is not None]
        media = statistics.mean(velocidades) if velocidades else 0
        desvio = statistics.pstdev(velocidades) if velocidades else 0
        for v in grupo:
            z = (v['velocidade'] - media) / desvio if desvio and v['velocidade'] is not None else 0
            v['notas'][nicho] = z + math.log1p(v['multiplicador'] or 0)
    for v in videos:
        v['nota'] = max(v['notas'].values(), default=0)
    tendencias = {n: assuntos([v for v in ativos if n in v['nichos']]) for n in nichos}
    return dict(videos=videos, nichos=nichos, assuntos={'geral': assuntos(ativos), 'nichos': tendencias},
                porque={'geral': resumir(ativos),
                        'nichos': {n: resumir([v for v in ativos if n in v['nichos']], n) for n in nichos}})


def formatar(valor, contagem=False):
    # Contagens (inscritos, mediana) sem casa decimal; razões e % com uma.
    modelo = '{:,.0f}' if contagem else '{:,.1f}'
    return modelo.format(valor).replace(',', '_').replace('.', ',').replace('_', '.')


def classificar(views, mediana, inscritos, pessoa=None, convidado=False, trecho=None):
    views, mediana, inscritos = numero(views), numero(mediana), numero(inscritos)
    porte = (None if inscritos is None else 'pequeno' if inscritos < PORTE_PEQUENO
             else 'grande' if inscritos > PORTE_GRANDE else 'médio')
    fator = views / mediana if views is not None and mediana else None
    sinal = bool(pessoa or convidado)
    if fator is None:
        categoria = 'Sem dados'
        motivo = 'Sem views confirmadas ou linha de base positiva do canal.'
    else:
        if fator >= FATOR_CONTEUDO:
            categoria = 'Conteúdo + quem fala' if sinal else 'Conteúdo'
        elif fator >= FATOR_CONVIDADO and sinal:
            categoria = 'Quem fala'
        elif fator < FATOR_CONVIDADO and porte == 'grande':
            categoria = 'Quem posta'
        else:
            categoria = 'Misto'
        motivo = f'{formatar(fator)}× o normal do canal (mediana {formatar(mediana, True)})'
        motivo += f' · canal {porte} ({formatar(inscritos, True)} inscritos)' if porte else ' · porte desconhecido'
        if sinal:
            motivo += f' · sinal de convidado: {pessoa or trecho or "formato com convidado"}'
    return dict(fator_canal=fator, mediana_views=mediana, porte=porte,
                categoria=categoria, motivo=motivo)


def resumir(videos, nicho='geral'):
    videos = [v for v in videos if not v.get('indisponivel') and v['views'] is not None]
    total_views = sum(v['views'] for v in videos)
    categorias = []
    for categoria in CATEGORIAS:
        grupo = [v for v in videos if v['categoria'] == categoria]
        views = sum(v['views'] for v in grupo)
        categorias.append(dict(categoria=categoria, videos=len(grupo), views=views,
                               pct_videos=100 * len(grupo) / len(videos) if videos else 0,
                               pct_views=100 * views / total_views if total_views else 0))
    prefixo = 'No geral' if nicho == 'geral' else f'Em {nicho}'
    pesos = {c['categoria']: c['pct_views'] for c in categorias}
    conteudo = pesos['Conteúdo'] + pesos['Conteúdo + quem fala']
    if not videos or not total_views:
        conclusao = f'{prefixo}, ainda não há views suficientes para uma conclusão.'
    elif pesos['Sem dados'] >= 50:
        conclusao = f'{prefixo}, {formatar(pesos["Sem dados"])}% das views estão sem linha de base; ainda não é possível concluir.'
    elif conteudo > 50:
        conclusao = f'{prefixo}, {formatar(conteudo)}% das views vêm de vídeos com pelo menos 3× o normal do canal: o sinal de CONTEÚDO predomina.'
    elif pesos['Quem posta'] > 50:
        conclusao = f'{prefixo}, {formatar(pesos["Quem posta"])}% das views estão em canais grandes no ritmo normal: o sinal de QUEM POSTA predomina.'
    elif pesos['Quem fala'] > 50:
        conclusao = f'{prefixo}, {formatar(pesos["Quem fala"])}% das views têm sinal de convidado e superam o normal: o sinal de QUEM FALA predomina.'
    else:
        conclusao = f'{prefixo}, as views se distribuem entre sinais mistos, sem predominância clara.'
    bolha = furaram_bolha(videos, minimo_views=0, limite=5)
    return dict(categorias=categorias, total_videos=len(videos), total_views=total_views,
                conclusao=conclusao, furaram_bolha=[v['id'] for v in bolha])


def furaram_bolha(videos, minimo_views, limite=None):
    candidatos = (v for v in videos if not v['indisponivel'] and (v['views'] or 0) > minimo_views
                  and (v['fator_canal'] or 0) >= FATOR_CONTEUDO and v['porte'] in ('pequeno', 'médio'))
    return sorted(candidatos, key=lambda v: (-v['fator_canal'], v['id']))[:limite]
