PYTHON ?= .venv/bin/python
.PHONY: setup test atualizar atualizar-gitlab consolidar verificar-publicacao catalogo
setup:
	python3 -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt
	.venv/bin/python -m playwright install chromium
test:
	PYTHONPATH=pipeline $(PYTHON) -m unittest discover -s tests -v
atualizar:
	$(PYTHON) pipeline/atualizar.py atualizar
atualizar-gitlab:
	$(PYTHON) pipeline/atualizar.py atualizar --token
consolidar:
	$(PYTHON) pipeline/atualizar.py consolidar
verificar-publicacao:
	$(PYTHON) pipeline/verificar_publicacao.py

catalogo:
	$(PYTHON) pipeline/catalogo.py
