FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir Pillow==11.* 
COPY accent_imagegen.py .
COPY fonts/ fonts/
EXPOSE 8787
CMD ["python", "accent_imagegen.py", "serve", "--port", "8787"]
