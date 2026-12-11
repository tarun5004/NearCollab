FROM python:3.12-slim-bookworm AS app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/nearcollab
COPY requirements.txt requirements-azure.txt ./
RUN pip install --no-cache-dir -r requirements-azure.txt \
    && useradd --create-home --uid 10001 nearcollab
COPY app/ app/
COPY migrations/ migrations/
USER nearcollab

FROM app AS worker
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
USER nearcollab
CMD ["python", "-m", "app.features.feed.video_worker"]

FROM app AS web
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
