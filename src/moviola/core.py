"""Núcleo do ARA 810 — Edição de Vídeo (moviola local e determinística).

Timeline de cortes, EDL CMX3600, detecção de cortes por série de
diferenças entre quadros, análise de ritmo, legendas SRT e geração do
texto do comando ffmpeg. Só biblioteca padrão; nada sai da máquina —
o ffmpeg nem é executado aqui, só o comando é montado para você revisar.
"""
import csv
import io
import math
import re
import statistics

VERSAO = "1.0.0"
FPS_PADRAO = 30


class ErroEdicao(ValueError):
    pass


# ---------------------------------------------------------------- timeline
def plano(nome, fonte, inicio, fim):
    inicio, fim = float(inicio), float(fim)
    if fim <= inicio:
        raise ErroEdicao(f"plano {nome!r}: fim ({fim}) precisa ser maior que início ({inicio})")
    if inicio < 0:
        raise ErroEdicao(f"plano {nome!r}: início negativo")
    return {"nome": str(nome), "fonte": str(fonte),
            "inicio_fonte": inicio, "fim_fonte": fim,
            "duracao": round(fim - inicio, 3)}


def timeline(planos):
    """Acrescenta o início de cada plano na linha do tempo (cumulativo)."""
    if not planos:
        raise ErroEdicao("timeline vazia: informe ao menos um plano")
    saida, cursor = [], 0.0
    for p in planos:
        q = plano(p["nome"], p["fonte"], p["inicio_fonte"], p["fim_fonte"])
        q["inicio_timeline"] = round(cursor, 3)
        q["fim_timeline"] = round(cursor + q["duracao"], 3)
        cursor += q["duracao"]
        saida.append(q)
    return saida


def duracao_total(planos):
    return round(sum(p["duracao"] for p in timeline(planos)), 3)


