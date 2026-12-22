"""HTML autônomo: filtros locais e miniaturas externas somente sob demanda."""
import html
from datetime import date, datetime, timedelta, timezone
import json
import math

from .metricas import sugestoes, JANELA_RECENTES_H, bonus_relevancia, furaram_bolha, ultimas_24h, velocidade_recente

MIN_VIEWS = 50_000
RESERVA_QUENTES = 10  # vídeos por nicho mantidos no painel mesmo abaixo do corte de views
# Só o banco e as métricas usam estes campos; no painel eles só pesam.
FORA_DO_PAINEL = ('descricao', 'fotos', 'medidas', 'notas', 'ultima_foto', 'canal_atualizado',
                  'descoberto', 'n_amostra', 'duracao')


def data_local(instante):
    """ISO UTC -> 'dd/mm/aaaa hh:mm' no horário de Brasília (UTC-3)."""
    if not instante:
        return 'Nenhuma'
    quando = datetime.fromisoformat(instante).astimezone(timezone(timedelta(hours=-3)))
    return quando.strftime('%d/%m/%Y %H:%M')


def curto(n):
    """Número curto em pt-BR: 950, 12 mil, 1,2 mi."""
    if n is None:
        return '—'
    for limite, sufixo in ((1e9, ' bi'), (1e6, ' mi'), (1e3, ' mil')):
        if n >= limite:
            valor = n / limite
            texto = f'{valor:.0f}' if valor >= 100 else f'{valor:.1f}'.rstrip('0').rstrip('.')
            return texto.replace('.', ',') + sufixo
    return f'{n:.0f}'


def pontos_crescimento(fotos, idade_h, agora, medidas=()):
    """[(horas desde a publicação, views, rótulo)], em ordem. Começa em (0, 0) quando a idade é
    conhecida. Fotos antigas (sem hora) ficam na hora do dia em que foram tiradas; medições
    com hora (fotos novas, rodadas extras e views da busca) entram pela hora real."""
    brasilia = timezone(timedelta(hours=-3))
    hoje = agora.date()
    marcados = []  # (instante ou None, horas pela regra antiga, views, rótulo)
    antigas = [f for f in fotos if f.get('views') is not None and not f.get('instante')]
    for i, f in enumerate(antigas):
        horas = (idade_h - (hoje - date.fromisoformat(f['dia'])).days * 24) if idade_h is not None else None
        marcados.append((datetime.fromisoformat(f['dia'] + 'T10:15:00+00:00'), horas, f['views'],
                         datetime.fromisoformat(f['dia']).strftime('%d/%m')))
    for m in medidas:
        if m.get('views') is None:
            continue
        quando = datetime.fromisoformat(m['instante'])
        horas = idade_h - (agora - quando).total_seconds() / 3600 if idade_h is not None else None
        marcados.append((quando, horas, m['views'], quando.astimezone(brasilia).strftime('%d/%m %Hh')))
    marcados.sort(key=lambda p: p[0])
    if idade_h is None:
        inicio = marcados[0][0] if marcados else None
        return [((q - inicio).total_seconds() / 3600, v, r) for q, _, v, r in marcados]
    return [(0.0, 0, 'publicado')] + [(h, v, r) for _, h, v, r in marcados if h >= 0]


def idade_txt(horas):
    if horas is None:
        return '—'
    if horas < 48:
        return f'{horas:.0f} h'
    return f'{int(horas // 24)} d {int(horas % 24)} h'


