FROM python:3-alpine

WORKDIR /app

RUN pip install uv

COPY pyproject.toml /app/pyproject.toml
COPY uv.lock /app/uv.lock

RUN uv sync --locked

COPY ./src ./src
COPY ./pesso_ibov ./pesso_ibov

EXPOSE 8080

CMD ["uv","run","streamlit","run", "src/main.py", "--server.port=8080", "--server.address=0.0.0.0"]