def timecode(segundos, fps=FPS_PADRAO):
    if segundos < 0:
        raise ErroEdicao("timecode negativo")
    quadros = int(round(segundos * fps))
    f = quadros % fps
    s = (quadros // fps) % 60
    m = (quadros // (fps * 60)) % 60
    h = quadros // (fps * 3600)
    return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


def segundos_de_timecode(tc, fps=FPS_PADRAO):
    m = re.fullmatch(r"(\d+):(\d{2}):(\d{2}):(\d{2})", tc.strip())
    if not m:
        raise ErroEdicao(f"timecode inválido: {tc!r} (esperado HH:MM:SS:FF)")
    h, mi, s, f = (int(x) for x in m.groups())
    if mi > 59 or s > 59 or f >= fps:
        raise ErroEdicao(f"timecode fora da faixa a {fps} fps: {tc!r}")
    return h * 3600 + mi * 60 + s + f / fps


# --------------------------------------------------------------------- EDL
def exportar_edl(planos, titulo="ARA810", fps=FPS_PADRAO):
    """EDL CMX3600 (non-drop frame), um evento de vídeo por plano."""
    linhas = [f"TITLE: {titulo}", "FCM: NON-DROP FRAME", ""]
    for i, p in enumerate(timeline(planos), 1):
        linhas.append(f"* FROM CLIP NAME: {p['nome']} ({p['fonte']})")
        linhas.append(
            f"{i:03d}  AX       V     C        "
            f"{timecode(p['inicio_fonte'], fps)} {timecode(p['fim_fonte'], fps)} "
            f"{timecode(p['inicio_timeline'], fps)} {timecode(p['fim_timeline'], fps)}")
        linhas.append("")
    return "\n".join(linhas).rstrip() + "\n"


_EVENTO = re.compile(
    r"^(\d{3,})\s+(\S+)\s+V\s+C\s+"
    r"(\d+:\d{2}:\d{2}:\d{2})\s+(\d+:\d{2}:\d{2}:\d{2})\s+"
    r"(\d+:\d{2}:\d{2}:\d{2})\s+(\d+:\d{2}:\d{2}:\d{2})")


def importar_edl(texto, fps=FPS_PADRAO):
    """Lê uma EDL CMX3600 e devolve os planos (nome do comentário, se houver)."""
    planos, nome_pendente = [], None
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha.startswith("* FROM CLIP NAME:"):
            nome_pendente = linha.split(":", 1)[1].strip()
            continue
        m = _EVENTO.match(linha)
        if m:
            nome = nome_pendente or f"plano {int(m.group(1))}"
            fonte = m.group(2)
            if " (" in nome and nome.endswith(")"):
                nome, fonte = nome[:-1].rsplit(" (", 1)
            planos.append(plano(nome, fonte,
                                segundos_de_timecode(m.group(3), fps),
                                segundos_de_timecode(m.group(4), fps)))
            nome_pendente = None
    if not planos:
        raise ErroEdicao("nenhum evento de vídeo (V C) encontrado na EDL")
    return planos


# ------------------------------------------------------- detecção de cortes
def ler_serie_csv(texto):
    """CSV 'tempo,diferenca' (cabeçalho opcional) -> [(tempo, diferença)]."""
    serie = []
    for linha in csv.reader(io.StringIO(texto)):
        if not linha or not linha[0].strip():
            continue
        try:
            t, d = float(linha[0]), float(linha[1])
        except (ValueError, IndexError):
            if serie:
                raise ErroEdicao(f"linha CSV inválida: {linha!r}")
            continue  # cabeçalho
        serie.append((t, d))
    if len(serie) < 3:
        raise ErroEdicao("série curta demais para detectar cortes (mínimo 3 amostras)")
    return sorted(serie)


def limiar_adaptativo(valores, k=4.0):
    """Mediana + k · (1,4826 · MAD): robusto a picos, sem limiar mágico fixo."""
    med = statistics.median(valores)
    mad = statistics.median([abs(v - med) for v in valores])
    return med + k * 1.4826 * mad, med, mad


def detectar_cortes(serie, k=4.0, distancia_minima=0.5):
    """Cortes = amostras acima do limiar adaptativo, respeitando a
    distância mínima entre cortes (fica o pico maior de cada vizinhança)."""
    valores = [d for _, d in serie]
    limiar, med, mad = limiar_adaptativo(valores, k)
    candidatos = [(t, d) for t, d in serie if d > limiar]
    cortes = []
    for t, d in candidatos:
        if cortes and t - cortes[-1][0] < distancia_minima:
            if d > cortes[-1][1]:
                cortes[-1] = (t, d)
        else:
            cortes.append((t, d))
    return {"limiar": round(limiar, 4), "mediana": round(med, 4),
            "mad": round(mad, 4),
            "cortes": [{"tempo": t, "diferenca": d} for t, d in cortes]}


def planos_de_cortes(cortes, duracao, fonte="bruto.mp4"):
    tempos = [0.0] + [c["tempo"] if isinstance(c, dict) else float(c)
                       for c in cortes] + [float(duracao)]
    return [plano(f"plano {i + 1}", fonte, a, b)
            for i, (a, b) in enumerate(zip(tempos, tempos[1:])) if b > a]


# -------------------------------------------------------------------- ritmo
def analisar_ritmo(duracoes):
    duracoes = [float(d) for d in duracoes]
    if not duracoes or any(d <= 0 for d in duracoes):
        raise ErroEdicao("informe durações de plano positivas")
    total = sum(duracoes)
    media = total / len(duracoes)
    mediana = statistics.median(duracoes)
    desvio = statistics.pstdev(duracoes) if len(duracoes) > 1 else 0.0
    curva, cursor = [], 0.0
    for i, d in enumerate(duracoes, 1):
        curva.append({"plano": i, "inicio": round(cursor, 3), "duracao": d,
                      "cortes_por_minuto_local": round(60.0 / d, 2)})
        cursor += d
    # terços do filme: o ritmo acelera ou desacelera?
    tercos = []
    for j in range(3):
        ini, fim = total * j / 3, total * (j + 1) / 3
        dentro = [c["duracao"] for c in curva if ini <= c["inicio"] < fim]
        tercos.append(round(statistics.mean(dentro), 3) if dentro else None)
    return {"planos": len(duracoes), "duracao_total": round(total, 3),
            "cortes": len(duracoes) - 1,
            "cortes_por_minuto": round((len(duracoes) - 1) / total * 60, 2),
            "planos_por_minuto": round(len(duracoes) / total * 60, 2),
            "duracao_media": round(media, 3), "duracao_mediana": round(mediana, 3),
            "mais_curto": min(duracoes), "mais_longo": max(duracoes),
            "desvio_padrao": round(desvio, 3),
            "coeficiente_variacao": round(desvio / media, 3) if media else 0.0,
            "media_por_terco": tercos, "curva": curva}


# ----------------------------------------------------------------- legendas
_TEMPO_SRT = re.compile(r"(\d+):(\d{2}):(\d{2}),(\d{3})")


def _srt_segundos(tc):
    m = _TEMPO_SRT.fullmatch(tc.strip())
    if not m:
        raise ErroEdicao(f"tempo SRT inválido: {tc!r}")
    h, mi, s, ms = (int(x) for x in m.groups())
    return h * 3600 + mi * 60 + s + ms / 1000


def _srt_tempo(segundos):
    ms = int(round(max(0.0, segundos) * 1000))
    return (f"{ms // 3600000:02d}:{(ms // 60000) % 60:02d}:"
            f"{(ms // 1000) % 60:02d},{ms % 1000:03d}")


def ler_srt(texto):
    blocos = re.split(r"\n\s*\n", texto.strip())
    legendas = []
    for bloco in blocos:
        linhas = [l for l in bloco.splitlines() if l.strip()]
        if not linhas:
            continue
        if "-->" not in linhas[0] and len(linhas) > 1 and "-->" in linhas[1]:
            linhas = linhas[1:]
        if "-->" not in linhas[0]:
            raise ErroEdicao(f"bloco SRT sem tempos: {bloco[:40]!r}")
        ini, fim = linhas[0].split("-->")
        ini, fim = _srt_segundos(ini), _srt_segundos(fim.strip().split()[0])
        if fim <= ini:
            raise ErroEdicao("legenda termina antes de começar")
        legendas.append({"inicio": ini, "fim": fim,
                         "texto": "\n".join(linhas[1:])})
    if not legendas:
        raise ErroEdicao("nenhuma legenda encontrada")
    return legendas


def escrever_srt(legendas):
    partes = []
    for i, leg in enumerate(legendas, 1):
        partes.append(f"{i}\n{_srt_tempo(leg['inicio'])} --> "
                      f"{_srt_tempo(leg['fim'])}\n{leg['texto']}")
    return "\n\n".join(partes) + "\n"


def deslocar_srt(legendas, segundos):
    return [{"inicio": max(0.0, l["inicio"] + segundos),
             "fim": max(0.0, l["fim"] + segundos), "texto": l["texto"]}
            for l in legendas]


def dividir_linhas(legendas, maximo=42):
    """Quebra linhas longas em duas (perto do meio, numa palavra)."""
    saida = []
    for leg in legendas:
        linhas = []
        for linha in leg["texto"].split("\n"):
            while len(linha) > maximo:
                corte = linha.rfind(" ", 0, maximo + 1)
                if corte <= 0:
                    corte = linha.find(" ", maximo)
                if corte <= 0:
                    break
                linhas.append(linha[:corte])
                linha = linha[corte + 1:]
            linhas.append(linha)
        saida.append({**leg, "texto": "\n".join(linhas)})
    return saida


def validar_srt(legendas, max_cps=20.0, max_linha=42, min_duracao=0.8):
    problemas = []
    for i, leg in enumerate(legendas, 1):
        dur = leg["fim"] - leg["inicio"]
        caracteres = len(leg["texto"].replace("\n", " "))
        cps = caracteres / dur if dur else math.inf
        if cps > max_cps:
            problemas.append({"legenda": i, "tipo": "cps_alto",
                              "detalhe": f"{cps:.1f} caracteres/s (máx. {max_cps:g})"})
        for linha in leg["texto"].split("\n"):
            if len(linha) > max_linha:
                problemas.append({"legenda": i, "tipo": "linha_longa",
                                  "detalhe": f"{len(linha)} caracteres (máx. {max_linha})"})
        if dur < min_duracao:
            problemas.append({"legenda": i, "tipo": "curta_demais",
                              "detalhe": f"{dur:.2f} s (mín. {min_duracao:g} s)"})
        if i > 1 and leg["inicio"] < legendas[i - 2]["fim"]:
            problemas.append({"legenda": i, "tipo": "sobreposicao",
                              "detalhe": f"começa {legendas[i - 2]['fim'] - leg['inicio']:.2f} s "
                                         "antes de a anterior terminar"})
    return problemas


# ------------------------------------------------------------------- ffmpeg
def comando_ffmpeg(planos, entrada="bruto.mp4", saida="montagem.mp4"):
    """Monta (sem executar) o filtergraph trim+concat da timeline."""
    tl = timeline(planos)
    partes, rotulos = [], []
    for i, p in enumerate(tl):
        partes.append(f"[0:v]trim=start={p['inicio_fonte']:g}:end={p['fim_fonte']:g},"
                      f"setpts=PTS-STARTPTS[v{i}]")
        partes.append(f"[0:a]atrim=start={p['inicio_fonte']:g}:end={p['fim_fonte']:g},"
                      f"asetpts=PTS-STARTPTS[a{i}]")
        rotulos.append(f"[v{i}][a{i}]")
    partes.append("".join(rotulos) + f"concat=n={len(tl)}:v=1:a=1[v][a]")
    grafo = ";".join(partes)
    return {"filtergraph": grafo,
            "comando": f'ffmpeg -i {entrada} -filter_complex "{grafo}" '
                       f'-map "[v]" -map "[a]" {saida}'}


# --------------------------------------------------------------------- demo
PLANOS_DEMO = [
    plano("abertura do porto", "bruto.mp4", 12.0, 16.0),
    plano("rede subindo", "bruto.mp4", 40.0, 42.5),
    plano("conversa no cais", "bruto.mp4", 58.0, 64.0),
    plano("close da mão", "bruto.mp4", 71.0, 72.5),
    plano("barco saindo", "bruto.mp4", 90.0, 93.0),
    plano("pôr do sol", "bruto.mp4", 120.0, 125.0),
    plano("gaivota", "bruto.mp4", 131.0, 133.0),
    plano("créditos sobre o mar", "bruto.mp4", 150.0, 154.0),
]

CORTES_DEMO = [4.0, 6.5, 12.5, 14.0, 17.0, 22.0, 24.0]

SRT_DEMO = """1
00:00:01,000 --> 00:00:03,500
O barco sai antes do sol nascer.

2
00:00:04,000 --> 00:00:06,000
A rede volta cheia, e o cais inteiro comemora a pesca do dia.

3
00:00:06,500 --> 00:00:07,000
Olha a gaivota!

4
00:00:07,500 --> 00:00:10,000
Amanhã a gente volta.
"""


def serie_demo():
    """Diferença entre quadros a cada 0,5 s: base baixa, picos nos cortes."""
    base = [0.04, 0.05, 0.03, 0.06, 0.04, 0.05]
    serie, i = [], 0
    t = 0.5
    while t < 28.0:
        d = 0.85 if t in CORTES_DEMO else base[i % len(base)]
        serie.append((round(t, 1), d))
        i += 1
        t = round(t + 0.5, 1)
    return serie


def demo():
    tl = timeline(PLANOS_DEMO)
    ritmo = analisar_ritmo([p["duracao"] for p in tl])
    deteccao = detectar_cortes(serie_demo())
    legendas = ler_srt(SRT_DEMO)
    problemas = validar_srt(legendas)
    return {
        "agente": "ARA 810 Edição de Vídeo",
        "planos": tl,
        "duracao_total": ritmo["duracao_total"],
        "ritmo": {k: v for k, v in ritmo.items() if k != "curva"},
        "curva": ritmo["curva"],
        "deteccao": deteccao,
        "legendas": {"total": len(legendas), "problemas": problemas},
        "edl": exportar_edl(PLANOS_DEMO),
        "ffmpeg": comando_ffmpeg(PLANOS_DEMO),
    }


# ------------------------------------------------------------------ gráfico
def grafico_svg():
    """Curva de ritmo: duração de cada plano ao longo da timeline."""
    d = demo()
    curva = d["curva"]
    W, H, mx, my = 820, 420, 70, 46
    total = d["duracao_total"]
    maior = max(c["duracao"] for c in curva) * 1.2
    def X(t): return mx + (W - 2 * mx) * t / total
    def Y(v): return H - my - (H - 2 * my) * v / maior
    pontos = " ".join(f"{X(c['inicio'] + c['duracao'] / 2):.1f},{Y(c['duracao']):.1f}"
                      for c in curva)
    media = d["ritmo"]["duracao_media"]
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">',
        f'<rect width="{W}" height="{H}" fill="#191512"/>',
        f'<text x="{W/2}" y="28" text-anchor="middle" font-family="monospace" '
        f'font-size="17" fill="#e8dcc0">ARA 810 · curva de ritmo da montagem demo</text>',
    ]
    for seg in range(0, int(total) + 1, 4):
        partes.append(f'<line x1="{X(seg):.1f}" y1="{my}" x2="{X(seg):.1f}" '
                      f'y2="{H-my}" stroke="#3a322a"/>')
        partes.append(f'<text x="{X(seg):.1f}" y="{H-my+18}" text-anchor="middle" '
                      f'font-family="monospace" font-size="11" fill="#a89880">{seg}s</text>')
    partes.append(f'<line x1="{mx}" y1="{Y(media):.1f}" x2="{W-mx}" y2="{Y(media):.1f}" '
                  f'stroke="#c8553d" stroke-dasharray="6 4"/>')
    partes.append(f'<text x="{W-mx}" y="{Y(media)-6:.1f}" text-anchor="end" '
                  f'font-family="monospace" font-size="11" fill="#c8553d">'
                  f'média {media:g} s/plano</text>')
    partes.append(f'<polyline points="{pontos}" fill="none" stroke="#e0a458" stroke-width="2.5"/>')
    for c in curva:
        x, y = X(c["inicio"] + c["duracao"] / 2), Y(c["duracao"])
        partes.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="#e8dcc0"/>')
        partes.append(f'<text x="{x:.1f}" y="{y-10:.1f}" text-anchor="middle" '
                      f'font-family="monospace" font-size="11" fill="#e8dcc0">'
                      f'{c["duracao"]:g}s</text>')
    partes.append(f'<text x="{W/2}" y="{H-8}" text-anchor="middle" font-family="monospace" '
                  f'font-size="11" fill="#a89880">8 planos · 28 s · '
                  f'{d["ritmo"]["cortes_por_minuto"]:g} cortes/min</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
