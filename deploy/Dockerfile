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
COPY config.yaml ./config.yaml

# 创建数据目录
RUN mkdir -p /app/data

# 默认对外端口：8300（前端静态资源 + API），8301（后端 API）
EXPOSE 8300 8301

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8301"]
