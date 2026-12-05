#!/usr/bin/env bash
# Restart test: enroll a bisht, destroy the container, start a fresh one, and check the bisht
# is restored from Cloud Storage and still verifies. A local GCS emulator (gcp-storage-emulator, or
# fake-gcs-server in Docker) stands in for Google Cloud Storage: no Google account or billing.
#
# Usage: tests/persistence_test.sh <image> <photos_dir>
#   photos_dir must contain B01_P1_*.jpg (enrollment) and B01_P2_L1_Z2.jpg, B03_P1_L1_Z2.jpg (checks).
set -euo pipefail
IMAGE=${1:?image}; PHOTOS=${2:?photos dir}
PORT=8081; GCS=4443; URL=http://127.0.0.1:$PORT
EMU_PID=""
cleanup() { docker rm -f khatm-gcs khatm-app >/dev/null 2>&1 || true; [ -n "$EMU_PID" ] && kill $EMU_PID 2>/dev/null || true; }
trap cleanup EXIT
cleanup

# GCS emulator: the Python gcp-storage-emulator if installed, otherwise fake-gcs-server in Docker.
if command -v gcp-storage-emulator >/dev/null; then
  gcp-storage-emulator start --host 127.0.0.1 --port $GCS --in-memory >/tmp/khatm-gcs-emulator.log 2>&1 &
  EMU_PID=$!
else
  docker run -d --name khatm-gcs --network host fsouza/fake-gcs-server \
    -scheme http -port $GCS -public-host 127.0.0.1:$GCS >/dev/null
fi
for _ in $(seq 1 30); do curl -s -o /dev/null http://127.0.0.1:$GCS && break; sleep 1; done

start_app() {
  docker run -d --name khatm-app --network host -e PORT=$PORT \
    -e KHATM_GCS_BUCKET=auto -e STORAGE_EMULATOR_HOST=http://127.0.0.1:$GCS \
    -e GOOGLE_CLOUD_PROJECT=khatm-test -e KHATM_ADMIN_PIN=1234 "$IMAGE" >/dev/null
  for _ in $(seq 1 120); do curl -sf $URL/api/health >/dev/null && return; sleep 1; done
  docker logs khatm-app | tail -20; exit 1
}
verify() {  # verify <token> <photo> -> "result inliers"
  curl -sf -X POST $URL/api/verify/$1 -F photo=@"$2" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d['result'],d['inliers'])"
}

echo "== first container"
start_app
echo "health: $(curl -s $URL/api/health)"
args=(); for f in "$PHOTOS"/B01_P1_*.jpg; do args+=(-F "photos=@$f"); done
TOKEN=$(curl -sf -X POST $URL/api/enroll -H "X-Admin-Pin: 1234" -F artisan_name="اختبار" "${args[@]}" \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
echo "enrolled token=$TOKEN"
A1=$(verify "$TOKEN" "$PHOTOS/B01_P2_L1_Z2.jpg"); echo "genuine (iPad): $A1"
B1=$(verify "$TOKEN" "$PHOTOS/B03_P1_L1_Z2.jpg"); echo "other zone:     $B1"
sleep 3   # let background uploads finish
code=$(curl -s -o /dev/null -w "%{http_code}" $URL/api/bishts); echo "admin without pin -> $code (expect 401)"

echo "== destroy container, start a fresh one"
docker rm -f khatm-app >/dev/null
start_app
health=$(curl -s $URL/api/health); echo "health: $health"
A2=$(verify "$TOKEN" "$PHOTOS/B01_P2_L1_Z2.jpg"); echo "genuine (iPad): $A2"
B2=$(verify "$TOKEN" "$PHOTOS/B03_P1_L1_Z2.jpg"); echo "other zone:     $B2"
curl -sf $URL/api/bisht/$TOKEN >/dev/null && echo "certificate page data: ok"
chain=$(curl -s $URL/api/audit -H "X-Admin-Pin: 1234" | python3 -c "import sys,json;print(json.load(sys.stdin)['chain'])")
echo "audit chain: $chain"

python3 - "$health" "$A1" "$A2" "$B2" <<'PY'
import json, sys
h = json.loads(sys.argv[1]); a1, a2, b2 = sys.argv[2:]
assert h["storage"]["backend"] == "gcs" and h["storage"]["ok"], h
assert h["bishts"] == 1 and h["storage"]["restored"] > 0, h
assert a1 == a2 and a1.startswith("match"), (a1, a2)
assert not b2.startswith("match"), b2
print("PASS: bisht survived the restart and verifies identically")
PY
