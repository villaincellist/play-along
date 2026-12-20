FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils libgl1 libglib2.0-0 \
 && (apt-get install -y --no-install-recommends musescore3 || echo "no musescore3: .mscz files are read in the app") && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt homr==1.0.0 onnxruntime
# download homr's model files at build time, not on the first request, and check that every one opens
# (a cut-off download makes every page fail with "no reader could find music on this page")
COPY check_models.py .
RUN homr --init && python check_models.py
COPY *.py ./
ENV HOMR_PYTHON=python OMR_THREADS=4
EXPOSE 8077
CMD ["sh", "-c", "uvicorn service:app --host 0.0.0.0 --port ${PORT:-8077}"]
