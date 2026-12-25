FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt requirements.lock.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip && python -m pip install --no-cache-dir -r requirements.txt -c requirements.lock.txt
COPY README.md .
COPY main.py .
COPY agents ./agents
COPY core ./core
COPY infra ./infra
COPY data ./data
ENTRYPOINT ["python", "main.py"]
CMD ["--case", "0", "--demo"]
