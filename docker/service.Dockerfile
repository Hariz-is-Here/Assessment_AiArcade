FROM python:3.12-slim
ARG SERVICE
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SERVICE_NAME=${SERVICE} SERVICE_HOST=0.0.0.0 \
    ARCADE_DATA_DIR=/app/data LOG_DIR=/app/logs CREWAI_STORAGE_DIR=/tmp/crewai HOME=/tmp
RUN useradd --create-home --uid 10001 arcade
WORKDIR /app
COPY ${SERVICE}/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY shared /app/shared
COPY harness /app/harness
COPY ${SERVICE} /app/${SERVICE}
COPY docker/entrypoint.sh /app/entrypoint.sh
RUN rm -rf /app/${SERVICE}/tests /app/${SERVICE}/.venv && mkdir -p /app/data /app/logs \
    && chown -R arcade:arcade /app/data /app/logs && chmod 0555 /app/entrypoint.sh
USER arcade
WORKDIR /app/${SERVICE}
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "main.py"]
