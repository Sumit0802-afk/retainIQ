FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt constraints.txt ./
# pip is needed only here, and brings packages with known vulnerabilities.
RUN pip install --no-cache-dir -r requirements.txt -c constraints.txt && pip uninstall -q -y pip --root-user-action=ignore
COPY . .
RUN useradd --uid 10001 api
USER api
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"]
# Updates the database's tables, then starts the API.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