CSS = '''
:root{color-scheme:dark;--bg:#0c0c10;--surface:#16161e;--border:#272730;--text:#e6e6e6;--muted:#a8a8b3;--accent:#FACC15}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px Inter,system-ui,sans-serif;line-height:1.5}
main{max-width:1440px;margin:auto;padding:40px 32px}h1,h2,h3{font-family:Sora,system-ui,sans-serif;line-height:1.2}h1{font-size:clamp(2rem,5vw,3.6rem);margin:0 0 16px;letter-spacing:-.03em}h2{margin:40px 0 16px;font-size:1.4rem}p{max-width:72ch}.muted,small{color:var(--muted)}header{border-bottom:1px solid var(--border);padding-bottom:24px}.status{color:var(--accent)}
button,select{font:inherit;background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:8px;padding:10px 14px;min-height:44px;cursor:pointer}button:hover,a:hover{color:var(--accent)}button[aria-pressed=true]{background:var(--accent);color:#1a1206;border-color:var(--accent)}:focus-visible{outline:2px solid var(--accent);outline-offset:4px}
.controls{display:flex;flex-wrap:wrap;gap:16px;align-items:center;margin-top:24px}.chips{display:flex;flex-wrap:wrap;gap:8px}.terms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px 32px}.term{overflow-wrap:anywhere}.bar{height:3px;background:var(--border);margin-top:5px}.bar span{display:block;height:3px;background:var(--accent)}
.videos{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}th{text-align:left;color:var(--muted);font-weight:500;padding:12px 8px;border-bottom:1px solid var(--border)}td{padding:18px 8px;border-bottom:1px solid var(--border)}td:first-child{width:34%}a{color:var(--text);text-underline-offset:4px;overflow-wrap:anywhere}.title{font-weight:600}.thumb{width:104px;aspect-ratio:16/9;object-fit:cover;float:left;margin:0 14px 8px 0;background:var(--surface);border-radius:6px}.videos svg{width:110px;height:40px;color:var(--accent)}.hot{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px}.hot article{border-top:1px solid var(--border);padding-top:12px}.hot h3{font-size:1rem;color:var(--muted)}.empty{padding:24px;background:var(--surface)}footer{margin-top:40px;color:var(--muted)}summary{cursor:pointer}li{overflow-wrap:anywhere}
.distribuicao{display:flex;height:24px;background:var(--surface);overflow:hidden;border-radius:4px}.distribuicao span{display:block;height:100%}.chip{display:inline-block;padding:3px 8px;border-radius:4px;font-size:12px}.categoria-0{background:#FACC15;color:#1a1206}.categoria-1{background:#343e51;color:#d4dce8}.categoria-2{background:#414438;color:#dee1ce}.categoria-3{background:#494037;color:#e9d9c5}.categoria-4{background:#403c49;color:#ded5e8}.categoria-5{background:#303039;color:#c5c5d1}.legenda{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:12px 24px;font-size:14px}.motivo{display:block;margin-top:8px;max-width:30ch;overflow-wrap:anywhere}.bolha{padding-left:24px}.bolha li{padding:12px 0;min-height:80px}.bolha li::after{content:"";display:block;clear:both}
.cresc{width:120px;height:40px;color:var(--accent)}.cresc line.estimado,.cresc-g line.estimado{stroke:var(--muted);stroke-width:2;stroke-dasharray:4 4}.cresc .real,.cresc-g .real{fill:none;stroke:var(--accent);stroke-width:2.5}.cresc circle,.cresc-g circle{fill:var(--accent)}.cresc-g{width:100%;height:auto;max-width:560px;display:block;margin-top:12px}.cresc-g text{fill:var(--muted);font-size:12px;font-family:Inter,system-ui,sans-serif}.cresc-g text.rotulo{fill:var(--text);font-weight:600}.cresc-g .grade{stroke:var(--border);stroke-width:1}
.vergrafico{background:none;border:0;padding:0;min-height:0}.vergrafico small{display:block}dialog{background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:10px;max-width:min(640px,calc(100vw - 32px));padding:24px}dialog::backdrop{background:#0c0c10cc}
.hot article .thumb{float:none;width:100%;margin:0 0 10px}.numeros{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 16px;margin:10px 0 0;font-size:14px}.numeros dt{color:var(--muted);font-size:12px}.numeros dd{margin:0;font-weight:600;font-variant-numeric:tabular-nums}.hot .legenda-g{font-size:12px;color:var(--muted)}
.explica{margin:12px 0 0;max-width:80ch}.explica b{color:var(--accent)}details.opcoes{margin-top:8px}details.opcoes dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 16px;max-width:90ch}details.opcoes dt{font-weight:600}details.opcoes dd{margin:0;color:var(--muted)}
.bolha{columns:2;column-gap:48px}.bolha li{break-inside:avoid}.hot-nicho{margin-top:28px}.hot-nicho h3{margin-bottom:12px}.hot article{min-width:0}.sem-imagens .thumb{display:none}.limites label{display:inline-flex;align-items:center;gap:8px}.limites input[type=number]{font:inherit;color:inherit;background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:8px;width:6rem;min-height:44px}.limites input{accent-color:var(--accent)}.ordenar-coluna{color:inherit;border:0;background:none;line-height:1.2;text-align:left;padding:0;font-weight:600}.ordenar-coluna span{color:var(--accent)}.direcao{min-width:44px}
@media(max-width:1250px){main{padding:24px 16px}.videos thead{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}.videos,.videos tbody{display:block}.videos tr{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;padding:20px 0;border-bottom:1px solid var(--border)}.videos td{display:block;padding:0;border:0;min-width:0}.videos td:first-child{grid-column:1/-1;width:auto}.videos td:before{content:attr(data-label);display:block;font-size:12px;color:var(--muted)}.videos td:first-child:before{display:none}.terms,.hot{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:650px){.bolha{columns:1}.hot{grid-template-columns:1fr}}
@media(max-width:480px){.terms{grid-template-columns:1fr}.videos tr{grid-template-columns:repeat(2,minmax(0,1fr))}select{max-width:100%}details.opcoes dl{grid-template-columns:1fr}details.opcoes dd{margin-bottom:8px}}
.acoes-video{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin-top:8px}
.acoes-video button{padding:6px 9px;min-height:32px;font-size:.8125rem;border-color:#454550}
.bolha .acoes-video{clear:both}.marcacoes{margin:16px 0}.marcacoes ul{padding-inline-start:22px}
.marcacoes li{margin-block:10px}.marcacoes li .acoes-video{display:inline-flex;margin:0 0 0 8px}
.aviso-marcacao{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.abas{position:sticky;top:0;z-index:5;display:flex;gap:8px;overflow-x:auto;padding:12px 0;margin:0 0 8px;background:var(--bg);border-bottom:1px solid var(--border);scrollbar-width:thin}
.abas a{flex:none;font-family:Sora,system-ui,sans-serif;font-size:.875rem;font-weight:600;text-decoration:none;padding:10px 14px;min-height:44px;display:inline-flex;align-items:center;gap:6px;border:1px solid var(--border);border-radius:10px;background:var(--surface);color:var(--text)}
.abas a[aria-current=page]{background:var(--accent);color:#1a1206;border-color:var(--accent)}.abas small{color:inherit;opacity:.75;font-variant-numeric:tabular-nums}
.dicas dl{display:grid;grid-template-columns:minmax(10rem,max-content) 1fr;gap:8px 24px}.dicas dt{color:var(--muted)}.dicas dd{margin:0;overflow-wrap:anywhere}.dicas code{font-family:"JetBrains Mono",ui-monospace,monospace;font-size:.875em;background:var(--surface);padding:1px 6px;border-radius:6px;overflow-wrap:anywhere}.dicas li{margin:8px 0;max-width:80ch}.dicas table{border-collapse:collapse;font-size:14px;width:100%}.dicas td,.dicas th{padding:8px;border-bottom:1px solid var(--border);text-align:left;vertical-align:top}
@media(max-width:650px){.dicas dl{grid-template-columns:1fr}.dicas dd{margin-bottom:8px}}
.hot .pauta,.pauta{font-size:1.15rem;color:var(--text);margin:8px 0 12px}.motivos-pauta{padding-left:20px;margin:10px 0;font-size:14px}.motivos-pauta li{margin:4px 0}
.erro-marcacao{color:var(--accent)}.videos .acoes-video{clear:both}
@media(pointer:coarse){.acoes-video button{min-height:44px}}
'''

