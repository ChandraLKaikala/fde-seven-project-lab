FROM python:3.12-slim
ARG MODULE
WORKDIR /app
COPY ${MODULE}/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY ${MODULE}/ /app/
RUN mkdir /data
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
