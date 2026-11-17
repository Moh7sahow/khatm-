# Khatm on Google Cloud Run. Build context: repository root.
FROM python:3.11-slim

WORKDIR /srv

# CPU-only PyTorch keeps the image small. Override only for local test builds.
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir torch torchvision --index-url ${TORCH_INDEX}
COPY deploy/cloudrun/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# --no-deps: LightGlue's own requirements pull the desktop opencv-python build, which needs
# X11 libraries; its real runtime dependencies (torch, torchvision, kornia, numpy, opencv) are above.
ARG LIGHTGLUE_URL=https://github.com/cvg/LightGlue/archive/refs/heads/main.zip
RUN pip install --no-cache-dir --no-deps "lightglue @ ${LIGHTGLUE_URL}"

ENV KHATM_DATA=/tmp/khatm \
    TORCH_HOME=/srv/.torch \
    PYTHONUNBUFFERED=1
# Bake the SuperPoint and LightGlue weights into the image (no download at cold start).
RUN python -c "from lightglue import SuperPoint, LightGlue; SuperPoint(max_num_keypoints=2048); LightGlue(features='superpoint')"

COPY engine/matcher.py engine/matcher.py
COPY app app
# Cloud Run sends the port in $PORT and terminates HTTPS in front of the container.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips="*"
