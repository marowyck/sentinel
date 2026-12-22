# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-bookworm AS tools
ARG GITLEAKS_VERSION=8.30.1
ARG OSV_VERSION=2.8.1
ADD https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz /tmp/
ADD https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_checksums.txt /tmp/
ADD https://github.com/google/osv-scanner/releases/download/v${OSV_VERSION}/osv-scanner_linux_amd64 /tmp/
ADD https://github.com/google/osv-scanner/releases/download/v${OSV_VERSION}/osv-scanner_SHA256SUMS /tmp/
RUN cd /tmp \
 && grep "linux_x64.tar.gz" gitleaks_*_checksums.txt | sha256sum -c - \
 && grep "osv-scanner_linux_amd64$" osv-scanner_SHA256SUMS | sha256sum -c - \
 && tar -xzf gitleaks_*_linux_x64.tar.gz -C /usr/local/bin gitleaks \
 && install -m 0755 osv-scanner_linux_amd64 /usr/local/bin/osv-scanner
RUN python -m venv /opt/semgrep && /opt/semgrep/bin/pip install --no-cache-dir semgrep==1.190.0

FROM python:3.12-slim-bookworm AS runtime
RUN apt-get update \
 && apt-get install -y --no-install-recommends git libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home sentinel \
 && install -d -o sentinel -g sentinel /data
COPY --from=tools /usr/local/bin/gitleaks /usr/local/bin/osv-scanner /usr/local/bin/
COPY --from=tools /opt/semgrep /opt/semgrep
ENV PATH=/opt/semgrep/bin-link:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN mkdir /opt/semgrep/bin-link && for name in semgrep pysemgrep; do ln -s /opt/semgrep/bin/$name /opt/semgrep/bin-link/$name; done
WORKDIR /app
COPY apps/api/requirements.txt /app/apps/api/requirements.txt
RUN pip install --no-cache-dir -r apps/api/requirements.txt
COPY packages/engine /app/packages/engine
COPY apps/api /app/apps/api
RUN pip install --no-cache-dir --no-deps -e packages/engine -e apps/api
WORKDIR /app/apps/api
USER sentinel
CMD ["uvicorn", "sentinel_api.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS test
USER root
RUN pip install --no-cache-dir pytest==9.2.0 pytest-xdist==3.9.0
USER sentinel
