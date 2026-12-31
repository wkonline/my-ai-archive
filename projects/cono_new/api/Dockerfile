# 基础镜像可通过 --build-arg BASE_IMAGE=... 覆盖（sync.sh 用环境变量 BASE_IMAGE 透传）；
# 某个镜像源拉不动时换一个即可，不用改代码。
ARG BASE_IMAGE=docker.1ms.run/library/python:3.12-slim
FROM ${BASE_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DEBIAN_FRONTEND=noninteractive
# NAS 直连 deb.debian.org 很慢且会超时，统一换阿里云镜像；同时增加重试。
RUN find /etc/apt -maxdepth 2 -type f \( -name '*.list' -o -name '*.sources' \) \
      -exec sed -i -e 's|deb.debian.org|mirrors.aliyun.com|g' \
        -e 's|security.debian.org|mirrors.aliyun.com|g' {} + \
    && printf 'Acquire::Retries "5";\nAcquire::http::Timeout "60";\nAcquire::https::Timeout "60";\n' \
      > /etc/apt/apt.conf.d/99-network \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
      gcc default-libmysqlclient-dev pkg-config default-mysql-client \
      libreoffice-calc libreoffice-writer fonts-noto-cjk fonts-arphic-uming \
    && rm -rf /var/lib/apt/lists/*
COPY fonts/99-simsun.conf /etc/fonts/conf.d/99-simsun.conf
COPY fonts/ /usr/share/fonts/truetype/simsun/
RUN fc-cache -f
WORKDIR /app
COPY requirements.txt .
ARG PIP_INDEX_URL=https://pypi.mirrors.ustc.edu.cn/simple/
RUN pip install --no-cache-dir --retries 5 --timeout 120 --index-url "$PIP_INDEX_URL" -r requirements.txt
COPY . .
EXPOSE 8002
CMD ["gunicorn", "cono_api.wsgi:application", "--bind", "0.0.0.0:8002", "--workers", "2", "--timeout", "600"]
