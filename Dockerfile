# ShelfReach app image: runs the pipeline, then serves the Streamlit reports.
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501
# Load the data into Postgres (DATABASE_URL from compose), then start the dashboard.
CMD ["sh", "-c", "python -m shelfreach.pipeline && streamlit run app/streamlit_app.py --server.port 8501 --server.address 0.0.0.0"]
