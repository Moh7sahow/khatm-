# تدقيق الرخص للاستخدام التجاري (17 نوفمبر 2026)

> هذا جرد تقني، ومو استشارة قانونية. قبل أي إطلاق تجاري، راجعوه مع مختص.

## ⚠️ يمنع الاستخدام التجاري حاليًا

| المكوّن | الرخصة | الأثر | الحل |
|---|---|---|---|
| **SuperPoint**: الكود `lightglue/superpoint.py` والأوزان | Magic Leap، **للبحث غير التجاري فقط** | ما يصلح لمنتج تجاري | التبديل إلى DISK (Apache-2.0) أو ALIKED (BSD-3) عبر `KHATM_FEATURES`، بعد ما نثبت الدقة على بيانات أكثر (انظر `02-extractor-benchmark.md`) |

## ✅ تم إصلاحه

| المكوّن | كان | صار |
|---|---|---|
| قراءة صور HEIC | `pillow-heif`: ملفاته الجاهزة **GPLv2** لأنها تضم x265 | `pi-heif`: **LGPLv3** (libheif وlibde265، قراءة فقط) |

## ✅ رخص مسموحة تجاريًا

| المكوّن | الرخصة |
|---|---|
| LightGlue: الكود وأوزان المطابقة | Apache-2.0 |
| ALIKED | BSD-3-Clause |
| DISK | Apache-2.0 |
| PyTorch | BSD-3 / Apache-2.0 (رخص مركّبة) |
| torchvision | BSD-3 |
| kornia | Apache-2.0 |
| OpenCV (`opencv-python-headless` 5.x) | Apache-2.0 |
| NumPy | BSD-3 (وغيرها، كلها متساهلة) |
| Pillow | MIT-CMU |
| pi-heif | BSD-3، والمكتبات المضمّنة LGPLv3 |
| FastAPI وStarlette وUvicorn وPydantic | MIT / BSD-3 |
| python-multipart | Apache-2.0 |
| qrcode | BSD |
| google-cloud-storage وgoogle-auth | Apache-2.0 |
| خط IBM Plex Sans Arabic (الواجهة) | SIL OFL 1.1 |
| خط Aref Ruqaa (الشعار، محوّل لأشكال) | SIL OFL 1.1 |

## أدوات البحث فقط (ما تنشر مع التطبيق)
`trimesh` وmanifold3d وmatplotlib وhuggingface_hub وgcp-storage-emulator: تُستخدم للتصميم والاختبار فقط، ولا تدخل صورة الخادم.
