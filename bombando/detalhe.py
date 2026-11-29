"""Acompanha a janela recente: uma foto diária por vídeo e medições extras dos de até 48 h."""
from datetime import datetime, timedelta, timezone
from .fonte import Indisponivel
from .metricas import calcular, numero


def candidatos(db, config, agora, nicho=None):
    limite = (agora - timedelta(days=config['dias_acompanhar'])).isoformat()
    linhas = db.execute('''SELECT * FROM videos WHERE descoberto>=? AND indisponivel=0
        AND NOT EXISTS (SELECT 1 FROM fotos WHERE fotos.id=videos.id AND dia=?)
        AND (? IS NULL OR EXISTS (SELECT 1 FROM video_nichos WHERE video_id=videos.id AND nicho=?))''',
        (limite, agora.date().isoformat(), nicho, nicho)).fetchall()
    recente = (agora - timedelta(hours=24)).isoformat()

    def prioridade(video):
        # Achado pela busca "enviados hoje": passa na frente, ou não teria data nem views a tempo.
        if (video['achado_24h'] or '') >= recente and (video['publicado'] or '9') >= recente:
            return (0, -(video['views_busca'] or 0), video['descoberto'], video['id'])
        fotos = [dict(r) for r in db.execute('SELECT * FROM fotos WHERE id=? ORDER BY dia', (video['id'],))]
        instante = agora
        if fotos:
            instante = datetime.fromisoformat(fotos[-1]['dia']).replace(tzinfo=timezone.utc) + timedelta(hours=12)
        velocidade = calcular(video['publicado'], fotos, instante)['velocidade']
        return (1, -(velocidade or 0), video['descoberto'], video['id'])
    return sorted(linhas, key=prioridade)[:config['max_detalhes_por_rodada']]


def candidatos_recentes(db, config, agora, nicho=None):
    """Vídeos de até `janela_recentes_h` sem medição de detalhe nas últimas `intervalo_recentes_h`.

    Rodam antes da foto diária e têm teto próprio, para não roubar vagas dos demais."""
    janela = (agora - timedelta(hours=config['janela_recentes_h'])).isoformat()
    intervalo = (agora - timedelta(hours=config['intervalo_recentes_h'])).isoformat()
    linhas = db.execute('''SELECT * FROM videos WHERE indisponivel=0
        AND (publicado>=? OR (publicado IS NULL AND achado_24h>=?))
        AND NOT EXISTS (SELECT 1 FROM medidas WHERE medidas.id=videos.id
                        AND origem='detalhe' AND instante>?)
        AND (? IS NULL OR EXISTS (SELECT 1 FROM video_nichos WHERE video_id=videos.id AND nicho=?))''',
        (janela, janela, intervalo, nicho, nicho)).fetchall()

    def views(video):
        ultima = db.execute('SELECT views FROM medidas WHERE id=? ORDER BY instante DESC LIMIT 1',
                            (video['id'],)).fetchone()
        return (ultima['views'] if ultima and ultima['views'] is not None else video['views_busca']) or 0
    return sorted(linhas, key=lambda v: (-views(v), v['id']))[:config['max_recentes_por_rodada']]


def medir(db, fonte, video, agora, registrar):
    try:
        dados = fonte.obter('detalhes', video['id'])
        publicado = None
        if dados.get('timestamp') is not None:
            publicado = datetime.fromtimestamp(dados['timestamp'], timezone.utc).isoformat()
        elif dados.get('upload_date'):
            publicado = datetime.strptime(dados['upload_date'], '%Y%m%d').replace(tzinfo=timezone.utc).isoformat()
        views, likes, comentarios, inscritos = (numero(dados.get(campo)) for campo in
            ('view_count', 'like_count', 'comment_count', 'channel_follower_count'))
        with db:
            db.execute('''UPDATE videos SET publicado=COALESCE(?,publicado),
                descricao=COALESCE(?,descricao), channel_id=COALESCE(?,channel_id),
                canal=COALESCE(?,canal) WHERE id=?''',
                (publicado, dados.get('description'), dados.get('channel_id'),
                 dados.get('channel'), video['id']))
            # A foto do dia é a primeira medição do dia; as seguintes só viram medidas.
            db.execute('''INSERT OR IGNORE INTO fotos (id,dia,views,likes,comentarios,inscritos,instante)
                VALUES (?,?,?,?,?,?,?)''', (video['id'], agora.date().isoformat(), views, likes,
                comentarios, inscritos, agora.isoformat()))
            db.execute('INSERT OR IGNORE INTO medidas VALUES (?,?,?,?,?)',
                       (video['id'], agora.isoformat(), views, inscritos, 'detalhe'))
        return True
    except Indisponivel as erro:
        with db:
            db.execute('UPDATE videos SET indisponivel=1 WHERE id=?', (video['id'],))
        registrar(f"vídeo {video['id']} indisponível: {erro}")
    except Exception as erro:
        registrar(f"vídeo {video['id']}: {erro}")
    return False


def acompanhar(db, fonte, agora, registrar, nicho=None):
    total = 0
    for video in candidatos_recentes(db, fonte.config, agora, nicho):
        total += medir(db, fonte, video, agora, registrar)
    for video in candidatos(db, fonte.config, agora, nicho):
        total += medir(db, fonte, video, agora, registrar)
    return total
