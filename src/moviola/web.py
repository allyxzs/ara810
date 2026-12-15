"""A moviola: mesa de corte de filme (HTML/CSS/JS inline, sem CDN)."""

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 810 · Edição de Vídeo — moviola</title>
<style>
*{box-sizing:border-box} body{margin:0;background:#14100d;color:#e8dcc0;
 font-family:Georgia,'Times New Roman',serif;padding:18px}
.mesa{max-width:1060px;margin:auto;background:linear-gradient(180deg,#3b332a,#2a231c);
 border:3px solid #171310;border-radius:14px;padding:18px 22px 22px;
 box-shadow:inset 0 2px 0 #5a4d3d,0 14px 40px #000a}
h1{margin:0;text-align:center;letter-spacing:.35em;font-size:20px;font-weight:normal}
.sub{text-align:center;color:#b3a284;font-style:italic;margin:4px 0 14px}
.palco{display:flex;gap:16px;align-items:center;justify-content:space-between}
.rolo{width:150px;height:150px;flex:none;border-radius:50%;position:relative;
 background:radial-gradient(circle,#191512 0 18%,#4a4034 19% 24%,#241e17 25% 100%);
 border:5px solid #0f0c0a;animation:gira 14s linear infinite}
.rolo::before,.rolo::after{content:"";position:absolute;inset:22px;border-radius:50%;
 background:repeating-conic-gradient(#191512 0 26deg,#57493a 26deg 60deg)}
.rolo::after{inset:58px;background:#c8553d;border:3px solid #191512}
@keyframes gira{to{transform:rotate(360deg)}}
.visor{flex:1;background:#0b0908;border:6px solid #171310;border-radius:8px;
 padding:14px;text-align:center;box-shadow:inset 0 0 60px #000}
.tela{height:170px;border-radius:4px;display:flex;flex-direction:column;
 align-items:center;justify-content:center;gap:6px;
 background:linear-gradient(180deg,#f2b879,#c8553d 62%,#5d3a4a)}
.tela b{font-size:26px;color:#2a1a12}.tela span{color:#3d2417;font-style:italic}
.tc{font-family:ui-monospace,Menlo,monospace;color:#e0a458;margin-top:8px;font-size:14px}
.fita{margin:16px 0 6px;background:#100d0b;border-top:10px dotted #6b5b45;
 border-bottom:10px dotted #6b5b45;padding:8px 4px;display:flex;gap:3px;overflow-x:auto}
.quadro{flex:none;border:2px solid #57493a;background:linear-gradient(180deg,#8a6a4a,#5d4630);
 color:#f4e9cf;padding:8px 6px;cursor:pointer;text-align:center;font-size:11px;
 font-family:ui-monospace,monospace;border-radius:2px}
.quadro.ativo{border-color:#e0a458;background:linear-gradient(180deg,#c98a4b,#8a5a2e)}
.quadro small{display:block;color:#e8dcc0aa}
input[type=range]{width:100%;accent-color:#c8553d}
.bancada{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:14px}
@media(max-width:760px){.bancada{grid-template-columns:1fr}.rolo{display:none}}
.ficha{background:#efe4c8;color:#33291c;border-radius:3px;padding:12px 14px;
 box-shadow:0 3px 8px #0008;transform:rotate(-.4deg)}
.ficha h2{margin:0 0 8px;font-size:15px;letter-spacing:.18em;text-transform:uppercase;
 border-bottom:2px solid #c8553d;padding-bottom:4px}
.ficha pre{white-space:pre-wrap;font-size:12px;margin:8px 0 0;max-height:190px;overflow:auto}
button{background:#c8553d;color:#fff7e8;border:0;border-radius:3px;padding:8px 13px;
 font-family:inherit;cursor:pointer;box-shadow:0 2px 0 #7e3120}
button:active{transform:translateY(2px);box-shadow:none}
textarea{width:100%;height:110px;background:#fbf5e2;border:1px solid #b3a284;
 font-family:ui-monospace,monospace;font-size:12px;padding:6px}
.guilhotina{text-align:center;margin-top:12px;color:#b3a284;font-style:italic}
.guilhotina b{color:#e0a458}
</style></head><body>
<div class="mesa">
 <h1>MOVIOLA · ARA 810</h1>
 <p class="sub">Edição de Vídeo — cortes, legendas e ritmo, na sua mesa e só nela</p>
 <div class="palco">
  <div class="rolo" title="rolo de alimentação"></div>
  <div class="visor">
   <div class="tela"><b id="nome">—</b><span id="detalhe">carregando a fita…</span></div>
   <div class="tc" id="tc">00:00:00:00</div>
  </div>
  <div class="rolo" title="rolo de recolhimento"></div>
 </div>
 <div class="fita" id="fita"></div>
 <input type="range" id="playhead" min="0" max="28" step="0.1" value="0"
        aria-label="cabeça de leitura (segundos)">
 <div class="guilhotina">✂ guilhotina de emenda pronta — <b id="placar">…</b></div>
 <div class="bancada">
  <section class="ficha"><h2>Ficha de ritmo</h2>
   <div id="ritmo">…</div>
   <p><button id="btn-edl">Exportar EDL CMX3600</button>
      <button id="btn-ffmpeg">Comando ffmpeg</button></p>
   <pre id="saida"></pre>
  </section>
  <section class="ficha"><h2>Cartela de legendas (SRT)</h2>
   <textarea id="srt"></textarea>
   <p><button id="btn-validar">Validar CPS / linhas</button>
      <button id="btn-dividir">Dividir linhas + deslocar 0,5 s</button></p>
   <pre id="leg-out"></pre>
  </section>
 </div>
</div>
<script>
const $=id=>document.getElementById(id);
let planos=[];
function tc(s){const f=Math.round(s*30);const p=n=>String(n).padStart(2,'0');
 return p(Math.floor(f/108000))+':'+p(Math.floor(f/1800)%60)+':'+
        p(Math.floor(f/30)%60)+':'+p(f%30)}
function mostrar(p){$('nome').textContent=p.nome;
 $('detalhe').textContent=p.fonte+' · fonte '+p.inicio_fonte+'s → '+p.fim_fonte+
  's · plano de '+p.duracao+' s';
 $('tc').textContent=tc(p.inicio_timeline)+'  →  '+tc(p.fim_timeline);
 document.querySelectorAll('.quadro').forEach((q,i)=>
  q.classList.toggle('ativo',planos[i]===p));}
async function carregar(){
 const d=await (await fetch('/api/demo')).json();
 planos=d.planos;
 $('fita').innerHTML=planos.map((p,i)=>
  `<button class="quadro" data-i="${i}" style="width:${40+p.duracao*22}px">`+
  `${i+1}<small>${p.duracao}s</small></button>`).join('');
 document.querySelectorAll('.quadro').forEach(q=>
  q.onclick=()=>{mostrar(planos[+q.dataset.i]);
                 $('playhead').value=planos[+q.dataset.i].inicio_timeline});
 mostrar(planos[0]);
 const r=d.ritmo;
 $('placar').textContent=r.planos+' planos · '+r.duracao_total+' s · '+
  r.cortes_por_minuto+' cortes/min';
 $('ritmo').innerHTML='média <b>'+r.duracao_media+' s</b> · mediana <b>'+
  r.duracao_mediana+' s</b> · mais curto '+r.mais_curto+' s · mais longo '+
  r.mais_longo+' s<br>média por terço: '+r.media_por_terco.join(' → ')+
  ' s (o filme acelera)<br>cortes detectados na série demo: '+
  d.deteccao.cortes.map(c=>c.tempo+'s').join(', ')+
  ' (limiar adaptativo '+d.deteccao.limiar+')';
 $('saida').textContent=''; window._demo=d;
 $('srt').value=d.srt_demo;
}
$('playhead').oninput=e=>{const t=+e.target.value;
 const p=planos.find(p=>t>=p.inicio_timeline&&t<p.fim_timeline)||planos.at(-1);
 mostrar(p); $('tc').textContent=tc(t)+'  ·  '+p.nome;};
$('btn-edl').onclick=()=>$('saida').textContent=window._demo.edl;
$('btn-ffmpeg').onclick=()=>$('saida').textContent=window._demo.ffmpeg.comando;
async function legendas(extra){
 const r=await fetch('/api/legendas',{method:'POST',
  headers:{'Content-Type':'application/json'},
  body:JSON.stringify({srt:$('srt').value,...extra})});
 const d=await r.json();
 if(!r.ok){$('leg-out').textContent='Erro: '+d.erro;return}
 if(extra.dividir)$('srt').value=d.srt;
 $('leg-out').textContent=d.problemas.length?
  d.problemas.map(p=>'legenda '+p.legenda+': '+p.tipo+' — '+p.detalhe).join('\\n'):
  'Nenhum problema: CPS, linhas e tempos dentro do padrão.';}
$('btn-validar').onclick=()=>legendas({});
$('btn-dividir').onclick=()=>legendas({dividir:true,deslocar:0.5});
carregar();
</script></body></html>
"""
