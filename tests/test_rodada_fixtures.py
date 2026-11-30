import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timedelta, timezone
import fcntl
import io
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from bombando.banco import abrir
from bombando.detalhe import candidatos
from bombando.fonte import Fonte, Indisponivel
from bombando.metricas import montar
from bombando.rodada import executar

RAIZ = Path(__file__).resolve().parents[1]


class RodadaTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.raiz = Path(self.temp.name)
        shutil.copy(RAIZ / 'config.json', self.raiz / 'config.json')
        shutil.copytree(RAIZ / 'tests/fixtures', self.raiz / 'fixtures')
        self.args = argparse.Namespace(fixtures=self.raiz / 'fixtures', so_painel=False, nicho=None)

    def rodar(self):
        saida = io.StringIO()
        with patch('subprocess.run', side_effect=AssertionError('Rede proibida nos testes de integração')), redirect_stdout(saida), redirect_stderr(saida):
            codigo = executar(self.args, self.raiz)
        return codigo, saida.getvalue()

    def dados(self):
        return json.loads((self.raiz / 'painel/dados.json').read_text())

    def alterar_fixture(self, arquivo, alterar):
        caminho = self.raiz / 'fixtures' / arquivo
        dados = json.loads(caminho.read_text())
        alterar(dados)
        caminho.write_text(json.dumps(dados))

    def test_rodada_inteira_indisponivel_e_idempotencia(self):
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.assertIn('rodada ok: 17 nichos, 3 novos, 2 fotos, 1 erros', saida)
        pagina = (self.raiz / 'painel/index.html').read_text()
        self.assertIn('Agentes de IA automatizam tarefas', pagina)
        self.assertIn('function grafico', pagina)
        self.assertNotIn('<script src=', pagina)
        estatico = pagina.split('<script id="dados"')[0]
        self.assertIn('id="lista-feito"', estatico)
        self.assertIn('href="#completa24"', estatico)
        self.assertIn('Dicas e configurações', estatico)
        self.assertIn('id="lista-sugestoes"', estatico)
        self.assertIn('sugestoes', self.dados()['destaques'])
        self.assertIn('data-quentes="chatgpt"', estatico)
        self.assertIn('O que cada opção de ordenação quer dizer', estatico)
        dados = self.dados()
        nichos_configurados = json.loads((self.raiz / 'config.json').read_text())['nichos']
        self.assertEqual(dados['nichos'], sorted(n['nome'] for n in nichos_configurados if n['ativo']))
        # Indisponível não vai para o painel: fica só o título, para "Já fiz"/"Ocultei".
        self.assertEqual(sum(v['indisponivel'] for v in dados['videos']), 0)
        self.assertIn('Vídeo privado de demonstração', dados['titulos'].values())
        self.assertNotIn('descricao', dados['videos'][0])
        self.assertEqual(len(dados['videos'][0]['nichos']), 7)
        self.assertEqual(dados['destaques']['bolha'], [])
        self.assertEqual(set(dados['destaques']['quentes']['chatgpt']), {'iaDemo00001', 'n8nDemo0001'})
        self.assertEqual(dados['videos'][0]['pontos'][0], [0.0, 0, 'publicado'])
        self.assertGreater(len(dados['videos'][0]['pontos']), 1)
        self.assertEqual(len(list((self.raiz / 'painel/historico').glob('*.html'))), 1)
        embutido = pagina.split('<script id="dados" type="application/json">')[1].split('</script>')[0]
        self.assertEqual(json.loads(embutido), dados)
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0)
        self.assertIn('0 novos, 0 fotos', saida)
        db = sqlite3.connect(self.raiz / 'dados/bombando.db')
        self.addCleanup(db.close)
        self.assertEqual(db.execute('SELECT COUNT(*) FROM fotos').fetchone()[0], 2)

    def test_falha_parcial_e_falha_total(self):
        self.alterar_fixture('buscas.json', lambda d: d.update({'chatgpt': {'erro': 'timeout'}}))
        self.assertEqual(self.rodar()[0], 0)
        self.assertEqual(self.dados()['rodada']['nichos'], 16)
        self.alterar_fixture('buscas.json', lambda d: d.update({k: {'erro': 'timeout'} for k in d}))
        self.assertEqual(self.rodar()[0], 1)
        self.assertEqual(self.dados()['rodada']['nichos'], 0)

    def test_so_painel_preserva_ultima_rodada(self):
        self.rodar()
        antes = self.dados()['rodada']
        self.args.so_painel = True
        with patch.object(Fonte, 'obter', side_effect=AssertionError('não pode coletar')):
            self.assertEqual(self.rodar()[0], 0)
        self.assertEqual(self.dados()['rodada'], antes)

    def test_nicho_filtro_e_inexistente(self):
        self.args.nicho = 'chatgpt'
        self.assertEqual(self.rodar()[0], 0)
        self.assertEqual(self.dados()['nichos'], ['chatgpt'])
        self.args.nicho = 'não existe'
        self.assertEqual(self.rodar()[0], 1)

    def test_lock_nao_inicia_segunda_rodada(self):
        (self.raiz / 'dados').mkdir()
        with (self.raiz / 'dados/.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            codigo, saida = self.rodar()
        self.assertEqual(codigo, 0)
        self.assertIn('já em execução', saida)
        self.assertFalse((self.raiz / 'dados/bombando.db').exists())

    def test_erro_transitorio_nao_marca_indisponivel(self):
        self.alterar_fixture('detalhes.json', lambda d: d.update({'iaDemo00001': {'erro': '429 Too Many Requests'}}))
        self.assertEqual(self.rodar()[0], 0)
        db = sqlite3.connect(self.raiz / 'dados/bombando.db')
        self.addCleanup(db.close)
        self.assertEqual(db.execute("SELECT indisponivel FROM videos WHERE id='iaDemo00001'").fetchone()[0], 0)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM fotos WHERE id='iaDemo00001'").fetchone()[0], 0)

    def test_entrada_invalida_nao_descarta_as_demais(self):
        self.alterar_fixture('buscas.json', lambda d: d['chatgpt']['entries'].insert(0, None))
        self.args.nicho = 'chatgpt'
        self.assertEqual(self.rodar()[0], 0)
        dados = self.dados()
        self.assertEqual(len(dados['videos']) + len(dados['titulos']), 3)

    def test_escapa_titulos_e_json(self):
        malicioso = '</script><img src=x onerror=alert(1)>'
        self.alterar_fixture('buscas.json', lambda d: d['chatgpt']['entries'][0].update(title=malicioso))
        self.args.nicho = 'chatgpt'
        self.rodar()
        pagina = (self.raiz / 'painel/index.html').read_text()
        self.assertNotIn(malicioso, pagina)
        self.assertIn('\\u003c/script', pagina)
        self.assertEqual(self.dados()['videos'][0]['titulo'], malicioso)

    def test_limite_janela_prioridade_e_nota(self):
        self.rodar()
        db = abrir(self.raiz / 'dados/bombando.db')
        self.addCleanup(db.close)
        agora = datetime.now(timezone.utc)
        ontem = (agora.date() - timedelta(days=1)).isoformat()
        publicado = (agora - timedelta(days=3)).isoformat()
        with db:
            db.execute('UPDATE fotos SET dia=?', (ontem,))
            db.execute('UPDATE videos SET publicado=?', (publicado,))
            db.execute('UPDATE fotos SET views=1000,inscritos=100 WHERE id=?', ('iaDemo00001',))
            db.execute('UPDATE fotos SET views=3000,inscritos=100 WHERE id=?', ('n8nDemo0001',))
        config = json.loads((self.raiz / 'config.json').read_text())
        config['max_detalhes_por_rodada'] = 1
        self.assertEqual([v['id'] for v in candidatos(db, config, agora)], ['n8nDemo0001'])
        videos = montar(db, agora)['videos']
        import math
        self.assertAlmostEqual(videos[0]['nota'], -1 + math.log1p(10))
        with db:
            db.execute('UPDATE videos SET descoberto=? WHERE id=?', ((agora - timedelta(days=8)).isoformat(), 'n8nDemo0001'))
        self.assertEqual([v['id'] for v in candidatos(db, config, agora)], ['iaDemo00001'])


    def test_ultimas_24h_busca_prioridade_e_secao(self):
        agora = datetime.now(timezone.utc)
        def novo(buscas):
            buscas['chatgpt'] = {'entries': [
                {'id': 'hojeRapido1', 'title': 'Lançado hoje e voando', 'channel': 'Canal Novo',
                 'channel_id': 'UCnovo1', 'view_count': 9000},
                {'id': 'hojeLento01', 'title': 'Lançado hoje devagar', 'channel': 'Canal Novo',
                 'channel_id': 'UCnovo1', 'view_count': 500}]}
        self.alterar_fixture('buscas24h.json', novo)
        def detalhes(d):
            d['hojeRapido1'] = {'timestamp': int((agora - timedelta(hours=3)).timestamp()),
                                'view_count': 9000, 'channel_follower_count': 1000}
            d['hojeLento01'] = {'timestamp': int((agora - timedelta(hours=10)).timestamp()),
                                'view_count': 500, 'channel_follower_count': 1000}
        self.alterar_fixture('detalhes.json', detalhes)
        self.alterar_fixture('canais.json', lambda c: c.setdefault('UCnovo1', {'entries': []}))
        codigo, saida = self.rodar()
        self.assertEqual(codigo, 0, saida)
        self.assertIn('5 novos, 4 fotos', saida)
        dados = self.dados()
        self.assertEqual(dados['destaques']['recentes']['chatgpt'], ['hojeRapido1', 'hojeLento01'])
        self.assertNotIn('iaDemo00001', dados['destaques']['recentes']['claude code'])  # publicado há dias
        porid = {v['id']: v for v in dados['videos']}
        self.assertAlmostEqual(porid['hojeRapido1']['ritmo_24h'], 3000, delta=5)
        pagina = (self.raiz / 'painel/index.html').read_text()
        self.assertIn('Bombando nas últimas 48 h', pagina)
        self.assertIn('id="min-inscritos-global"', pagina)
        self.assertIn('data-recentes="chatgpt"', pagina)
        self.assertNotIn('data-recentes="n8n', pagina)  # nicho sem vídeo de 24 h não ganha bloco
        # Achado hoje e ainda sem data: passa na frente da fila de detalhe.
        db = abrir(self.raiz / 'dados/bombando.db')
        self.addCleanup(db.close)
        with db:
            db.execute('DELETE FROM fotos')
            db.execute('UPDATE videos SET publicado=NULL WHERE id=?', ('hojeLento01',))
        config = json.loads((self.raiz / 'config.json').read_text())
        config['max_detalhes_por_rodada'] = 2
        self.assertEqual([v['id'] for v in candidatos(db, config, agora)], ['hojeRapido1', 'hojeLento01'])


    def test_rodada_extra_mede_so_recentes_com_teto_proprio(self):
        agora = datetime.now(timezone.utc)
        self.alterar_fixture('buscas24h.json', lambda b: b.update({'chatgpt': {'entries': [
            {'id': 'hojeRapido1', 'title': 'Lançado hoje', 'channel': 'Canal Novo',
             'channel_id': 'UCnovo1', 'view_count': 9000}]}}))
        self.alterar_fixture('detalhes.json', lambda d: d.update({'hojeRapido1': {
            'timestamp': int((agora - timedelta(hours=3)).timestamp()),
            'view_count': 9000, 'channel_follower_count': 1000}}))
        self.alterar_fixture('canais.json', lambda c: c.setdefault('UCnovo1', {'entries': []}))
        self.assertEqual(self.rodar()[0], 0)
        db = abrir(self.raiz / 'dados/bombando.db')
        self.addCleanup(db.close)
        config = json.loads((self.raiz / 'config.json').read_text())
        config.update(max_recentes_por_rodada=5, janela_recentes_h=48, intervalo_recentes_h=4)
        from bombando.detalhe import candidatos_recentes
        # Acabou de ser medido: a rodada seguinte, logo depois, não repete.
        self.assertEqual(candidatos_recentes(db, config, agora), [])
        # Seis horas depois (próxima rodada), só o recente volta; os antigos já têm a foto do dia.
        depois = agora + timedelta(hours=6)
        self.assertEqual([v['id'] for v in candidatos_recentes(db, config, depois)], ['hojeRapido1'])
        self.assertNotIn('hojeRapido1', [v['id'] for v in candidatos(db, config, depois)]
                         if depois.date() == agora.date() else [])
        # Depois de 48 h sai da janela.
        self.assertEqual(candidatos_recentes(db, config, agora + timedelta(hours=50)), [])
        # Medida da busca e do detalhe gravadas com hora; a foto do dia continua única.
        origens = sorted(r[0] for r in db.execute("SELECT origem FROM medidas WHERE id='hojeRapido1'"))
        self.assertEqual(origens, ['busca', 'detalhe'])
        config['max_recentes_por_rodada'] = 0
        self.assertEqual(candidatos_recentes(db, config, depois), [])


class FonteTest(unittest.TestCase):
    def test_busca_24h_usa_filtro_hoje_por_views(self):
        config = json.loads((RAIZ / 'config.json').read_text())
        retorno = subprocess.CompletedProcess([], 0, '{"entries": []}', '')
        with patch('subprocess.run', return_value=retorno) as run:
            Fonte(config).obter('buscas24h', 'claude code')
        comando = run.call_args.args[0]
        self.assertTrue(comando[-1].endswith('&sp=CAMSAggC'))
        self.assertEqual(comando[comando.index('--playlist-end') + 1], str(config['por_nicho_24h']))

    def setUp(self):
        self.config = json.loads((RAIZ / 'config.json').read_text())

    def test_comando_timeout_e_pausa_sem_executar(self):
        fonte = Fonte(self.config)
        retorno = subprocess.CompletedProcess([], 0, '{"entries": []}', '')
        with patch('subprocess.run', return_value=retorno) as run, patch('time.sleep') as sleep:
            fonte.obter('buscas', 'agentes de ia')
            fonte.obter('buscas', 'chatgpt')
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args.kwargs['timeout'], 120)
        self.assertIn('--flat-playlist', run.call_args.args[0])
        self.assertIn('&sp=EgIIAw%253D%253D', run.call_args.args[0][-1])
        sleep.assert_called_once()

    def test_timeout_propaga(self):
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired('yt-dlp', 120)):
            with self.assertRaises(subprocess.TimeoutExpired):
                Fonte(self.config).obter('detalhes', 'iaDemo00001')

    def test_privado_classificado_e_json_invalido(self):
        retorno = subprocess.CompletedProcess([], 1, '', 'ERROR: Private video')
        with patch('subprocess.run', return_value=retorno):
            with self.assertRaises(Indisponivel):
                Fonte(self.config).obter('detalhes', 'privado0001')
        retorno = subprocess.CompletedProcess([], 0, 'não é json', '')
        with patch('subprocess.run', return_value=retorno):
            with self.assertRaises(json.JSONDecodeError):
                Fonte(self.config).obter('detalhes', 'iaDemo00001')
