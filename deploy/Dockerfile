# ============ Stage 1: 构建前端 ============
FROM node:18-alpine AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install --silent
COPY frontend/ .
RUN npm run build

# ============ Stage 2: 后端运行 ============
FROM python:3.11-slim AS production

WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install "hermes-agent==0.19.0" --no-deps --index-url https://mirrors.aliyun.com/pypi/simple/

COPY backend/ .
COPY --from=frontend-builder /app/frontend/dist ./frontend-dist
# config.py 的 PROJECT_ROOT = config.py 所在目录的上一级，容器内即 /app
# 因此配置文件必须放在 /app/config.yaml（不是 /app/backend/config.yaml）
COPY config.yaml /app/config.yaml

# 数据目录：SQLite、上传文件、知识库均落在此处，运行时用 volume 挂载持久化
RUN mkdir -p /app/data

# 默认对外端口：8300（前端静态资源 + API），8301（后端 API）
EXPOSE 8300 8301

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8301"]
