# Documento técnico (LaTeX)

- `relatorio.tex`: documento principal.
- `resultados.tex`: tabelas e números, **gerado** por `benchmark.py` (não editar à mão).
- `figuras/`: imagens ampliadas, também geradas por `benchmark.py`.

## Regerar medições e figuras

```
py relatorio/benchmark.py      # a partir da raiz do projeto
```

## Compilar

Localmente (TeX Live/MiKTeX): `latexmk -pdf relatorio.tex`, ou rode `pdflatex relatorio.tex` duas vezes.

No Overleaf: envie `relatorio.tex`, `resultados.tex` e a pasta `figuras/`.