JS = '''
const data=JSON.parse(document.getElementById('dados').textContent);
let nicho='', images=true;
let direcao=-1;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const formato=new Intl.NumberFormat('pt-BR',{maximumFractionDigits:1});
const compacto=new Intl.NumberFormat('pt-BR',{notation:'compact',maximumFractionDigits:1});
const fmt=n=>n==null?'—':formato.format(n);
const curto=n=>n==null?'—':compacto.format(n);
const vezes=n=>n==null?'—':fmt(n)+'×';
const ABAS=['sugestoes','bombando24','completa24','completo','maisquentes','jafiz','ocultei','dicas'];
let aba='bombando24';
const modo24=()=>aba==='completa24';
const score=v=>modo24()?v.nota_24h:nicho?v.notas_painel[nicho]:v.nota_painel;
const viewsDe=v=>modo24()?v.views_48h:v.views;
const categorias=['Conteúdo','Quem fala','Quem posta','Conteúdo + quem fala','Misto','Sem dados'];
const classe=c=>'categoria-'+categorias.indexOf(c);
const idade=h=>h==null?'—':h<48?Math.round(h)+' h':Math.floor(h/24)+' d '+Math.floor(h%24)+' h';
const ORDENS=JSON.parse(document.getElementById('ordens').textContent);
const ordem=document.getElementById('ordem');
const inverter=document.getElementById('direcao');
const colunas=document.querySelectorAll('[data-ordem]');
const minViews=document.getElementById('min-views-global');
const minInscritos=document.getElementById('min-inscritos-global');
const prefixoFiltro='youtube-bombando:filtro:';
for(const campo of [minViews,minInscritos]){
 try{const salvo=localStorage.getItem(prefixoFiltro+campo.id);if(salvo)campo.value=salvo;}catch{}
}
const viewsGerais=v=>v.views_48h??v.views??v.views_busca;
// Filtro do topo: vale para destaques e tabelas. Com mínimo de inscritos, canal sem número conhecido sai.
const PEQUENO=data.config?.canal_pequeno_inscritos??50000, PEQUENO_VIEWS=data.config?.canal_pequeno_min_views??100000;
function passa(v, views=viewsGerais(v)){
 // Canal pequeno só vale com views altas (regra do config, vale para todas as abas).
 if(PEQUENO&&v.inscritos!=null&&v.inscritos<PEQUENO&&!(views!=null&&views>=PEQUENO_VIEWS))return false;
 const mv=minViews.valueAsNumber, mi=minInscritos.valueAsNumber;
 if(Number.isFinite(mv)&&mv>0&&!(views!=null&&views>=mv))return false;
 if(Number.isFinite(mi)&&mi>0&&!(v.inscritos!=null&&v.inscritos>=mi))return false;
 return true;
}
function grafico(p, grande){
 if(!p||p.length<2)return '<span class="muted">Sem histórico</span>';
 const [w,h,esq,base,topo,dir]=grande?[520,240,84,204,34,20]:[140,44,4,40,6,8];
 const xmax=Math.max(...p.map(q=>q[0]))||1, ymax=Math.max(...p.map(q=>q[1]))||1;
 const xy=p.map(q=>[esq+q[0]*(w-esq-dir)/xmax, base-q[1]*(base-topo)/ymax]);
 const f=n=>n.toFixed(1);
 const desc=p.map(([x,v,r])=>`${r}: ${curto(v)} views com ${Math.round(x)} h`).join(', ');
 const partes=[`<svg class="${grande?'cresc-g':'cresc'}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Crescimento das views: ${esc(desc)}">`];
 if(grande){
  for(const frac of [0,.5,1]){
   const y=base-frac*(base-topo);
   partes.push(`<line x1="${esq}" x2="${w-dir}" y1="${f(y)}" y2="${f(y)}" class="grade"/><text x="${esq-8}" y="${f(y+4)}" text-anchor="end">${curto(ymax*frac)}</text>`);
  }
  partes.push(`<text x="${esq}" y="${h-8}">0 h (publicado)</text><text x="${w-dir}" y="${h-8}" text-anchor="end">${Math.round(xmax)} h</text>`);
 }
 // Da publicação até a 1ª medição não há dado: tracejado (média). Depois, medições reais.
 const inicio=p[0][2]==='publicado'?1:0;
 if(inicio)partes.push(`<line x1="${f(xy[0][0])}" y1="${f(xy[0][1])}" x2="${f(xy[1][0])}" y2="${f(xy[1][1])}" class="estimado"/>`);
 const reais=xy.slice(inicio);
 if(reais.length>1)partes.push(`<polyline points="${reais.map(([x,y])=>f(x)+','+f(y)).join(' ')}" class="real"/>`);
 reais.forEach(([x,y],i)=>{
  partes.push(`<circle cx="${f(x)}" cy="${f(y)}" r="${grande?4:3}"/>`);
  // Rótulo só no último ponto e a cada 3, para não encavalar quando há várias medições por dia.
  const j=i+inicio, ultimo=j===p.length-1;
  if(grande&&(ultimo||reais.length<=4||i%3===0))partes.push(`<text x="${f(x-6)}" y="${f(y-10)}" text-anchor="end" class="rotulo">${esc(p[j][2])}: ${curto(p[j][1])}</text>`);
 });
 partes.push('</svg>');
 return partes.join('');
}
const inscritosTxt=v=>v.inscritos==null?'inscritos não informados':curto(v.inscritos)+' inscritos';
const notaMinima=document.getElementById('nota-minima');
const collator=new Intl.Collator('pt-BR',{numeric:true,sensitivity:'base'});
const porId=new Map(data.videos.map(v=>[v.id,v]));
const prefixoMarca='youtube-bombando:marca:';
const estadosMarca={feito:'Já fiz',oculto:'Oculto dos destaques'};
const marcas=new Map();
// Marcas do servidor (dados/marcas.json, embutidas no painel; gravadas por `python3 -m bombando.marcas`): valem em qualquer navegador.
// Uma marca deste navegador vence a do servidor; "restaurado" desfaz a do servidor só aqui.
const marcasServidor=new Map();
const locais=new Set();
try {
 for(let i=0;i<localStorage.length;i++){
  const chave=localStorage.key(i);
  if(chave?.startsWith(prefixoMarca)){
   const estado=localStorage.getItem(chave);
   locais.add(chave.slice(prefixoMarca.length));
   if(Object.hasOwn(estadosMarca,estado))marcas.set(chave.slice(prefixoMarca.length),estado);
  }
 }
} catch {
 document.getElementById('erro-marcacao').hidden=false;
}
for(const [id,item] of Object.entries(data.marcas_servidor||{})){
 if(!item||!Object.hasOwn(estadosMarca,item.estado))continue;
 marcasServidor.set(id,item);
 if(!locais.has(id))marcas.set(id,item.estado);
}
const urlVideo=id=>'https://www.youtube.com/watch?v='+encodeURIComponent(id);
const linkVideo=v=>`<a class="title" href="${urlVideo(v.id)}" target="_blank" rel="noopener noreferrer">${esc(v.titulo)}</a>`;
const miniatura=v=>`<img class="thumb" alt="" loading="lazy" src="https://i.ytimg.com/vi/${encodeURIComponent(v.id)}/mqdefault.jpg">`;
function acoesVideo(id){
 const estado=marcas.get(id);
 return `<div class="acoes-video" data-marca-id="${esc(id)}">${estado
  ?`<small>${estadosMarca[estado]}</small><button type="button" data-marca="restaurar">Voltar aos destaques</button>`
  :`<button type="button" data-marca="feito">Já fiz</button><button type="button" data-marca="oculto">Ocultar dos destaques</button>`}</div>`;
}
function destaqueBolha(v){
 return `<li>${miniatura(v)}${linkVideo(v)}<br><small>${esc(v.canal||'Canal não informado')} · ${inscritosTxt(v)} · ${vezes(v.fator_canal)} o canal · ${curto(v.views)} views · nota ${fmt(v.nota_painel)}</small>${acoesVideo(v.id)}</li>`;
}
function destaqueQuente(v, grupo){
 const numeros=[['Views',curto(v.views)],['Idade',idade(v.idade_h)],['Views/h recentes',curto(v.velocidade_recente)],
  ['× canal',vezes(v.fator_canal)],['Nota',fmt(v.notas_painel[grupo])],['Ganho 24h',curto(v.ganho_24h)],['Inscritos',curto(v.inscritos)],['Por quê',v.categoria||'—']];
 return `<article>${miniatura(v)}${linkVideo(v)}<br><small>${esc(v.canal||'Canal não informado')} · ${inscritosTxt(v)}</small>
 ${acoesVideo(v.id)}<dl class="numeros">${numeros.map(([rotulo,valor])=>`<div><dt>${rotulo}</dt><dd>${esc(valor)}</dd></div>`).join('')}</dl>
 ${grafico(v.pontos,true)}<p class="legenda-g">Tracejado até a 1ª medição · linha cheia para medições reais</p></article>`;
}
function destaqueRecente(v){
 const ganho=v.ganho_medida==null?'—':`+${curto(v.ganho_medida)} em ${Math.round(v.horas_medida)} h`;
 const numeros=[['Views',curto(v.views_48h)],['Idade',idade(v.idade_h)],['Views/h agora',curto(v.ritmo_agora)],
  ['Views/h desde a publicação',curto(v.ritmo_desde)],['Desde a medição anterior',ganho],['Inscritos',curto(v.inscritos)],
  ['Views ÷ inscritos',vezes(v.multiplicador)],['× canal',vezes(v.fator_canal)],['Nota',fmt(v.nota_24h)],['Por quê',v.categoria||'—']];
 return `<article>${miniatura(v)}${linkVideo(v)}<br><small>${esc(v.canal||'Canal não informado')} · ${inscritosTxt(v)}</small>
 ${acoesVideo(v.id)}<dl class="numeros">${numeros.map(([rotulo,valor])=>`<div><dt>${rotulo}</dt><dd>${esc(valor)}</dd></div>`).join('')}</dl>
 ${grafico(v.pontos,true)}<p class="legenda-g">Cada ponto é uma medição (06h, 12h e 19h)</p></article>`;
}
function motivosPauta(s,v){
 const m=[];
 if(v.fator_canal!=null&&v.fator_canal>=2)m.push(`${vezes(v.fator_canal)} o normal do canal: o assunto puxou, não o tamanho do canal`);
 else if(v.categoria)m.push(`Sinal de ${v.categoria.toLowerCase()}: ${v.motivo||''}`);
 if(s.acelerando)m.push(`Acelerando: ${curto(v.ritmo_agora)} views/h agora, contra ${curto(v.ritmo_desde)} desde a publicação`);
 if(s.termo&&s.confirmacoes)m.push(`“${s.termo}” está em alta em ${s.nicho}: mais ${s.confirmacoes} ${s.confirmacoes===1?'vídeo':'vídeos'} sobre isso`);
 if(v.idade_h!=null&&v.idade_h<48)m.push(`Publicado há ${idade(v.idade_h)}: dá tempo de pegar a onda`);
 return m;
}
function destaqueSugestao(s){
 const v=porId.get(s.id);
 const refs=s.refs.map(i=>porId.get(i)).filter(Boolean);
 const titulo=s.termo?`Faça um vídeo sobre “${esc(s.termo)}”`:'Faça a sua versão deste assunto';
 return `<article><p><span class="chip categoria-0">${esc(s.nicho)}</span></p><h3 class="pauta">${titulo}</h3>
 ${miniatura(v)}${linkVideo(v)}<br><small>${esc(v.canal||'Canal não informado')} · ${inscritosTxt(v)} · ${curto(viewsGerais(v))} views</small>
 <ul class="motivos-pauta">${motivosPauta(s,v).map(x=>`<li>${esc(x)}</li>`).join('')}</ul>
 ${refs.length?`<p class="legenda-g">Veja também: ${refs.map(r=>`<a href="${urlVideo(r.id)}" target="_blank" rel="noopener noreferrer">${esc(r.titulo)}</a>`).join(' · ')}</p>`:''}
 ${acoesVideo(v.id)}</article>`;
}
function destaqueMarcado(v){
 return `<li>${miniatura(v)}${linkVideo(v)}<br><small>${esc(v.canal||'Canal não informado')} · ${inscritosTxt(v)} · ${curto(viewsGerais(v))} views · idade ${idade(v.idade_h)}</small>${projetoMarcado(v.id)}${acoesVideo(v.id)}</li>`;
}
function projetoMarcado(id){
 const s=marcasServidor.get(id);
 if(!s||marcas.get(id)!==s.estado||!(s.projeto||s.url))return '';
 const nome=esc(s.projeto||s.url);
 const link=String(s.url||'').startsWith('https://')?`<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${nome}</a>`:nome;
 return `<br><small>Projeto: ${link}${s.data?' · '+esc(String(s.data).slice(0,10)):''}</small>`;
}
function vagas(ids, limite){
 return ids.filter(id=>!marcas.has(id)).map(id=>porId.get(id)).filter(v=>v&&passa(v)).slice(0,limite);
}
function renderDestaques(){
 const bolha=vagas(data.destaques.bolha,10);
 document.getElementById('bolha').innerHTML=bolha.map(destaqueBolha).join('');
 const vazio=document.getElementById('bolha-vazio');
 vazio.hidden=bolha.length>0;
 vazio.textContent=data.destaques.bolha.length?'Todos os vídeos elegíveis estão marcados ou abaixo dos mínimos do topo.':'Nenhum vídeo atingiu esse corte.';
 for(const painel of document.querySelectorAll('[data-quentes]')){
  const grupo=painel.dataset.quentes;
  const ids=data.destaques.quentes[grupo];
  painel.innerHTML=vagas(ids,3).map(v=>destaqueQuente(v,grupo)).join('')
    ||(ids.length?'<p class="muted">Todos os vídeos elegíveis estão marcados ou abaixo dos mínimos do topo.</p>':'<p class="muted">Aguardando medições.</p>');
 }
 const pautas=(data.destaques.sugestoes||[]).filter(s=>!marcas.has(s.id)&&porId.get(s.id)&&passa(porId.get(s.id))).slice(0,12);
 document.getElementById('lista-sugestoes').innerHTML=pautas.map(destaqueSugestao).join('')
  ||'<p class="muted">Nenhuma pauta nova agora: as sugestões aparecem quando um vídeo passa do normal do próprio canal. Veja também as abas de 48 h.</p>';
 for(const painel of document.querySelectorAll('[data-recentes]')){
  const ids=data.destaques.recentes[painel.dataset.recentes];
  painel.innerHTML=vagas(ids,3).map(destaqueRecente).join('')||'<p class="muted">Todos os vídeos elegíveis estão marcados ou abaixo dos mínimos do topo.</p>';
 }
 for(const estado of Object.keys(estadosMarca)){
  const ids=[...marcas].filter(([,e])=>e===estado).map(([id])=>id);
  document.getElementById('lista-'+estado).innerHTML=ids.map(id=>destaqueMarcado(porId.get(id)||{id,titulo:data.titulos[id]||id})).join('');
  document.getElementById('vazio-'+estado).hidden=ids.length>0;
  document.getElementById('conta-'+estado).textContent=ids.length;
 }
}
function atualizarMarca(id, estado){
 if(Object.hasOwn(estadosMarca,estado))marcas.set(id,estado);
 else marcas.delete(id);
 for(const acoes of document.querySelectorAll(`#lista [data-marca-id="${CSS.escape(id)}"]`)){
  acoes.outerHTML=acoesVideo(id);
 }
 renderDestaques();
}
function marcar(botao){
 const acoes=botao.closest('[data-marca-id]');
 const id=acoes.dataset.marcaId;
 const estado=botao.dataset.marca;
 const item=botao.closest('li, article');
 const grupo=botao.closest('#bolha, #lista-sugestoes, [data-quentes], [data-recentes], [data-lista-marca]');
 const pos=item&&grupo?[...item.parentElement.children].indexOf(item):0;
 try {
  if(estado==='restaurar'&&marcasServidor.has(id)){localStorage.setItem(prefixoMarca+id,'restaurado');locais.add(id);}
  else if(estado==='restaurar'){localStorage.removeItem(prefixoMarca+id);locais.delete(id);}
  else {localStorage.setItem(prefixoMarca+id,estado);locais.add(id);}
 } catch {
  document.getElementById('erro-marcacao').hidden=false;
 }
 atualizarMarca(id,estado);
 document.getElementById('aviso-marcacao').textContent=estado==='restaurar'
  ?'Marcação removida. O vídeo pode voltar aos destaques.'
  :`${estadosMarca[estado]}. O vídeo saiu dos destaques.`;
 const novoFoco=grupo?(grupo.children[pos]||grupo.lastElementChild)?.querySelector('button')||grupo
  :document.querySelector(`#lista [data-marca-id="${CSS.escape(id)}"] button`);
 novoFoco?.focus();
}
window.addEventListener('storage',e=>{
 if(e.key?.startsWith(prefixoMarca))atualizarMarca(e.key.slice(prefixoMarca.length),e.newValue);
 else if(e.key===null){marcas.clear();render();renderDestaques();}
});
function atualizarOrdem(){
 const chave=ordem.value;
 const coluna=chave==='novos'?'idade_h':chave==='velocidade'?'velocidade_recente':chave;
 const direcaoColuna=chave==='novos'?-direcao:direcao;
 document.getElementById('explica').textContent=modo24()&&chave==='nota'?NOTA_24H:ORDENS[chave][1];
 rotuloRitmo.nodeValue=modo24()?'Views/h agora ':'Views/h recentes ';
 inverter.textContent=direcao===1?'↑':'↓';
 inverter.setAttribute('aria-label',direcao===1?'Crescente. Inverter ordem':'Decrescente. Inverter ordem');
 for(const botao of colunas){
  const th=botao.parentElement;
  const ativo=botao.dataset.ordem===coluna;
  if(ativo)th.setAttribute('aria-sort',direcaoColuna===1?'ascending':'descending');
  else th.removeAttribute('aria-sort');
  botao.querySelector('span').textContent=ativo?(direcaoColuna===1?'↑':'↓'):'';
 }
}
function ordenar(chave){
 const mesma=chave===ordem.value;
 ordem.value=chave;
 direcao=mesma?-direcao:(chave==='titulo'?1:-1);
 render();
}
function abrir(id){const v=porId.get(id);const d=document.getElementById('janela');document.getElementById('janela-corpo').innerHTML=`<h3>${esc(v.titulo)}</h3><p class="muted">${esc(v.canal||'')} · idade ${idade(v.idade_h)} · ${fmt(v.views)} views · ${fmt(v.velocidade_recente)} views/h recentes · ${inscritosTxt(v)}</p>${grafico(v.pontos,true)}<p class="muted"><small>Tracejado: da publicação até a 1ª medição (só a média, sem pontos no meio). Linha cheia: medições reais. Rodadas às 06h, 12h e 19h; vídeos de até 48 h são medidos em todas, os demais uma vez por dia.</small></p>`;d.showModal();}
function porque(){
 const resumo=nicho?data.porque.nichos[nicho]:data.porque.geral;
 document.getElementById('conclusao').textContent=resumo.conclusao;
 document.getElementById('distribuicao').innerHTML=resumo.categorias.filter(c=>c.pct_views>0).map(c=>`<span class="${classe(c.categoria)}" style="width:${c.pct_views}%" title="${esc(c.categoria)}: ${fmt(c.pct_views)}% das views"></span>`).join('');
 document.getElementById('legenda').innerHTML=resumo.categorias.map(c=>`<li><span class="chip ${classe(c.categoria)}">${esc(c.categoria)}</span> ${fmt(c.pct_views)}% das views (${fmt(c.views)}) · ${fmt(c.pct_videos)}% dos vídeos (${c.videos})</li>`).join('');
}
const NOTA_24H='Só vídeos com menos de 48 h: ln(1 + views/h agora) + ln(1 + views ÷ inscritos). “Agora” é o ritmo entre as duas últimas medições (06h, 12h e 19h); sem duas medições, vale views/h desde a publicação.';
const rotuloRitmo=document.querySelector('[data-ordem="velocidade_recente"]').firstChild;
function render(){
 const key=ordem.value;
 document.getElementById('titulo-tabela').textContent=modo24()?'Todos os vídeos das últimas 48 h':'Vídeos em acompanhamento';
 const minimo=notaMinima.valueAsNumber;
 const val=v=>key==='nota'?score(v):key==='novos'?(v.idade_h==null?null:-v.idade_h)
   :key==='views'?viewsDe(v):modo24()&&key==='velocidade_recente'?v.ritmo_24h:v[key];
 const list=data.videos.filter(v=>(!nicho||v.nichos.includes(nicho))&&
   (modo24()?v.nota_24h!=null:!v.indisponivel)&&passa(v,viewsDe(v))&&
   (!Number.isFinite(minimo)||(score(v)!=null&&score(v)>=minimo))).sort((a,b)=>{
   if(Boolean(a.indisponivel)!==Boolean(b.indisponivel))return a.indisponivel-b.indisponivel;
   const x=val(a),y=val(b);
   if(x==null||y==null)return Number(x==null)-Number(y==null);
   return direcao*(key==='titulo'?collator.compare(x,y):x-y);
 });
 atualizarOrdem();
 document.getElementById('lista').innerHTML=list.map(v=>`<tr><td>${images?miniatura(v):''}${linkVideo(v)}<br><small>${esc(v.canal||'Canal não informado')}${v.indisponivel?' · Indisponível':''}</small>${acoesVideo(v.id)}</td><td data-label="Inscritos">${curto(v.inscritos)}</td><td data-label="Idade">${idade(v.idade_h)}</td><td data-label="Views">${fmt(viewsDe(v))}</td><td data-label="${modo24()?'Views/h agora':'Views/h recentes'}">${fmt(modo24()?v.ritmo_24h:v.velocidade_recente)}${key==='velocidade'||(modo24()&&v.ritmo_agora!=null)?`<small class="motivo">${fmt(modo24()?v.ritmo_desde:v.velocidade)} desde a publicação</small>`:modo24()?'<small class="motivo">desde a publicação (falta 2ª medição)</small>':''}</td><td data-label="Ganho 24h">${fmt(v.ganho_24h)}</td><td data-label="Multiplicador">${vezes(v.multiplicador)}</td><td data-label="× canal">${vezes(v.fator_canal)}</td><td data-label="Por quê"><span class="chip ${classe(v.categoria)}" title="${esc(v.motivo)}">${esc(v.categoria)}</span><small class="motivo">${esc(v.motivo)}${v.trecho_convidado?` · trecho: “${esc(v.trecho_convidado)}”`:v.trecho_pessoa?` · trecho: “${esc(v.trecho_pessoa)}”`:""}</small></td><td data-label="Nota">${fmt(score(v))}</td><td data-label="Crescimento"><button class="vergrafico" data-grafico="${esc(v.id)}" title="Abrir o gráfico de crescimento">${grafico(v.pontos,false)}<small>ver gráfico</small></button></td></tr>`).join('');
 document.getElementById('vazio').hidden=list.length>0;
 const terms=nicho?data.assuntos.nichos[nicho]||[]:data.assuntos.geral;
 document.getElementById('termos').innerHTML=terms.length?terms.map(t=>`<div class="term">${esc(t.termo)} <small>${fmt(t.peso)} views/h</small><div class="bar"><span style="width:${100*t.peso/terms[0].peso}%"></span></div></div>`).join(''):'<p class="muted">Ainda não há velocidade suficiente para destacar assuntos.</p>';
 porque();
 document.getElementById('contagem').textContent=`${list.length} vídeos nesta seleção`;
}
document.querySelectorAll('[data-nicho]').forEach(b=>b.addEventListener('click',()=>{nicho=b.dataset.nicho;document.querySelectorAll('[data-nicho]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));render()}));
ordem.addEventListener('change',()=>{direcao=ordem.value==='titulo'?1:-1;render()});
inverter.addEventListener('click',()=>ordenar(ordem.value));
colunas.forEach(b=>b.addEventListener('click',()=>ordenar(b.dataset.ordem)));
for(const campo of [minViews,minInscritos])campo.addEventListener('input',()=>{
 try{if(campo.value)localStorage.setItem(prefixoFiltro+campo.id,campo.value);else localStorage.removeItem(prefixoFiltro+campo.id);}catch{}
 render();renderDestaques();
});
document.getElementById('limpar-filtros').addEventListener('click',()=>{
 for(const campo of [minViews,minInscritos]){campo.value='';try{localStorage.removeItem(prefixoFiltro+campo.id);}catch{}}
 render();renderDestaques();
});
notaMinima.addEventListener('input',render);
document.querySelector('main').addEventListener('click',e=>{
 const botao=e.target.closest('[data-marca], [data-grafico]');
 if(botao?.hasAttribute('data-marca'))marcar(botao);
 else if(botao)abrir(botao.dataset.grafico);
});
function mostrarAba(nome){
 const antes=modo24();
 aba=nome;
 for(const s of document.querySelectorAll('[data-abas]'))s.hidden=!s.dataset.abas.split(' ').includes(nome);
 for(const a of document.querySelectorAll('[data-aba]')){
  if(a.dataset.aba===nome)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
 }
 if(antes!==modo24()){ordem.value='nota';direcao=-1;}
 render();
}
function deHash(){
 const h=decodeURIComponent(location.hash.slice(1));
 if(ABAS.includes(h)){mostrarAba(h);window.scrollTo(0,0);return;}
 const alvo=h?document.getElementById(h):null;
 const secao=alvo?.closest('[data-abas]');
 mostrarAba(secao?secao.dataset.abas.split(' ').at(-1):'sugestoes');
 alvo?.scrollIntoView();
}
window.addEventListener('hashchange',deHash);
document.getElementById('fechar').addEventListener('click',()=>document.getElementById('janela').close());
document.getElementById('imagens').addEventListener('click',function(){images=!images;document.body.classList.toggle('sem-imagens',!images);this.setAttribute('aria-pressed',String(images));this.textContent=images?'Ocultar miniaturas':'Exibir miniaturas';render()});
renderDestaques();
deHash();
'''


