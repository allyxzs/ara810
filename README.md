# ARA 810 — Edição de Vídeo

![Demonstração da moviola do ARA 810](assets/demo.gif)

<img src="assets/logo.svg" width="96" align="left" alt="Logo do ARA 810">

**Cortes, legendas e ritmo — na moviola da sua mesa, sem nuvem.**

O ARA 810 é uma mesa de corte local e determinística: monta a **timeline
de planos**, importa e exporta **EDL CMX3600**, **detecta cortes** numa
série de diferenças entre quadros com limiar adaptativo, mede o **ritmo**
da montagem (cortes/min, média e mediana de plano, curva de ritmo),
valida e corrige **legendas SRT** (CPS, linha longa, sobreposição,
deslocamento) e monta o **comando ffmpeg** da timeline — só o texto,
para você revisar e rodar quando quiser. Nenhuma IA de nuvem, nenhum
upload: o material nunca sai da máquina.

![Interface da moviola](assets/print.png)

## A montagem demo (valores conferidos, offline)

Oito planos de um curta do porto, 28 s no total:

| # | Plano | Duração | Timeline |
|---|---|---|---|
| 1 | abertura do porto | 4 s | 0–4 s |
| 2 | rede subindo | 2,5 s | 4–6,5 s |
| 3 | conversa no cais | 6 s | 6,5–12,5 s |
| 4 | close da mão | 1,5 s | 12,5–14 s |
| 5 | barco saindo | 3 s | 14–17 s |
| 6 | pôr do sol | 5 s | 17–22 s |
| 7 | gaivota | 2 s | 22–24 s |
| 8 | créditos sobre o mar | 4 s | 24–28 s |

- **Ritmo:** 7 cortes · **15 cortes/min** · média **3,5 s**/plano ·
  mediana 3,5 s · mais curto 1,5 s · mais longo 6 s · desvio 1,436 s.
- **Média por terço:** 4,167 → 3,167 → 3,0 s — o filme acelera no fim.
- **Detecção:** na série demo de diferenças (amostra a cada 0,5 s), o
  limiar adaptativo (mediana + 4·1,4826·MAD = **0,1093**) acha exatamente
  os 7 cortes: 4 s, 6,5 s, 12,5 s, 14 s, 17 s, 22 s e 24 s.
- **Legendas demo:** 4 legendas, **4 problemas** — a nº 2 tem 30,5
  caracteres/s e uma linha de 61 caracteres; a nº 3 tem 30,0 CPS e dura
  só 0,50 s. `--dividir` quebra a linha longa em duas de até 42.

![Curva de ritmo da montagem demo](assets/grafico.svg)

## Como rodar

Só Python 3.10+ da biblioteca padrão — nenhuma dependência.

```bash
./bin/ara810 demo                              # montagem demo determinística
./bin/ara810 edl                               # EDL CMX3600 da demo
./bin/ara810 edl --importar exemplo/montagem.edl
./bin/ara810 edl --ffmpeg                      # filtergraph trim+concat (só texto)
./bin/ara810 ritmo --planos 4,2.5,6,1.5        # ritmo de durações dadas
./bin/ara810 ritmo --csv exemplo/diferencas.csv  # detecta cortes na série
./bin/ara810 legendas exemplo/legendas.srt     # valida CPS/linhas/tempos
./bin/ara810 legendas exemplo/legendas.srt --dividir --deslocar 0.5 > corrigidas.srt
./bin/ara810 grafico                           # regenera assets/grafico.svg
./bin/ara810 serve                             # http://127.0.0.1:8100
```

A série de diferenças é um CSV `tempo,diferenca` — o que qualquer
ferramenta de análise de quadros exporta (diferença média entre quadros
consecutivos, por exemplo). O limiar não é um número mágico: é
`mediana + k·1,4826·MAD` (k = 4), robusto aos próprios picos de corte,
com distância mínima de 0,5 s entre cortes.

## Interface web

Em `http://127.0.0.1:8100` (só localhost) fica a **moviola**: dois rolos
de película girando, o visor com o plano atual e seu timecode, a fita
com os quadros proporcionais à duração de cada plano (clique para
saltar), a cabeça de leitura deslizante, a ficha de ritmo com exportação
de EDL/comando ffmpeg e a cartela de legendas SRT editável com validação
ao vivo.

## API JSON

| Rota | O que faz |
|---|---|
| `GET /api/health` | saúde do agente |
| `GET /api/demo` | montagem demo completa (planos, ritmo, detecção, EDL) |
| `GET /api/grafico.svg` | curva de ritmo em SVG |
| `POST /api/ritmo` `{"duracoes": [4, 2.5, 6]}` | análise de ritmo |
| `POST /api/detectar` `{"csv": "…"}` ou `{"serie": [[t, d], …]}` | cortes detectados |
| `POST /api/legendas` `{"srt": "…", "dividir": true, "deslocar": 0.5}` | valida/corrige SRT |
| `POST /api/edl` `{"planos": […]}` | EDL CMX3600 + comando ffmpeg |

Respostas 200/400/404/405 conforme o caso.

## Testes

```bash
make test   # ou: python3 -m unittest discover -s tests -v
```

20 testes, todos offline: timeline e timecode (ida e volta), EDL
export/import (roundtrip), detecção dos 7 cortes da demo, distância
mínima entre picos, ritmo com valores fixos, SRT (validação,
sobreposição, dividir, deslocar), filtergraph, gráfico byte a byte,
demo determinística e o servidor HTTP real. O CI (ubuntu-24.04) confere
o `grafico.svg` byte a byte.

## Estrutura

```
bin/ara810               lançador
src/moviola/
  core.py                timeline, EDL, detecção, ritmo, SRT, ffmpeg, gráfico
  server.py              HTTP só em 127.0.0.1:8100
  web.py                 a moviola (HTML/CSS/JS à mão, sem CDN)
  cli.py                 demo/grafico/serve/edl/ritmo/legendas
exemplo/                 timeline.csv, diferencas.csv, legendas.srt, montagem.edl
tests/                   testes offline
tools/make_assets.py     gera print.png e demo.gif da demo real
assets/                  logo, demo.gif, print.png, grafico.svg
```

## Privacidade e limites honestos

- 100% local: sem rede, sem conta, sem telemetria, sem fonte externa.
- Não decodifica vídeo: trabalha com a timeline, a EDL, a série de
  diferenças e as legendas — os metadados da montagem. O comando ffmpeg
  é gerado como texto; executá-lo (ou não) é decisão sua.
- EDL em non-drop frame a 30 fps por padrão; timecodes são arredondados
  ao quadro mais próximo.

## Licença

MIT © 2026 allyxzs — veja [LICENSE](LICENSE).
