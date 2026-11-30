import math
import unittest
from datetime import datetime, timezone
from datetime import timedelta
from bombando.metricas import canal_pequeno_sem_valor, sugestoes, bonus_relevancia, calcular, assuntos, furaram_bolha, velocidade_recente, ultimas_24h, ritmo_agora
from bombando.painel import pontos_crescimento, idade_txt, curto, enxugar, ORDENS


class MetricasTest(unittest.TestCase):
    def setUp(self):
        self.agora = datetime(2026, 11, 12, tzinfo=timezone.utc)

    def test_numeros_conhecidos_e_dia_pulado(self):
        fotos = [dict(dia='2026-11-10', views=2400, inscritos=1000),
                 dict(dia='2026-11-12', views=4800, inscritos=1000)]
        m = calcular('2026-11-10T00:00:00+00:00', fotos, self.agora)
        self.assertEqual(m, dict(idade_h=48, views=4800, velocidade=100,
                                ganho_24h=1200, multiplicador=4.8))

    def test_ausentes_zero_e_publicacao_futura(self):
        m = calcular(None, [], self.agora)
        self.assertTrue(all(v is None for v in m.values()))
        m = calcular('2026-11-13T00:00:00+00:00',
                     [dict(dia='2026-11-12', views=0, inscritos=0)], self.agora)
        self.assertEqual(m['idade_h'], 0)
        self.assertEqual(m['velocidade'], 0)
        self.assertIsNone(m['multiplicador'])

    def test_foto_antiga_nao_e_ganho_de_hoje(self):
        fotos = [dict(dia='2026-11-09', views=100), dict(dia='2026-11-10', views=200)]
        self.assertIsNone(calcular(None, fotos, self.agora)['ganho_24h'])

    def test_reducao_views_preservada(self):
        fotos = [dict(dia='2026-11-11', views=200), dict(dia='2026-11-12', views=100)]
        self.assertEqual(calcular(None, fotos, self.agora)['ganho_24h'], -100)

    def test_ritmo_recente_usa_medicoes_e_limita_janela(self):
        fotos = [dict(dia='2026-11-04', views=1000), dict(dia='2026-11-08', views=2400),
                 dict(dia='2026-11-10', views=None), dict(dia='2026-11-11', views=9600)]
        self.assertEqual(velocidade_recente(fotos, self.agora.date()), 100)
        self.assertIsNone(velocidade_recente(fotos[2:], self.agora.date()))
        self.assertIsNone(velocidade_recente(fotos, datetime(2026, 11, 13).date()))
        self.assertIsNone(velocidade_recente([fotos[0], fotos[-1]], self.agora.date()))

    def test_bonus_privilegia_ritmo_retomada_e_idade_com_procura(self):
        novo = dict(velocidade_recente=400, velocidade=400, idade_h=24)
        antigo = dict(novo, idade_h=720)
        retomada = dict(antigo, velocidade=50)
        parado = dict(antigo, velocidade_recente=0)
        self.assertGreater(bonus_relevancia(retomada), bonus_relevancia(antigo))
        self.assertGreater(bonus_relevancia(antigo), bonus_relevancia(novo))
        self.assertEqual(bonus_relevancia(parado), 0)

    def test_bolha_corte_estrito_e_limite(self):
        videos = [dict(id=str(i), views=50_001, fator_canal=i+3, porte='pequeno',
                       indisponivel=False) for i in range(12)]
        videos[11]['views'] = 50_000
        videos[10]['indisponivel'] = True
        videos.append(dict(videos[0], id='grande', porte='grande', fator_canal=90))
        self.assertEqual([v['id'] for v in furaram_bolha(videos, 50_000, 10)],
                         [str(i) for i in reversed(range(10))])

    def test_assuntos_peso_stopwords_e_bigramas(self):
        videos = [dict(titulo='The agentes inteligentes e IA', nota=2, velocidade=100),
                  dict(titulo='Agentes inteligentes para tarefas', nota=1, velocidade=50)]
        pesos = {t['termo']: t['peso'] for t in assuntos(videos)}
        self.assertEqual(pesos['agentes inteligentes'], 150)
        self.assertNotIn('the', pesos)
        self.assertNotIn('e', pesos)
        self.assertNotIn('inteligentes ia', pesos)
        self.assertLessEqual(len(pesos), 15)

    def test_crescimento_comeca_na_publicacao(self):
        fotos = [dict(dia='2026-11-11', views=100), dict(dia='2026-11-12', views=400)]
        pontos = pontos_crescimento(fotos, 30, self.agora)
        self.assertEqual([(round(h), v) for h, v, _ in pontos], [(0, 0), (6, 100), (30, 400)])
        self.assertEqual(pontos[-1][2], '12/11')
        self.assertEqual(pontos_crescimento([], 30, self.agora), [(0.0, 0, 'publicado')])
        # foto anterior à publicação (idade menor que a diferença de dias) é descartada
        self.assertEqual(len(pontos_crescimento(fotos, 5, self.agora)), 2)

    def test_idade_e_numero_curto(self):
        self.assertEqual(idade_txt(5.4), '5 h')
        self.assertEqual(idade_txt(50), '2 d 2 h')
        self.assertEqual(idade_txt(None), '—')
        self.assertEqual(curto(1_234_567), '1,2 mi')
        self.assertEqual(curto(34_000), '34 mil')
        self.assertEqual(set(ORDENS), {'nota', 'titulo', 'inscritos', 'idade_h', 'velocidade_recente', 'velocidade',
                                     'ganho_24h', 'multiplicador', 'fator_canal', 'views', 'novos'})


