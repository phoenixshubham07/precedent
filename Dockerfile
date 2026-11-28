# syntax=docker/dockerfile:1

# ---- build stage: produce wheels only -------------------------------------
FROM python:3.12-slim AS build
WORKDIR /src
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip wheel --no-cache-dir --wheel-dir /wheels .

# ---- runtime stage: no compilers, non-root -------------------------------
FROM python:3.12-slim AS runtime

LABEL org.opencontainers.image.title="aftershock" \
      org.opencontainers.image.description="Change-impact analysis for service ecosystems" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AFTERSHOCK_DATASET=/app/data/raw/PS04_Before_It_Breaks.xlsx

RUN useradd --create-home --uid 10001 app
WORKDIR /app

COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/*.whl && rm -rf /wheels

COPY --chown=app:app data ./data

USER app
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"

CMD ["uvicorn", "aftershock.api:app", "--host", "0.0.0.0", "--port", "8000"]
