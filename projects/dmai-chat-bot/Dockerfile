FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Ho_Chi_Minh \
    VPS_STATEFUL=1 \
    DMAI_DATA_DIR=/data \
    PORT=8090

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends tzdata ca-certificates openvpn iproute2 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY api /app/api
COPY bot_core.py business_reply.py group_memory.py ops_metrics.py realtime_metrics.py server.py /app/

RUN mkdir -p /data

EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=6s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8090/api/webhook', timeout=4); assert r.status==200"

CMD ["python", "/app/server.py"]
