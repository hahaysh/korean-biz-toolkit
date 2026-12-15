# Optional self-hosting image (MCPize builds from mcpize.yaml and does not need it).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    MCP_TRANSPORT=http \
    MCP_STATELESS=1 \
    PORT=8080

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY mcpize.yaml ./

RUN pip install --no-cache-dir uv && uv sync --frozen --no-dev

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",8080)}/health')"
CMD [".venv/bin/python", "-m", "korean_biz_toolkit.server"]
