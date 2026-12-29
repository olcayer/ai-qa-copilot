FROM python:3.12-slim AS dependencies
WORKDIR /build
COPY apps/api/runtime.txt .
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --disable-pip-version-check --no-cache-dir -r runtime.txt

FROM python:3.12-slim AS runtime
ENV PATH="/opt/venv/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
RUN useradd --system --uid 10001 --no-create-home qa
COPY --from=dependencies /opt/venv /opt/venv
COPY apps/api/app ./apps/api/app
COPY data/synthetic ./data/synthetic
COPY evals ./evals
USER qa
EXPOSE 8000
CMD ["sh", "-c", "python -m apps.api.app.bootstrap && exec python -m uvicorn apps.api.app.main:app --host 0.0.0.0 --port 8000 --ws-max-size 131072"]
