FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 TIKTOKEN_CACHE_DIR=/opt/tiktoken

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    # Bake in the tokenizer so the job does not download it on every run.
    && python -c "import tiktoken; tiktoken.get_encoding('cl100k_base')"

COPY main.py .
COPY src ./src

RUN useradd --create-home app && chown app /app
USER app

CMD ["python", "main.py"]
