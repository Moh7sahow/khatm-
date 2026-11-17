FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends git libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

COPY requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

USER user
ENV HOME=/home/user \
    KHATM_DATA=/home/user/data \
    TORCH_HOME=/home/user/.cache/torch
# Download the SuperPoint and LightGlue weights at build time, not on the first request.
RUN python -c "from lightglue import SuperPoint, LightGlue; SuperPoint(max_num_keypoints=2048); LightGlue(features='superpoint')"

COPY --chown=user . .
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
