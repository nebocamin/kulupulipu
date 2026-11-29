FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY kulupulipu.py ./
COPY kserver ./kserver
COPY docker/entrypoint.py ./docker/

# server.cfg, nodes (identities!), counters, logs and the Reticulum config live here
VOLUME /data
EXPOSE 8485
ENV PYTHONUNBUFFERED=1

ENTRYPOINT ["python", "/app/docker/entrypoint.py"]
