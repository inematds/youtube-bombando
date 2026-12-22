"""Marcas do painel gravadas no servidor ("Já fiz" / "Oculto"), para valerem em qualquer navegador.

O painel embute `dados/marcas.json` ao ser gerado; o comando regenera o painel (`rodada --so-painel`). Uma marca do navegador (localStorage) vence a do servidor;
"Voltar aos destaques" num vídeo marcado no servidor grava "restaurado" no navegador.

Uso:
  python3 -m bombando.marcas feito <video_id> [--projeto slug] [--url URL] [--nota texto]
  python3 -m bombando.marcas oculto <video_id>
  python3 -m bombando.marcas tirar <video_id>
  python3 -m bombando.marcas listar
"""
import argparse
import datetime as dt
import fcntl
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESTADOS = ('feito', 'oculto')


def caminho(raiz=RAIZ):
    return raiz / 'dados' / 'marcas.json'


def ler(raiz=RAIZ):
    try:
        dados = json.loads(caminho(raiz).read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return {k: v for k, v in dados.items() if isinstance(v, dict) and v.get('estado') in ESTADOS}


def publicar(marcas, raiz=RAIZ):
    """Grava dados/marcas.json (o painel embute este arquivo quando é gerado)."""
    texto = json.dumps(marcas, ensure_ascii=False, indent=1, sort_keys=True)
    for destino in (caminho(raiz),):
        destino.parent.mkdir(parents=True, exist_ok=True)
        tmp = destino.with_suffix('.json.tmp')
        tmp.write_text(texto, encoding='utf-8')
        tmp.replace(destino)


def alterar(video_id, estado, raiz=RAIZ, **extra):
    caminho(raiz).parent.mkdir(parents=True, exist_ok=True)
    with open(caminho(raiz).with_suffix('.lock'), 'w') as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        marcas = ler(raiz)
        if estado == 'tirar':
            marcas.pop(video_id, None)
        else:
            if estado not in ESTADOS:
                raise ValueError(f'estado inválido: {estado}')
            item = dict(estado=estado, data=dt.datetime.now().isoformat(timespec='minutes'))
            item.update({k: v for k, v in extra.items() if v})
            marcas[video_id] = item
        publicar(marcas, raiz)
        return marcas


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('acao', choices=['feito', 'oculto', 'tirar', 'listar'])
    p.add_argument('video_id', nargs='?')
    p.add_argument('--projeto')
    p.add_argument('--url')
    p.add_argument('--nota')
    p.add_argument('--sem-painel', action='store_true', help='não regenera o painel agora')
    a = p.parse_args(argv)
    if a.acao == 'listar':
        for vid, m in sorted(ler().items()):
            print(vid, m['estado'], m.get('projeto', ''), m.get('url', ''), m.get('data', ''))
        return 0
    if not a.video_id:
        p.error('falta o video_id')
    alterar(a.video_id, a.acao, projeto=a.projeto, url=a.url, nota=a.nota)
    print(f'{a.video_id}: {a.acao}')
    if not a.sem_painel:
        r = subprocess.run([sys.executable, '-m', 'bombando.rodada', '--so-painel'], cwd=RAIZ,
                           capture_output=True, text=True, timeout=600)
        print((r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr) else f'painel: saída {r.returncode}')
        return r.returncode
    return 0


if __name__ == '__main__':
    sys.exit(main())
