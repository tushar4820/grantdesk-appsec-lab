FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/grantdesk
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 labuser && mkdir data && chown labuser data
COPY app/ app/
COPY run.py .
USER labuser
EXPOSE 8000
CMD ["python", "run.py", "--container"]
