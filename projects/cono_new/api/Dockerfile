# 基础镜像可通过 --build-arg BASE_IMAGE=... 覆盖（sync.sh 用环境变量 BASE_IMAGE 透传）；
# 某个镜像源拉不动时换一个即可，不用改代码。
ARG BASE_IMAGE=docker.1ms.run/library/python:3.11-slim
FROM ${BASE_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc default-libmysqlclient-dev pkg-config default-mysql-client \
    libreoffice-calc fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --retries 5 --timeout 120 --index-url https://mirrors.aliyun.com/pypi/simple/ -r requirements.txt
COPY . .
EXPOSE 8002
CMD ["gunicorn", "cono_api.wsgi:application", "--bind", "0.0.0.0:8002", "--workers", "2", "--timeout", "600"]