class TresRodadasTest(unittest.TestCase):
    """Rodadas às 06h, 12h e 19h: as contas usam a hora real das medições."""
    agora = datetime(2026, 11, 12, 22, tzinfo=timezone.utc)

    def test_ganho_e_ritmo_dividem_pelas_horas_reais(self):
        # Ontem às 19h (22 UTC), hoje às 06h (09 UTC): 11 h, não 24 h.
        fotos = [dict(dia='2026-11-11', views=1000, instante='2026-11-11T22:00:00+00:00'),
                 dict(dia='2026-11-12', views=2100, instante='2026-11-12T09:00:00+00:00')]
        self.assertAlmostEqual(calcular(None, fotos, self.agora)['ganho_24h'], 1100 * 24 / 11)
        self.assertAlmostEqual(velocidade_recente(fotos, self.agora.date()), 100)

    def test_foto_antiga_sem_hora_vale_0715(self):
        fotos = [dict(dia='2026-11-11', views=1000),
                 dict(dia='2026-11-12', views=2000, instante='2026-11-12T09:15:00+00:00')]
        self.assertAlmostEqual(velocidade_recente(fotos, self.agora.date()), 1000 / 23)

    def test_ritmo_agora_ignora_medidas_muito_proximas(self):
        medidas = [dict(instante='2026-11-12T09:00:00+00:00', views=1000),
                   dict(instante='2026-11-12T15:00:00+00:00', views=4000),
                   dict(instante='2026-11-12T15:30:00+00:00', views=4100)]
        ritmo, ganho, horas = ritmo_agora(medidas)
        self.assertAlmostEqual(horas, 6.5)
        self.assertEqual(ganho, 3100)
        self.assertIsNone(ritmo_agora(medidas[1:])[0])

    def test_janela_48h_usa_ritmo_agora_e_sai_depois(self):
        base = dict(indisponivel=0, views=4000, views_busca=None, multiplicador=None, achado_24h=None,
                    ultima_foto='2026-11-12T09:00:00+00:00',
                    medidas=[dict(instante='2026-11-12T09:00:00+00:00', views=1000),
                             dict(instante='2026-11-12T15:00:00+00:00', views=4000)])
        r = ultimas_24h(dict(base, idade_h=30), self.agora)
        self.assertAlmostEqual(r['ritmo_agora'], 500)
        self.assertAlmostEqual(r['ritmo_24h'], 500)
        self.assertAlmostEqual(r['ritmo_desde'], 4000 / 30)
        self.assertEqual(r['views_48h'], 4000)
        self.assertIsNone(ultimas_24h(dict(base, idade_h=49), self.agora))
        sem_data = dict(base, idade_h=None, medidas=[], achado_24h=(self.agora - timedelta(hours=30)).isoformat())
        self.assertAlmostEqual(ultimas_24h(sem_data, self.agora)['ritmo_24h'], 4000 / 54)

    def test_pontos_misturam_fotos_antigas_e_medidas_com_hora(self):
        fotos = [dict(dia='2026-11-11', views=100)]
        medidas = [dict(instante='2026-11-12T15:00:00+00:00', views=300),
                   dict(instante='2026-11-12T22:00:00+00:00', views=500)]
        pontos = pontos_crescimento(fotos, 40, self.agora, medidas)
        self.assertEqual([(round(h), v) for h, v, _ in pontos], [(0, 0), (16, 100), (33, 300), (40, 500)])
        self.assertEqual(pontos[-1][2], '12/11 19h')


