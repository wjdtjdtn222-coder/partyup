FROM python:3.14-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
CMD ["sh","-c","if [ -s instance/party.db ]; then flask --app app migrate; else flask --app app init-db; fi && exec gunicorn -b 0.0.0.0:8000 'app:create_app()'"]
