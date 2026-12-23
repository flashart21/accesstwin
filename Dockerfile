# Plan B for hosting (Railway, Fly.io, Google Cloud Run, Azure): docker build -t accesstwin . && docker run -p 8501:8501 accesstwin
# The Claude key is given at run time, never written into the image: -e ANTHROPIC_API_KEY=...
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*
COPY . .

ENV ACCESSTWIN_HOSTED=1 PORT=8501 PYTHONUNBUFFERED=1
EXPOSE 8501
CMD python -m streamlit run app.py --server.port=${PORT} --server.address=0.0.0.0 --server.headless=true
