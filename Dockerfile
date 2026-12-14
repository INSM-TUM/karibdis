FROM python:3.12-slim

WORKDIR /app/karibdis
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./src/karibdis ./src/karibdis
COPY ./karibdis.ipynb ./karibdis.ipynb

EXPOSE 8866
CMD ["voila", "karibdis.ipynb", "--no-browser", "--Voila.ip=0.0.0.0"]