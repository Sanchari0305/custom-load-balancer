FROM python:3.12-slim

WORKDIR /app

COPY . /app

EXPOSE 8000 8080 8090 9001 9002 9003 9004 9005

CMD ["python", "demo_platform.py"]
