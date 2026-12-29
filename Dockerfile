FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git openssh-client tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 iptv

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

COPY container/known_hosts /etc/iptv/known_hosts
COPY scripts/container_bootstrap.sh /usr/local/bin/iptv-bootstrap

ENV PYTHON=python3 \
    PYTHONUNBUFFERED=1 \
    REPO_URL=ssh://git@ssh.github.com:443/fparrav/mi-iptv.git \
    GIT_SSH_COMMAND="ssh -i /run/secrets/iptv_deploy_key -o IdentitiesOnly=yes -o UserKnownHostsFile=/etc/iptv/known_hosts -o StrictHostKeyChecking=yes -o ConnectTimeout=20"

USER iptv
ENTRYPOINT ["bash", "/usr/local/bin/iptv-bootstrap"]