class EnxugarTest(unittest.TestCase):
    def test_corta_sem_valor_e_guarda_titulo(self):
        video = lambda i, **k: dict(dict(id=i, titulo='T' + i, indisponivel=0, views=None, nota_24h=None,
                                         descricao='longa', fotos=[]), **k)
        dados = dict(videos=[video('grande', views=5000), video('recente', views=50, nota_24h=1.0),
                             video('nunca'), video('pequeno', views=10), video('reserva', views=20),
                             video('privado', views=9000, indisponivel=1)],
                     destaques=dict(bolha=['grande', 'nunca'], quentes={'n': ['reserva', 'pequeno']},
                                    recentes={'n': ['recente']}))
        dados['destaques']['quentes']['n'] = ['reserva'] + ['x%d' % i for i in range(9)] + ['pequeno']
        enxugar(dados, 1000)
        self.assertEqual([v['id'] for v in dados['videos']], ['grande', 'recente', 'reserva'])
        self.assertEqual(set(dados['titulos']), {'nunca', 'pequeno', 'privado'})
        self.assertEqual(dados['destaques']['bolha'], ['grande'])
        self.assertEqual(dados['destaques']['quentes']['n'], ['reserva'])
        self.assertNotIn('descricao', dados['videos'][0])


class MedidaMaisNovaTest(unittest.TestCase):
    def test_rodada_das_19h_usa_views_da_medida_e_nao_da_foto_da_manha(self):
        import tempfile
        from pathlib import Path
        from bombando.banco import abrir
        from bombando.metricas import montar
        with tempfile.TemporaryDirectory() as pasta:
            db = abrir(Path(pasta) / 'b.db')
            with db:
                db.execute("INSERT INTO videos (id,titulo,descoberto,publicado) VALUES ('v1','T','2026-11-12T01:00:00+00:00','2026-11-12T00:00:00+00:00')")
                db.execute("INSERT INTO nichos VALUES ('n')")
                db.execute("INSERT INTO video_nichos VALUES ('v1','n')")
                db.execute("INSERT INTO fotos (id,dia,views,inscritos,instante) VALUES ('v1','2026-11-12',1000,100,'2026-11-12T09:00:00+00:00')")
                db.execute("INSERT INTO medidas VALUES ('v1','2026-11-12T09:00:00+00:00',1000,100,'detalhe')")
                db.execute("INSERT INTO medidas VALUES ('v1','2026-11-12T22:00:00+00:00',9000,NULL,'busca')")
                db.execute("INSERT INTO medidas VALUES ('v1','2026-11-12T22:00:00+00:00',10000,100,'detalhe')")
            v = montar(db, datetime(2026, 11, 12, 22, tzinfo=timezone.utc))['videos'][0]
            db.close()
        self.assertEqual(v['views'], 10000)
        self.assertAlmostEqual(v['velocidade'], 10000 / 22)
        self.assertEqual(v['multiplicador'], 100)
        r = ultimas_24h(v, datetime(2026, 11, 12, 22, tzinfo=timezone.utc))
        self.assertEqual(r['views_48h'], 10000)
        self.assertAlmostEqual(r['ritmo_agora'], 9000 / 13)


