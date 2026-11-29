# syntax=docker/dockerfile:1
# PharmaSkills CLI and MCP server image. Multi-stage: build the wheel, install it into a venv,
# run as a non-root user. `docker run --rm IMAGE doctor --no-network`, `... mcp serve`.

FROM python:3.12-slim AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
WORKDIR /src
RUN pip install "build>=1.2" "hatchling>=1.25"
COPY pyproject.toml README.md LICENSE NOTICE DISCLAIMER.md ./
COPY src ./src
COPY skills ./skills
COPY scripts/hatch_build.py scripts/hatch_metadata.py scripts/pypi_readme.py ./scripts/
RUN python -m build --wheel --no-isolation --outdir /dist

FROM python:3.12-slim AS runtime
ARG VERSION=dev
LABEL org.opencontainers.image.title="pharmaskills" \
      org.opencontainers.image.description="Pharma skills for AI agents: CLI and MCP server" \
      org.opencontainers.image.source="https://github.com/aiagentpro/pharmaskills" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${VERSION}" \
      io.modelcontextprotocol.server.name="io.github.aiagentpro/pharmaskills"
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}"
RUN python -m venv /opt/venv
COPY --from=build /dist/*.whl /tmp/wheels/
RUN pip install /tmp/wheels/*.whl && rm -rf /tmp/wheels
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin pharma
USER pharma
WORKDIR /work
ENTRYPOINT ["pharmaskills"]
CMD ["--help"]
