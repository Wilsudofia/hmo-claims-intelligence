FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt requirements-api.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-api.txt

COPY src/ src/
COPY app/ app/

# bake data, model and review queue into the image
RUN python src/setup_data.py

EXPOSE 8501 8000

# dashboard by default; for the API:
#   docker run -p 8000:8000 hmo-claims uvicorn api:app --app-dir app --host 0.0.0.0 --port 8000
CMD ["streamlit", "run", "app/dashboard.py", "--server.port=8501", "--server.address=0.0.0.0"]
