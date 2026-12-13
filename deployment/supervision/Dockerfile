FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.115.0 uvicorn==0.30.6 pymongo==4.8.0 httpx==0.27.2 PyJWT==2.10.1
COPY --chmod=0644 main.py index.html style.css app.js demo.html demo.css demo.js /app/
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8095","--no-access-log"]
