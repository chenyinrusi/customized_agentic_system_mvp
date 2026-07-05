FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY src/ src/
ENV HOST=0.0.0.0 PORT=8020
EXPOSE 8020
CMD python -m uvicorn backend.main:app --host $HOST --port $PORT
