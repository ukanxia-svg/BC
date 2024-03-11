.PHONY: create-env activate install build start stop migrate restart rebuild logs bash test coverage report report-html, test-only

# Crear entorno virtual
create-venv:
	python -m venv venv
	@echo "No olvides activar el entorno virtual ejecutando 'source venv/bin/activate'"

# Instalar dependencias
install:
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

# AWS codeartifact
codeartifact:
	aws --profile devops codeartifact login --tool pip --repository ds-copan-artifact --domain dralmey --domain-owner 606212394872 --region us-east-1

build:
	@docker compose build --build-arg AWS_ACCESS_KEY_ID=$(AWS_ACCESS_KEY_ID) --build-arg AWS_SECRET_ACCESS_KEY=$(AWS_SECRET_ACCESS_KEY)

# Iniciar todos los servicios
start:
	docker compose up -d

# Detener todos los servicios
stop:
	docker compose down

# Reconstruir y reiniciar todos los servicios
restart: stop start

# Ver el estado de los servicios
status:
	docker compose ps

# Reconstruir y reiniciar todos los servicios
rebuild:
	docker compose down
	docker compose build
	docker compose up -d

# Ver los logs
logs:
	docker compose logs -f

# bash
bash:
	docker compose exec -it iam_worker bash

# Ejecutar tests
test:
	export PYTHONPATH=./src:$$PYTHONPATH; pytest -v tests/
# Ejecutar tests por arhcivo en application
test-only:
    
	export PYTHONPATH=./src:$$PYTHONPATH; pytest -v tests/application/$(TEST)
    
# Ejecutar tests con cobertura de código
coverage:
	export PYTHONPATH=./src:$$PYTHONPATH; coverage run -m pytest

# Reporte de cobertura de código
report:
	coverage report -m

# Reporte de cobertura de código en html
report-html:
	coverage html