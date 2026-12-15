import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core
from .web import PAGINA

LIMITE = 1_000_000


def fazer_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, codigo, corpo, tipo="application/json; charset=utf-8"):
            dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _json(self, codigo, obj):
            self._enviar(codigo, json.dumps(obj, ensure_ascii=False))

        def _erro(self, codigo, msg):
            self._json(codigo, {"erro": msg})

        def do_GET(self):
            try:
                if self.path == "/":
                    self._enviar(200, PAGINA, "text/html; charset=utf-8")
                elif self.path == "/api/health":
                    self._json(200, {"ok": True, "agente": "ARA 810 Edição de Vídeo",
                                     "versao": core.VERSAO})
                elif self.path == "/api/demo":
                    d = core.demo()
                    d["srt_demo"] = core.SRT_DEMO
                    self._json(200, d)
                elif self.path == "/api/grafico.svg":
                    self._enviar(200, core.grafico_svg(), "image/svg+xml; charset=utf-8")
                else:
                    self._erro(404, "rota não encontrada")
            except core.ErroEdicao as e:
                self._erro(400, str(e))

        def do_POST(self):
            rotas = ("/api/ritmo", "/api/detectar", "/api/legendas", "/api/edl")
            if self.path not in rotas:
                return self._erro(404, "rota não encontrada")
            try:
                tamanho = int(self.headers.get("Content-Length") or 0)
                if tamanho > LIMITE:
                    raise core.ErroEdicao("corpo grande demais")
                corpo = json.loads(self.rfile.read(tamanho) or b"{}")
                if self.path == "/api/ritmo":
                    self._json(200, core.analisar_ritmo(corpo["duracoes"]))
                elif self.path == "/api/detectar":
                    serie = (core.ler_serie_csv(corpo["csv"]) if "csv" in corpo
                             else [(float(t), float(d)) for t, d in corpo["serie"]])
                    self._json(200, core.detectar_cortes(
                        serie, k=float(corpo.get("k", 4.0))))
                elif self.path == "/api/legendas":
                    legendas = core.ler_srt(corpo["srt"])
                    if corpo.get("dividir"):
                        legendas = core.dividir_linhas(legendas)
                    if corpo.get("deslocar"):
                        legendas = core.deslocar_srt(legendas, float(corpo["deslocar"]))
                    self._json(200, {"total": len(legendas),
                                     "problemas": core.validar_srt(legendas),
                                     "srt": core.escrever_srt(legendas)})
                else:  # /api/edl
                    planos = [core.plano(p["nome"], p["fonte"],
                                         p["inicio_fonte"], p["fim_fonte"])
                              for p in corpo["planos"]]
                    self._json(200, {"edl": core.exportar_edl(planos),
                                     "ffmpeg": core.comando_ffmpeg(planos)})
            except (ValueError, KeyError, TypeError) as e:
                self._erro(400, str(e) or "pedido inválido")

        def do_PUT(self):
            self._erro(405, "método não permitido")

        do_DELETE = do_PUT
        do_PATCH = do_PUT

    return Handler


def servir(porta=8100):
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), fazer_handler())
    print(f"ARA 810 Edição de Vídeo (moviola) em http://127.0.0.1:{porta} "
          "(Ctrl+C para parar)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