ORDENS = {
    'nota': ('Nota', 'Combina o ritmo desde a publicação, o alcance acima do tamanho do canal e o ritmo medido nos últimos dias. Ganham pontos os vídeos que aceleraram ou que continuam com procura mesmo depois de mais tempo no ar.'),
    'titulo': ('Título', 'Ordem alfabética pelo título do vídeo.'),
    'inscritos': ('Inscritos', 'Inscritos do canal na última medição (ou no cache do canal).'),
    'idade_h': ('Idade', 'Tempo desde a publicação. Começa pelos mais antigos.'),
    'velocidade_recente': ('Views/h recentes', 'Média entre as medições de até três dias, com a última feita hoje ou ontem. O travessão indica falta de medições recentes.'),
    'velocidade': ('Views/h desde a publicação', 'Views totais divididas pelas horas desde a publicação.'),
    'ganho_24h': ('Ganho em 24h', 'Ganho médio diário entre as duas últimas medições, quando há uma medição de hoje.'),
    'multiplicador': ('Multiplicador', 'Views ÷ inscritos do canal. Acima de 1×, o total de views supera o número de inscritos.'),
    'fator_canal': ('× canal', 'Views ÷ mediana dos últimos vídeos do próprio canal.'),
    'views': ('Views', 'Total de visualizações hoje, sem levar em conta idade nem tamanho do canal. Canais grandes tendem a dominar.'),
    'novos': ('Mais novos', 'Menor idade primeiro: os vídeos publicados há menos tempo.'),
}