class SugestoesTest(unittest.TestCase):
    def video(self, id, titulo, fator=None, categoria='Quem posta', nota=1.0, views=1000, nichos=('ia',), **extra):
        return dict(id=id, titulo=titulo, fator_canal=fator, categoria=categoria, nota_painel=nota,
                    nota_24h=None, views=views, nichos=list(nichos), indisponivel=0, **extra)

    def test_assunto_puxou_confirmacao_e_um_por_termo(self):
        assuntos = {'ia': [dict(termo='claude code', peso=500, videos=3), dict(termo='agentes', peso=100, videos=2)]}
        videos = [
            self.video('a', 'Claude Code em 5 minutos', fator=6, nota=2),
            self.video('b', 'Tutorial claude code completo', fator=3, nota=1),
            self.video('c', 'Claude Code para iniciantes', fator=1, nota=5, views=90000),  # canal grande: não é pauta
            self.video('d', 'Agentes que trabalham sozinhos', categoria='Conteúdo', nota=0,
                       ritmo_agora=300, ritmo_desde=100),
            self.video('e', 'Vídeo indisponível', fator=9, indisponivel_=1),
        ]
        videos[4]['indisponivel'] = 1
        r = sugestoes(videos, assuntos)
        self.assertEqual([s['id'] for s in r], ['a', 'd'])  # 'b' tem o mesmo termo que 'a'
        self.assertEqual(r[0]['termo'], 'claude code')
        self.assertEqual(r[0]['confirmacoes'], 2)
        self.assertEqual(r[0]['refs'], ['c', 'b'])  # mais views primeiro
        self.assertTrue(r[1]['acelerando'])
        self.assertEqual(r[1]['termo'], 'agentes')

    def test_teto_por_nicho_e_sem_termo(self):
        videos = [self.video(f'v{i}', f'título solto {i}', fator=5, nota=i) for i in range(5)]
        r = sugestoes(videos, {})
        self.assertEqual(len(r), 3)
        self.assertEqual([s['id'] for s in r], ['v4', 'v3', 'v2'])
        self.assertIsNone(r[0]['termo'])


class CanalPequenoTest(unittest.TestCase):
    def test_regra_50k_inscritos_100k_views(self):
        corta = lambda **v: canal_pequeno_sem_valor(v, 50_000, 100_000)
        self.assertTrue(corta(inscritos=1_400, views=99_999))
        self.assertFalse(corta(inscritos=1_400, views=100_000))
        self.assertFalse(corta(inscritos=50_000, views=10))       # não é pequeno
        self.assertFalse(corta(inscritos=None, views=10))         # inscritos desconhecidos não cortam
        self.assertTrue(corta(inscritos=10, views=None))          # sem views não prova valor
        self.assertFalse(corta(inscritos=10, views=5, views_48h=150_000))  # medição de 48 h vale primeiro

    def test_pautas_ignoram_canal_pequeno_com_poucas_views(self):
        base = dict(categoria='Conteúdo', nota_painel=1, nota_24h=None, nichos=['ia'], indisponivel=0)
        videos = [dict(base, id='pequeno', titulo='a', fator_canal=50, inscritos=1_000, views=40_000),
                  dict(base, id='viral', titulo='b', fator_canal=50, inscritos=1_000, views=300_000)]
        self.assertEqual([s['id'] for s in sugestoes(videos, {}, canal_pequeno=(50_000, 100_000))], ['viral'])
