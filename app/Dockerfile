FROM python:3.12-slim

ARG UID=1000
ARG GID=1000

ENV PYTHONUNBUFFERED=1 \
    HF_HOME=/models \
    NOTES_DIR=/data/notes \
    CONFIG_DIR=/data/config

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Usuário comum: os TXT em ./notes ficam com o seu usuário como dono.
RUN groupadd -g "${GID}" app && useradd -u "${UID}" -g app -M -s /usr/sbin/nologin app \
    && mkdir -p /models /data/notes /data/config && chown app:app /models /data/notes /data/config

COPY *.py .
COPY static ./static

USER app
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
