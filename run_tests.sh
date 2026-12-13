#!/usr/bin/env bash
# Одна команда: окружение -> тесты -> HTML-отчёты (результаты и покрытие).
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
.venv/bin/pip install --quiet -r requirements.txt

mkdir -p reports
.venv/bin/python -m pytest \
    --cov=loganalyzer \
    --cov-report=term-missing \
    --cov-report=html:reports/coverage \
    --cov-fail-under=80 \
    --html=reports/tests.html --self-contained-html

echo
echo "HTML-отчёт по тестам:   reports/tests.html"
echo "HTML-отчёт по покрытию: reports/coverage/index.html"
