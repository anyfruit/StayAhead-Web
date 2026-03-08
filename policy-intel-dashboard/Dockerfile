FROM python:3.11-slim

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libffi-dev && \
    rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码（不含 data/）
COPY auth.py db.py server.py notifier.py tags.py scraper.py sources.yaml ./
COPY static/ ./static/

# 数据目录（挂载 volume 到这里）
RUN mkdir -p /data

# 启动
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
