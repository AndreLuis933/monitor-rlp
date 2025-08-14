FROM python:3-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential pkg-config libjpeg-dev zlib1g-dev libpng-dev libwebp-dev libtiff-dev libopenblas-dev libavcodec-dev libavformat-dev libswscale-dev libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN pip install uv

COPY pyproject.toml /app/pyproject.toml
COPY uv.lock /app/uv.lock

RUN uv sync --locked

COPY ./src ./src
COPY ./pesso_ibov ./pesso_ibov

EXPOSE 8080

CMD ["uv","run","streamlit","run", "src/main.py", "--server.port=8080", "--server.address=0.0.0.0"]