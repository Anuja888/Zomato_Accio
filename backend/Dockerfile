FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y gcc libpq-dev && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Write startup script inline to avoid CRLF issues from Windows
RUN printf '#!/bin/sh\nset -e\necho "Running setup..."\npython setup_db.py\necho "Running seed..."\npython seed.py || echo "Seed skipped"\necho "Starting server..."\nexec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1\n' > /start.sh && chmod +x /start.sh

EXPOSE 8000

CMD ["/bin/sh", "/start.sh"]