LIMITES = (
    ('por_nicho_busca', 'Resultados por busca semanal, por nicho'),
    ('por_nicho_24h', 'Resultados da busca “enviados hoje”, por nicho'),
    ('dias_acompanhar', 'Dias que cada vídeo descoberto é acompanhado'),
    ('max_detalhes_por_rodada', 'Vídeos consultados por rodada (views do dia)'),
    ('max_recentes_por_rodada', 'Vídeos de até 48 h medidos de novo por rodada'),
    ('intervalo_recentes_h', 'Horas mínimas entre duas medições do mesmo vídeo recente'),
    ('janela_recentes_h', 'Janela da seção Bombando, em horas'),
    ('painel_min_views', 'Views mínimas para um vídeo fora da janela ficar no painel'),
    ('canal_pequeno_inscritos', 'Canal abaixo destes inscritos é “pequeno”'),
    ('canal_pequeno_min_views', 'Views que um vídeo de canal pequeno precisa para aparecer'),
    ('max_canais_por_rodada', 'Canais consultados por rodada (mediana do canal)'),
    ('pausa_s', 'Pausa entre consultas ao YouTube, em segundos'),
    ('regiao', 'Região pedida ao YouTube'),
)

DICAS = (
    'Como ler: <strong>Bombando 48 h</strong> é largada (vídeos de até 2 dias, medidos 3 vezes por dia); '
    '<strong>Mais quentes</strong> é tendência (vários dias de medição); '
    '<strong>Furaram a bolha</strong> (em Bombando completo) mostra canais pequenos e médios acima do próprio normal: '
    'o melhor sinal de que o assunto, e não o canal, puxou as views.',
    'Um vídeo forte nas 48 h com “views/h agora” acima do “desde a publicação” está acelerando: é o melhor candidato a virar pauta.',
    '“Já fiz” e “Ocultei” ficam guardados só neste navegador. Em outro navegador ou computador as listas começam vazias.',
    'Na tabela, clique no nome da coluna para ordenar; clique de novo para inverter. “Nota mínima” corta o ruído; '
    'os campos <strong>Views mínimas</strong> e <strong>Inscritos mínimos</strong>, no topo, valem para todas as abas e ficam guardados neste navegador.',
    'O endereço de cada aba pode virar favorito (ex.: <code>#bombando24</code>, <code>#jafiz</code>).',
    'Para mudar nichos ou limites, edite <code>config.json</code>: cada nicho tem <code>nome</code>, <code>busca</code> '
    '(o texto pesquisado) e <code>ativo</code>. Use <code>"ativo": false</code> para pausar um nicho sem perder o histórico.',
    'Busca mais específica traz vídeos mais certeiros: “claude code tutorial” acha menos ruído que “claude”.',
    'Para atualizar agora, rode <code>python3 bombando/rodada.py</code>. Só um nicho: <code>--nicho \'claude code\'</code>. '
    'Só refazer o painel: <code>--so-painel</code>.',
)


