# Pager BBS server image. Pure-Python; asyncssh added for the SSH listener.
FROM python:3.12-slim

WORKDIR /app

# SSH transport dependency (telnet needs nothing beyond stdlib).
RUN pip install --no-cache-dir "asyncssh>=2.14" tzdata

COPY pagerbbs ./pagerbbs

# Run unprivileged; persist data + host key on a volume.
RUN useradd -r -u 1000 bbs && mkdir -p /data && chown bbs /data
USER bbs

ENV PYTHONUNBUFFERED=1 \
    PAGERBBS_BBS_DATA_DIR=/data \
    PAGERBBS_SSH_HOST_KEY=/data/ssh_host_key

EXPOSE 2323 2222
VOLUME ["/data"]

CMD ["python", "-m", "pagerbbs"]
