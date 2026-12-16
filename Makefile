.PHONY: build check panel panel-probe

build:   ## перегенерировать адаптеры из канона
	python3 build-adapters.py

check:   ## адаптеры == генерация из канона
	python3 check-surfaces.py

# Панель агентов по документации (core T-20261215-2, п. 6): evals/docs-panel.
# Гоняется на Mac владельца через Woodpecker (workspace-run-make), там стоят
# и вошли клиенты. CLIENT=claude|codex|cursor VARIANT=mcp|web TASKS=t4-body-size.t5-redis
panel-probe:  ## какие клиенты агентов установлены
	python3 evals/docs-panel/run.py --probe

panel:   ## прогнать панель: make panel CLIENT=claude VARIANT=mcp [TASKS=…] [MODEL=…]
	python3 evals/docs-panel/run.py --client $(CLIENT) --variant $(or $(VARIANT),mcp) $(if $(TASKS),--tasks $(TASKS)) $(if $(MODEL),--model $(MODEL))
