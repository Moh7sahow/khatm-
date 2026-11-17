# Khatm on Google Cloud Run. Build context: repository root.
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends git libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv

# CPU-only PyTorch keeps the image small. Override only for local test builds.
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
COPY deploy/cloudrun/requirements.txt .
RUN pip install --no-cache-dir torch --index-url ${TORCH_INDEX} \
    && pip install --no-cache-dir -r requirements.txt

ENV KHATM_DATA=/tmp/khatm \
    TORCH_HOME=/srv/.torch \
    PYTHONUNBUFFERED=1
# Bake the SuperPoint and LightGlue weights into the image (no download at cold start).
RUN python -c "from lightglue import SuperPoint, LightGlue; SuperPoint(max_num_keypoints=2048); LightGlue(features='superpoint')"

COPY engine/matcher.py engine/matcher.py
COPY app app
# Cloud Run sends the port in $PORT and terminates HTTPS in front of the container.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips="*"
