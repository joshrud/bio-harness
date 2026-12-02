# bio-harness: opencode + the bio-harness MCP servers in one image.
#
#   docker build -t bio-harness .
#   docker run --rm -it --init -p 127.0.0.1:4096:4096 -e ANTHROPIC_API_KEY -v "$PWD":/workspace bio-harness
#
# Then open http://localhost:4096. See docs/docker.md for self-hosted models and compose files.

ARG PYTHON_IMAGE=python:3.12-slim-bookworm

FROM ${PYTHON_IMAGE}

ARG OPENCODE_VERSION=1.19.6
ARG TARGETARCH

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Corporate TLS proxies: certificates dropped in docker/certs/ are trusted by pip, Python and opencode.
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
    OPENCODE_DISABLE_AUTOUPDATE=1 \
    BIOHARNESS_WORKSPACE=/workspace

COPY docker/certs/ /usr/local/share/ca-certificates/extra/
RUN update-ca-certificates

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
COPY docker/opencode-global.json /home/bio/.config/opencode/opencode.json

USER bio
WORKDIR /workspace

# Warm opencode's provider runtime cache so the first chat doesn't wait on (or need) npm.
RUN cd /tmp && opencode models >/dev/null 2>&1 || true

# The entrypoint starts as root only to switch to the user who owns your project folder.
USER root

EXPOSE 4096
VOLUME ["/workspace", "/home/bio/.local/share/opencode"]
ENTRYPOINT ["bioharness-entrypoint"]
CMD ["web"]
