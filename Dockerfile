FROM python:3.11-slim
WORKDIR /app
COPY . .
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 22980
CMD ["python3", "-m", "pixrelay", "--db", "/var/relay/dispatch.json", "--host", "0.0.0.0", "serve"]