def dicas(config):
    nichos = config.get('nichos') or []
    linhas = ''.join(
        f'<tr><td>{html.escape(n.get("nome", ""))}</td><td><code>{html.escape(n.get("busca", ""))}</code></td>'
        f'<td>{"ativo" if n.get("ativo") else "pausado"}</td></tr>' for n in nichos)
    limites = ''.join(f'<dt>{html.escape(rotulo)}</dt><dd><code>{html.escape(chave)}</code> = {html.escape(str(config[chave]))}</dd>'
                      for chave, rotulo in LIMITES if chave in config)
    return (f'<h3>Dicas</h3><ul>{"".join(f"<li>{d}</li>" for d in DICAS)}</ul>'
            '<h3>Quando atualiza</h3><p>Três rodadas por dia, às 06:00, 12:00 e 19:00, pelo timer <code>youtube-bombando.timer</code>. '
            'Cada vídeo ganha uma foto por dia (a primeira medição do dia); os de até 48 h são medidos de novo em toda rodada, '
            'com teto próprio. A rodada respeita o lock e os tetos de consultas.</p>'
            + (f'<h3>Limites atuais</h3><dl>{limites}</dl>' if limites else '')
            + (f'<h3>Nichos ({len(nichos)})</h3><table><thead><tr><th>Nicho</th><th>Busca no YouTube</th><th>Estado</th></tr></thead><tbody>{linhas}</tbody></table>' if nichos else '')
            + '<p class="muted">Esta aba só mostra a configuração. Para mudar, edite <code>config.json</code>; vale na próxima rodada.</p>')


