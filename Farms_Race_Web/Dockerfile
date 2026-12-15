FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app
COPY requirements-online.txt .
RUN pip install --no-cache-dir -r requirements-online.txt
COPY engine.py game_checkpoint.py checkpoint_store.py cloud_server.py server.py remote_host.py networking.py ./
COPY web/ ./web/
RUN useradd --system --uid 10001 farms
USER farms
EXPOSE 8080
CMD ["python", "cloud_server.py"]
