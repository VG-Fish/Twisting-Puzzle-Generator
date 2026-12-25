FROM node:24-bookworm-slim AS web
WORKDIR /build
COPY twist-puzzle/web/package*.json ./
RUN npm ci
COPY twist-puzzle/web/index.html twist-puzzle/web/vite.config.js ./
COPY twist-puzzle/web/src/ ./src/
COPY twist-puzzle/web/create/index.html ./create/index.html
COPY twist-puzzle/web/play/index.html ./play/index.html
RUN npm run build -- --mode release && cp node_modules/three/LICENSE dist/three-license.txt

FROM python:3.13-slim-bookworm AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.12.22 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY twist-puzzle/pyproject.toml twist-puzzle/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --python /usr/local/bin/python
COPY twist-puzzle/core/*.py ./core/
COPY twist-puzzle/export/*.py ./export/
COPY twist-puzzle/generate/__init__.py twist-puzzle/generate/files.py twist-puzzle/generate/inputs.py twist-puzzle/generate/fit.py ./generate/
COPY twist-puzzle/server/__init__.py twist-puzzle/server/release.py ./server/
COPY twist-puzzle/examples/summer.jpg twist-puzzle/examples/winter.jpg twist-puzzle/examples/README.md ./examples/
COPY --from=web /build/dist ./web/dist
COPY release/notices.py /tmp/notices.py
COPY LICENSE ./LICENSE
RUN .venv/bin/python /tmp/notices.py /app /app/notices && rm /tmp/notices.py && useradd -m -u 1000 puzzle
USER 1000
EXPOSE 7860
CMD ["/app/.venv/bin/python", "-m", "server.release", "--hosted"]
