.PHONY: test demo grafico serve assets check clean

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara810 demo

grafico:
	./bin/ara810 grafico

serve:
	./bin/ara810 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara810 grafico /tmp/grafico-810.svg
	diff assets/grafico.svg /tmp/grafico-810.svg

clean:
	find . -name __pycache__ -type d -exec rm -rf {} +
