# Changelog

## 1.0.0 — 2026-12-15

- Primeira versão do ARA 810 Edição de Vídeo: moviola local e
  determinística (Python, só biblioteca padrão, sem IA de nuvem).
- Timeline de cortes, import/export de EDL CMX3600, detecção de cortes
  por série de diferenças entre quadros com limiar adaptativo
  (mediana + MAD), análise de ritmo (cortes/min, média/mediana de plano,
  média por terço, curva de ritmo).
- Legendas SRT: validar CPS/linha longa/duração/sobreposição, deslocar
  tempos e dividir linhas longas.
- Gerador de filtergraph/comando ffmpeg a partir da timeline (só o
  texto; nada é executado).
- Interface de moviola em 127.0.0.1:8100 (rolos, visor, fita de planos,
  cabeça de leitura, ficha de ritmo e cartela de legendas); CLI
  demo/grafico/edl/ritmo/legendas/serve; demo offline com valores fixos.