def enxugar(dados, min_views):
    """Tira do painel o que não ajuda a decidir; as métricas já foram calculadas com tudo.

    Fica: vídeo da janela de 48 h, vídeo com views >= min_views e a reserva dos mais quentes
    de cada nicho. Sai: indisponível, nunca medido, pequeno e fora da janela. Dos que saem
    fica só o título, para as listas "Já fiz" e "Ocultei"."""
    reserva = {i for ids in dados['destaques']['quentes'].values() for i in ids[:RESERVA_QUENTES]}
    ficam, titulos = [], {}
    for v in dados['videos']:
        if not v['indisponivel'] and (v.get('nota_24h') is not None or v['id'] in reserva
                                      or (v['views'] is not None and v['views'] >= min_views)):
            for campo in FORA_DO_PAINEL:
                v.pop(campo, None)
            ficam.append(v)
        else:
            titulos[v['id']] = v['titulo']
    dados['videos'] = ficam
    dados['titulos'] = titulos
    dados['cortados'] = len(titulos)
    mantidos = {v['id'] for v in ficam}
    destaques = dados['destaques']
    destaques['bolha'] = [i for i in destaques['bolha'] if i in mantidos]
    for chave in ('quentes', 'recentes'):
        destaques[chave] = {n: [i for i in ids if i in mantidos] for n, ids in destaques[chave].items()}
    destaques['sugestoes'] = [dict(s, refs=[i for i in s['refs'] if i in mantidos])
                              for s in destaques.get('sugestoes', []) if s['id'] in mantidos]


def cabecalho_ordenavel(chave, rotulo=None):
    rotulo = html.escape(rotulo or ORDENS[chave][0])
    return (f'<th scope="col"><button class="ordenar-coluna" data-ordem="{chave}">'
            f'{rotulo} <span aria-hidden="true"></span></button></th>')


def gerar(dados, pasta, agora):
    pasta.mkdir(parents=True, exist_ok=True)
    historico = pasta / 'historico'
    historico.mkdir(exist_ok=True)
    from .marcas import ler as ler_marcas
    dados['marcas_servidor'] = ler_marcas(pasta.parent)
    for video in dados['videos']:
        video['velocidade_recente'] = velocidade_recente(video['fotos'], agora.date())
        bonus = bonus_relevancia(video)
        # A nota original continua disponível para os consumidores do JSON.
        # Suaviza extremos da nota histórica para dar peso ao que acontece agora.
        video['notas_painel'] = {nicho: 2 * math.asinh(nota / 2) + bonus
                                for nicho, nota in video['notas'].items()}
        video['nota_painel'] = max(video['notas_painel'].values(), default=None)
        video['pontos'] = [[round(h, 1), v, r] for h, v, r in
                           pontos_crescimento(video['fotos'], video.get('idade_h'), agora, video.get('medidas', ()))]
    bolha = furaram_bolha(dados['videos'], minimo_views=MIN_VIEWS)
    quentes = {}
    for nicho in dados['nichos']:
        grupo = [v for v in dados['videos'] if nicho in v['notas_painel'] and v['views'] is not None]
        ordenados = sorted(grupo, key=lambda v: (-v['notas_painel'][nicho], v['id']))
        quentes[nicho] = [v['id'] for v in ordenados]
    recentes = {}
    janela = (dados.get('config') or {}).get('janela_recentes_h', JANELA_RECENTES_H)
    for video in dados['videos']:
        video.update(ultimas_24h(video, agora, janela) or dict(ritmo_24h=None, nota_24h=None))
    for nicho in dados['nichos']:
        grupo = [v for v in dados['videos'] if nicho in v['nichos'] and v['nota_24h'] is not None]
        recentes[nicho] = [v['id'] for v in sorted(grupo, key=lambda v: (-v['nota_24h'], v['id']))]
    dados['destaques'] = dict(bolha=[v['id'] for v in bolha], quentes=quentes, recentes=recentes,
                              sugestoes=sugestoes(dados['videos'], (dados.get('assuntos') or {}).get('nichos', {}),
                                                  (dados.get('config') or {}).get('nichos'),
                                                  ((dados.get('config') or {}).get('canal_pequeno_inscritos', 50_000),
                                                   (dados.get('config') or {}).get('canal_pequeno_min_views', 100_000))))
    enxugar(dados, (dados.get('config') or {}).get('painel_min_views', 1000))
    serializado = json.dumps(dados, ensure_ascii=False, allow_nan=False)
    seguro = serializado.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
    chips = '<button data-nicho="" aria-pressed="true">Todos</button>' + ''.join(
        f'<button data-nicho="{html.escape(n, quote=True)}" aria-pressed="false">{html.escape(n)}</button>' for n in dados['nichos'])
    grupos_quentes = ''.join(
        f'<section class="hot-nicho"><h3>{html.escape(n)}</h3>'
        f'<div class="hot" data-quentes="{html.escape(n, quote=True)}" tabindex="-1"></div></section>'
        for n in quentes)
    grupos_recentes = ''.join(
        f'<section class="hot-nicho"><h3>{html.escape(n)}</h3>'
        f'<div class="hot" data-recentes="{html.escape(n, quote=True)}" tabindex="-1"></div></section>'
        for n, ids in recentes.items() if ids)
    total_24h = sum(1 for v in dados['videos'] if v.get('nota_24h') is not None)
    dicas_html = dicas(dados.get('config') or {})
    opcoes = ''.join(f'<option value="{chave}">{html.escape(rotulo)}</option>'
                     for chave, (rotulo, _) in ORDENS.items())
    colunas = ''.join(cabecalho_ordenavel(chave, rotulo) for chave, rotulo in (
        ('titulo', 'Vídeo / canal'), ('inscritos', None), ('idade_h', None), ('views', None), ('velocidade_recente', None),
        ('ganho_24h', 'Ganho 24h'), ('multiplicador', None), ('fator_canal', None)))
    rodada = dados.get('rodada') or {}
    erros = rodada.get('erros', [])
    status = f'{len(erros)} erros' if erros else 'ok'
    erro_html = '<details><summary>Ocorrências da rodada</summary><ul>' + ''.join(f'<li>{html.escape(e)}</li>' for e in erros) + '</ul></details>' if erros else ''
    pagina = f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>YouTube bombando</title><style>{CSS}</style></head>
