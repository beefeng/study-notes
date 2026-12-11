FROM python:3.12-slim-bookworm

ENV NO_PROXY="localhost,127.0.0.1,host-gateway,host.docker.internal" \
    no_proxy="localhost,127.0.0.1,host-gateway,host.docker.internal"

RUN apt-get update -qq \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/harbor-acp-venv \
    && /opt/harbor-acp-venv/bin/pip install --no-cache-dir "agent-client-protocol==0.12.1" uv

WORKDIR /workspace
