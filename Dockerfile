# Two images from one core (Python package + the four MCP servers):
#
#   bio-harness        one scientist: opencode (browser or terminal UI) + the servers, their own model
#     docker build -t bio-harness .
#     docker run --rm -it --init -p 127.0.0.1:4096:4096 -e ANTHROPIC_API_KEY -v "$PWD":/workspace bio-harness
#
#   bio-harness-serve  many users: the servers over HTTP, behind LibreChat with sign-on and shared models
#     docker build --target serve -t bio-harness-serve .     (normally via serve/compose.yaml)
#
# See docs/docker.md and docs/serve.md.

ARG PYTHON_IMAGE=python:3.12-slim-bookworm

# ------------------------------------------------------------------------------------------ core
FROM ${PYTHON_IMAGE} AS core

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Corporate TLS proxies: certificates dropped in docker/certs/ are trusted by pip, Python and opencode.
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
    BIOHARNESS_WORKSPACE=/workspace

COPY docker/certs/ /usr/local/share/ca-certificates/extra/
RUN update-ca-certificates

# uv runs the optional public MCP servers (`--add gget`, `--add biomcp`).
RUN pip install uv

WORKDIR /opt/bio-harness
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install . && bioharness --version

RUN useradd --create-home --uid 1000 --shell /bin/bash bio \
 && mkdir -p /workspace /home/bio/.local/share/opencode /home/bio/.cache/opencode \
 && chown -R bio:bio /workspace /home/bio
COPY docker/entrypoint.sh /usr/local/bin/bioharness-entrypoint
WORKDIR /workspace
# The entrypoint starts as root only to switch to the user who owns the project folder.
ENTRYPOINT ["bioharness-entrypoint"]

# ----------------------------------------------------------------------------------------- serve
FROM core AS serve
EXPOSE 8000
VOLUME ["/workspace"]
# `setup` prepares /workspace and librechat.yaml; `mcp data|plot|stats|provenance` runs one server.
CMD ["setup"]

# ----------------------------------------------------------------------------------- bio-harness
FROM core AS bio-harness

ARG OPENCODE_VERSION=1.19.6
ARG TARGETARCH
ENV OPENCODE_DISABLE_AUTOUPDATE=1

# opencode is a single binary; take it straight from its npm package so no Node.js is needed.
RUN set -eux; \
    case "${TARGETARCH:-$(dpkg --print-architecture)}" in \
      amd64) pkg=opencode-linux-x64-baseline ;; \
      arm64) pkg=opencode-linux-arm64 ;; \
      *) echo "unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    python -c "import sys, tarfile, urllib.request; \
tarfile.open(fileobj=urllib.request.urlopen(sys.argv[1]), mode='r|gz').extractall('/tmp', filter='data')" \
      "https://registry.npmjs.org/${pkg}/-/${pkg}-${OPENCODE_VERSION}.tgz"; \
    install -m 0755 /tmp/package/bin/opencode /usr/local/bin/opencode; \
    rm -rf /tmp/package; \
    opencode --version
COPY --chown=bio:bio docker/opencode-global.json /home/bio/.config/opencode/opencode.json

EXPOSE 4096
VOLUME ["/workspace", "/home/bio/.local/share/opencode"]
CMD ["web"]