<body><main><header><h1>YouTube bombando</h1><p class="muted">Descubra os assuntos que ganham força nos seus nichos.</p><p>Última rodada: {html.escape(data_local(rodada.get('instante')))} · {len(dados['videos'])} vídeos acompanhados · <span class="status">{status}</span>{' · Dados de exemplo (fixtures)' if rodada.get('fixtures') else ''}</p>{erro_html}</header>
<nav class="abas" aria-label="Abas do painel"><a href="#sugestoes" data-aba="sugestoes">Sugestões para fazer</a><a href="#bombando24" data-aba="bombando24">Bombando 48 h</a><a href="#completa24" data-aba="completa24">48 h completa <small>{total_24h}</small></a><a href="#completo" data-aba="completo">Bombando completo</a><a href="#maisquentes" data-aba="maisquentes">Mais quentes</a><a href="#jafiz" data-aba="jafiz">Já fiz <small id="conta-feito">0</small></a><a href="#ocultei" data-aba="ocultei">Ocultei <small id="conta-oculto">0</small></a><a href="#dicas" data-aba="dicas">Dicas e configurações</a></nav>
<div class="controls limites filtros-topo" role="group" aria-label="Mínimos para todas as abas"><label>Views mínimas <input type="number" id="min-views-global" min="0" step="1000" inputmode="numeric" placeholder="0"></label><label>Inscritos mínimos <input type="number" id="min-inscritos-global" min="0" step="1000" inputmode="numeric" placeholder="0"></label><button type="button" id="limpar-filtros">Limpar mínimos</button><small class="muted">Valem para destaques e tabelas. Com mínimo de inscritos, canal sem número conhecido fica de fora. Sempre: canal com menos de {curto((dados.get('config') or {}).get('canal_pequeno_inscritos', 50_000))} inscritos só aparece com mais de {curto((dados.get('config') or {}).get('canal_pequeno_min_views', 100_000))} views (<code>config.json</code>).</small></div>
<p id="aviso-marcacao" class="aviso-marcacao" role="status"></p><p id="erro-marcacao" class="erro-marcacao" role="alert" hidden>O navegador bloqueou o armazenamento. As marcações valem até fechar ou recarregar a página.</p>
<section aria-labelledby="t-sugestoes" data-abas="sugestoes"><h2 id="t-sugestoes">Vídeos que você poderia fazer</h2><p class="muted">Pautas tiradas dos dados de hoje: vídeos em que o assunto puxou as views (passaram do normal do próprio canal), com prioridade para o que está quente, acelerando e confirmado por outros vídeos com o mesmo termo em alta. Um termo vira uma pauta só, no máximo 3 por nicho. “Já fiz” e “Ocultar” tiram a pauta daqui.</p><div class="hot" id="lista-sugestoes" tabindex="-1"></div></section>
<section aria-labelledby="ultimas24" data-abas="bombando24"><h2 id="ultimas24">Bombando nas últimas 48 h</h2><p class="muted">Vídeos publicados há menos de 48 horas, achados pela busca “enviados hoje” de cada nicho. Eles são medidos em todas as rodadas (06h, 12h e 19h), então dá para ver se ainda estão crescendo: “views/h agora” é o ritmo entre as duas últimas medições. A nota soma esse ritmo e as views acima dos inscritos. A lista inteira está na aba <a href="#completa24">48 h completa</a>.</p>{grupos_recentes or '<p class="muted">Nenhum vídeo das últimas 48 h com views medidas.</p>'}</section>
<section aria-labelledby="furaram" data-abas="completo"><h2 id="furaram">10 vídeos que furaram a bolha</h2><p class="muted">Canais pequenos e médios com mais de 50 mil views e pelo menos 3× a mediana de views do próprio canal.</p>
<p><a href="#videos">Ver todos os vídeos</a> · <a href="#maisquentes">Ver os mais quentes por nicho</a></p>
<ol id="bolha" class="bolha" tabindex="-1"></ol><p id="bolha-vazio" class="muted" hidden></p></section>
<section aria-labelledby="videos" data-abas="completa24 completo"><h2 id="videos"><span id="titulo-tabela">Vídeos em acompanhamento</span></h2>
<nav class="controls chips" aria-label="Filtrar por nicho">{chips}</nav>
<div class="controls limites"><label>Nota mínima <input type="number" id="nota-minima" step="any"></label><button id="imagens" aria-pressed="true">Ocultar miniaturas</button></div>
<div class="controls"><label for="ordem">Ordenar por</label><select id="ordem">{opcoes}</select><button id="direcao" class="direcao" type="button" aria-label="Inverter ordem">↓</button></div>
<p id="explica" class="explica" aria-live="polite"></p><details class="opcoes"><summary>O que cada opção de ordenação quer dizer</summary><dl>{''.join(f'<dt>{html.escape(t)}</dt><dd>{html.escape(d)}</dd>' for t, d in ORDENS.values())}</dl></details>
<p id="contagem" class="muted" aria-live="polite"></p><table class="videos"><thead><tr>{colunas}<th scope="col">Por quê</th>{cabecalho_ordenavel('nota')}<th scope="col">Crescimento</th></tr></thead><tbody id="lista"></tbody></table><p id="vazio" class="empty" hidden>Nenhum vídeo atende aos filtros. Ajuste a nota mínima ou os mínimos do topo.</p></section>
<section aria-labelledby="assuntos" data-abas="completo"><h2 id="assuntos">Assuntos em alta</h2><div class="terms" id="termos"></div></section>
<section aria-labelledby="porque" data-abas="completo"><h2 id="porque">Por que bombou?</h2><p class="muted">Sinais de conteúdo, canal e convidado. Percentuais consideram vídeos disponíveis com views confirmadas no nicho selecionado.</p><div id="distribuicao" class="distribuicao" aria-label="Distribuição das views por categoria"></div><ul id="legenda" class="legenda"></ul><p id="conclusao" aria-live="polite"></p></section>
<section aria-labelledby="quentes" data-abas="maisquentes"><h2 id="quentes">3 vídeos mais quentes de cada nicho</h2><p class="muted">Os melhores pela nota de cada nicho, com miniatura, métricas e histórico de views. Aqui entram vídeos de qualquer volume de views.</p><p class="muted">Marcados como feitos ou ocultos saem daqui e ficam nas abas <a href="#jafiz">Já fiz</a> e <a href="#ocultei">Ocultei</a>.</p>{grupos_quentes or '<p class="muted">Aguardando a primeira coleta.</p>'}</section>
<section aria-labelledby="t-feito" data-abas="jafiz"><h2 id="t-feito">Já fiz</h2><p class="muted">Vídeos que você marcou como feitos. Eles saem dos destaques; “Voltar aos destaques” desfaz.</p><p id="vazio-feito" class="muted">Nenhum vídeo marcado como feito.</p><ol id="lista-feito" class="bolha" data-lista-marca tabindex="-1"></ol></section>
<section aria-labelledby="t-oculto" data-abas="ocultei"><h2 id="t-oculto">Ocultei</h2><p class="muted">Vídeos que você tirou dos destaques sem fazer. “Voltar aos destaques” desfaz.</p><p id="vazio-oculto" class="muted">Nenhum vídeo oculto.</p><ol id="lista-oculto" class="bolha" data-lista-marca tabindex="-1"></ol></section>
<section aria-labelledby="t-dicas" data-abas="dicas" class="dicas"><h2 id="t-dicas">Dicas e configurações</h2>{dicas_html}</section>
<footer>— indica dado ainda não disponível. {dados.get('cortados', 0)} vídeos sem views medidas ou com menos de {curto((dados.get('config') or {}).get('painel_min_views', 1000))} views fora das 48 h ficam fora do painel (seguem no banco). Miniaturas vêm do YouTube (internet). Links abrem o YouTube.</footer><noscript>Ative JavaScript para ver os destaques e consultar a tabela.</noscript></main>
<dialog id="janela" aria-label="Gráfico de crescimento"><div id="janela-corpo"></div><button id="fechar">Fechar</button></dialog>
<script id="ordens" type="application/json">{json.dumps(ORDENS, ensure_ascii=False).replace('<', '\\u003c')}</script><script id="dados" type="application/json">{seguro}</script><script>{JS}</script></body></html>'''
    for destino, conteudo in [(pasta / 'dados.json', serializado), (pasta / 'index.html', pagina),
                              (historico / (agora.date().isoformat() + '.html'), pagina)]:
        temporario = destino.with_suffix(destino.suffix + '.tmp')
        temporario.write_text(conteudo, encoding='utf-8')
        temporario.replace(destino)
