import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from moviola import core
from moviola.cli import main
from moviola.server import fazer_handler

RAIZ = Path(__file__).resolve().parents[1]


class TestTimeline(unittest.TestCase):
    def test_demo_total_e_cumulativo(self):
        tl = core.timeline(core.PLANOS_DEMO)
        self.assertEqual(len(tl), 8)
        self.assertEqual(tl[-1]["fim_timeline"], 28.0)
        self.assertEqual(tl[1]["inicio_timeline"], 4.0)
        self.assertEqual(core.duracao_total(core.PLANOS_DEMO), 28.0)

    def test_plano_invalido(self):
        with self.assertRaises(core.ErroEdicao):
            core.plano("x", "a.mp4", 5, 5)

    def test_timecode_ida_e_volta(self):
        self.assertEqual(core.timecode(6.5), "00:00:06:15")
        self.assertEqual(core.segundos_de_timecode("00:00:06:15"), 6.5)
        self.assertEqual(core.timecode(3661.0), "01:01:01:00")
        with self.assertRaises(core.ErroEdicao):
            core.segundos_de_timecode("00:00:06:30")


class TestEdl(unittest.TestCase):
    def test_exporta_cmx3600(self):
        edl = core.exportar_edl(core.PLANOS_DEMO)
        self.assertIn("TITLE: ARA810", edl)
        self.assertIn("FCM: NON-DROP FRAME", edl)
        self.assertIn("001  AX       V     C        00:00:12:00 00:00:16:00 "
                      "00:00:00:00 00:00:04:00", edl)

    def test_roundtrip(self):
        planos = core.importar_edl(core.exportar_edl(core.PLANOS_DEMO))
        self.assertEqual([p["nome"] for p in planos],
                         [p["nome"] for p in core.PLANOS_DEMO])
        self.assertEqual([p["duracao"] for p in planos],
                         [p["duracao"] for p in core.PLANOS_DEMO])

    def test_importa_exemplo_e_rejeita_vazia(self):
        planos = core.importar_edl((RAIZ / "exemplo/montagem.edl").read_text())
        self.assertEqual(core.duracao_total(planos), 28.0)
        with self.assertRaises(core.ErroEdicao):
            core.importar_edl("TITLE: nada\n")


class TestCortesERitmo(unittest.TestCase):
    def test_detecta_os_sete_cortes_da_demo(self):
        det = core.detectar_cortes(core.serie_demo())
        self.assertEqual([c["tempo"] for c in det["cortes"]], core.CORTES_DEMO)
        self.assertAlmostEqual(det["limiar"], 0.1093, places=4)

    def test_csv_exemplo(self):
        serie = core.ler_serie_csv((RAIZ / "exemplo/diferencas.csv").read_text())
        det = core.detectar_cortes(serie)
        self.assertEqual(len(det["cortes"]), 7)
        planos = core.planos_de_cortes(det["cortes"], 28.0)
        self.assertEqual([p["duracao"] for p in planos],
                         [p["duracao"] for p in core.PLANOS_DEMO])

    def test_distancia_minima_funde_picos(self):
        serie = [(float(i), 0.05) for i in range(20)]
        serie[5] = (5.0, 0.9)
        serie.insert(6, (5.2, 0.95))
        det = core.detectar_cortes(serie)
        self.assertEqual([c["tempo"] for c in det["cortes"]], [5.2])

    def test_ritmo_demo_valores_fixos(self):
        r = core.analisar_ritmo([p["duracao"] for p in core.PLANOS_DEMO])
        self.assertEqual(r["cortes_por_minuto"], 15.0)
        self.assertEqual(r["duracao_media"], 3.5)
        self.assertEqual(r["duracao_mediana"], 3.5)
        self.assertEqual(r["media_por_terco"], [4.167, 3.167, 3.0])
        self.assertEqual(len(r["curva"]), 8)


class TestLegendas(unittest.TestCase):
    def test_ler_e_escrever_roundtrip(self):
        legs = core.ler_srt(core.SRT_DEMO)
        self.assertEqual(len(legs), 4)
        self.assertEqual(core.ler_srt(core.escrever_srt(legs)), legs)

    def test_validacao_demo(self):
        problemas = core.validar_srt(core.ler_srt(core.SRT_DEMO))
        tipos = [(p["legenda"], p["tipo"]) for p in problemas]
        self.assertEqual(tipos, [(2, "cps_alto"), (2, "linha_longa"),
                                 (3, "cps_alto"), (3, "curta_demais")])

    def test_sobreposicao_e_correcoes(self):
        legs = core.ler_srt("1\n00:00:01,000 --> 00:00:03,000\nOi.\n\n"
                            "2\n00:00:02,500 --> 00:00:04,000\nTchau.\n")
        self.assertEqual(core.validar_srt(legs)[0]["tipo"], "sobreposicao")
        divididas = core.dividir_linhas(core.ler_srt(core.SRT_DEMO))
        self.assertTrue(all(len(l) <= 42 for leg in divididas
                            for l in leg["texto"].split("\n")))
        deslocadas = core.deslocar_srt(divididas, 0.5)
        self.assertEqual(deslocadas[0]["inicio"], 1.5)
        self.assertEqual(core.deslocar_srt(legs, -5)[0]["inicio"], 0.0)


class TestFfmpegGraficoDemo(unittest.TestCase):
    def test_filtergraph(self):
        f = core.comando_ffmpeg(core.PLANOS_DEMO)
        self.assertIn("trim=start=12:end=16", f["filtergraph"])
        self.assertIn("concat=n=8:v=1:a=1", f["filtergraph"])
        self.assertTrue(f["comando"].startswith("ffmpeg -i bruto.mp4"))

    def test_grafico_deterministico_e_igual_ao_asset(self):
        svg = core.grafico_svg()
        self.assertEqual(svg, core.grafico_svg())
        self.assertIn("curva de ritmo", svg)
        self.assertEqual(svg, (RAIZ / "assets/grafico.svg").read_text())

    def test_demo_deterministica(self):
        self.assertEqual(core.demo(), core.demo())
        self.assertEqual(core.demo()["duracao_total"], 28.0)

    def test_cli(self):
        self.assertEqual(main(["demo"]), 0)
        self.assertEqual(main(["ritmo", "--planos", "4,2.5,6"]), 0)
        self.assertEqual(main(["edl"]), 0)
        self.assertEqual(main(["--version"]), 0)
        self.assertEqual(main(["inexistente"]), 2)


class TestServidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), fazer_handler())
        cls.porta = cls.servidor.server_address[1]
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def _get(self, caminho):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.porta}{caminho}", timeout=5) as r:
            return r.status, r.read().decode()

    def _post(self, caminho, obj):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.porta}{caminho}",
            data=json.dumps(obj).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_health_e_pagina(self):
        status, corpo = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(corpo)["ok"])
        status, pagina = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("MOVIOLA", pagina)

    def test_demo_e_ritmo(self):
        _, corpo = self._get("/api/demo")
        self.assertEqual(json.loads(corpo)["duracao_total"], 28.0)
        status, r = self._post("/api/ritmo", {"duracoes": [4, 2.5, 6]})
        self.assertEqual(status, 200)
        self.assertEqual(r["planos"], 3)

    def test_legendas_e_erros(self):
        status, r = self._post("/api/legendas",
                               {"srt": core.SRT_DEMO, "dividir": True})
        self.assertEqual(status, 200)
        self.assertEqual(r["total"], 4)
        status, _ = self._post("/api/legendas", {"srt": "lixo"})
        self.assertEqual(status, 400)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/nada")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
