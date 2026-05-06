FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN for i in 1 2 3 4 5; do pip install --no-cache-dir --index-url http://pypi.org/simple/ --trusted-host pypi.org -r requirements.txt && break || (if [ $i -eq 5 ]; then exit 1; fi; sleep 5); done

COPY . .

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
