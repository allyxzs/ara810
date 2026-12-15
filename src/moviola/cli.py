import argparse
import json
import sys
from pathlib import Path

from . import core
from .server import servir

AJUDA = """ARA 810 · Edição de Vídeo — cortes, legendas e ritmo na moviola local.

Uso: ara810 <comando> [opções]

Comandos:
  demo                     montagem demo determinística (8 planos, 28 s)
  grafico [ARQUIVO]        curva de ritmo em SVG (padrão: assets/grafico.svg)
  edl                      EDL CMX3600 da demo
  edl --importar F.edl     lê uma EDL e lista os planos
  edl --ffmpeg             comando ffmpeg (só o texto; nada é executado)
  ritmo                    ritmo da demo
  ritmo --planos 4,2.5,6   ritmo de durações dadas
  ritmo --csv F.csv        detecta cortes numa série tempo,diferenca
  legendas F.srt           valida CPS, linhas, duração e sobreposição
  legendas F.srt --deslocar 0.5 --dividir   imprime o SRT corrigido
  serve [--porta N]        moviola em http://127.0.0.1:8100
  --version | help

Tudo local e determinístico: nenhuma IA de nuvem, nenhum upload.
"""


def _ritmo_texto(r):
    return (f"{r['planos']} planos · {r['duracao_total']:g} s · "
            f"{r['cortes']} cortes · {r['cortes_por_minuto']:g} cortes/min\n"
            f"média {r['duracao_media']:g} s · mediana {r['duracao_mediana']:g} s · "
            f"mais curto {r['mais_curto']:g} s · mais longo {r['mais_longo']:g} s · "
            f"desvio {r['desvio_padrao']:g} s\n"
            f"média por terço: {' → '.join(str(t) for t in r['media_por_terco'])} s")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("help", "-h", "--help"):
        print(AJUDA)
        return 0
    if argv[0] == "--version":
        print(f"ara810 {core.VERSAO}")
        return 0
    comando, resto = argv[0], argv[1:]
    p = argparse.ArgumentParser(prog=f"ara810 {comando}")
    try:
        if comando == "demo":
            d = core.demo()
            print("ARA 810 · Edição de Vídeo — montagem demo (offline)")
            for i, pl in enumerate(d["planos"], 1):
                print(f"  {i}. {pl['nome']} — {pl['duracao']:g} s "
                      f"(timeline {pl['inicio_timeline']:g}–{pl['fim_timeline']:g} s)")
            print(_ritmo_texto({**d["ritmo"], "curva": d["curva"]}))
            print("cortes detectados: " +
                  ", ".join(f"{c['tempo']:g}s" for c in d["deteccao"]["cortes"]) +
                  f" (limiar adaptativo {d['deteccao']['limiar']:g})")
            print(f"legendas demo: {d['legendas']['total']} · "
                  f"{len(d['legendas']['problemas'])} problemas de validação")
        elif comando == "grafico":
            p.add_argument("arquivo", nargs="?")
            a = p.parse_args(resto)
            destino = Path(a.arquivo) if a.arquivo else (
                Path(__file__).resolve().parents[2] / "assets" / "grafico.svg")
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(core.grafico_svg(), encoding="utf-8")
            print(f"gráfico gravado em {destino}")
        elif comando == "edl":
            p.add_argument("--importar")
            p.add_argument("--ffmpeg", action="store_true")
            a = p.parse_args(resto)
            if a.importar:
                planos = core.importar_edl(
                    Path(a.importar).read_text(encoding="utf-8"))
                for i, pl in enumerate(core.timeline(planos), 1):
                    print(f"{i}. {pl['nome']} ({pl['fonte']}) "
                          f"{pl['inicio_fonte']:g}–{pl['fim_fonte']:g} s")
                print(f"total: {core.duracao_total(planos):g} s")
            elif a.ffmpeg:
                print(core.comando_ffmpeg(core.PLANOS_DEMO)["comando"])
            else:
                print(core.exportar_edl(core.PLANOS_DEMO), end="")
        elif comando == "ritmo":
            p.add_argument("--planos")
            p.add_argument("--csv")
            a = p.parse_args(resto)
            if a.csv:
                serie = core.ler_serie_csv(Path(a.csv).read_text(encoding="utf-8"))
                det = core.detectar_cortes(serie)
                print(f"limiar adaptativo {det['limiar']:g} "
                      f"(mediana {det['mediana']:g}, MAD {det['mad']:g})")
                print("cortes: " + (", ".join(f"{c['tempo']:g}s"
                                              for c in det["cortes"]) or "nenhum"))
                planos = core.planos_de_cortes(det["cortes"], serie[-1][0] + 0.5)
                print(_ritmo_texto(core.analisar_ritmo(
                    [pl["duracao"] for pl in planos])))
            else:
                duracoes = ([float(x) for x in a.planos.split(",")] if a.planos
                            else [pl["duracao"] for pl in core.PLANOS_DEMO])
                print(_ritmo_texto(core.analisar_ritmo(duracoes)))
        elif comando == "legendas":
            p.add_argument("arquivo")
            p.add_argument("--deslocar", type=float, default=0.0)
            p.add_argument("--dividir", action="store_true")
            a = p.parse_args(resto)
            legendas = core.ler_srt(Path(a.arquivo).read_text(encoding="utf-8"))
            if a.dividir:
                legendas = core.dividir_linhas(legendas)
            if a.deslocar:
                legendas = core.deslocar_srt(legendas, a.deslocar)
            if a.dividir or a.deslocar:
                print(core.escrever_srt(legendas), end="")
            problemas = core.validar_srt(legendas)
            print(f"{len(legendas)} legendas · {len(problemas)} problemas",
                  file=sys.stderr if (a.dividir or a.deslocar) else sys.stdout)
            for pr in problemas:
                print(f"  legenda {pr['legenda']}: {pr['tipo']} — {pr['detalhe']}",
                      file=sys.stderr if (a.dividir or a.deslocar) else sys.stdout)
        elif comando == "serve":
            p.add_argument("--porta", type=int, default=8100)
            servir(p.parse_args(resto).porta)
        else:
            print(f"comando desconhecido: {comando}\n\n{AJUDA}", file=sys.stderr)
            return 2
    except (core.ErroEdicao, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0
