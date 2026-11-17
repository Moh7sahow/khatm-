# نشر خَتْم على Google Cloud Run

> **ملاحظة (17 نوفمبر 2026):** Google Cloud يشترط على عناوين الفوترة السعودية التعاقد عبر الوكيل CNTXT، فاعتمدنا **Modal** للنشر (`deploy/modal_app.py`). هذا الدليل باقٍ للرجوع إليه.

النظام كامل جاهز في الـ repo (`Dockerfile` في الجذر)، ومختبر: بنينا نفس الصورة وشغلناها، ونجح اختبار إعادة التشغيل (`tests/persistence_test.sh`): البشت الموثّق رجع بعد حذف الحاوية وتحقق بنفس النتيجة. هذي الخطوات اللي تحتاج حسابك على Google.

## الإعدادات المضبوطة لتقليل الفوترة

| البند | القيمة | السبب |
|---|---|---|
| المنطقة | `us-central1` | الطبقة المجانية لـ Cloud Run وCloud Storage |
| أقل عدد نسخ | **0** | ما يشتغل شي ولا يُحسب إذا ما فيه استخدام |
| أكثر عدد نسخ | **1** | يمنع أي تضاعف في التكلفة، ويضمن قاعدة بيانات وحدة |
| المعالج / الذاكرة | 2 vCPU / 4 GiB | أقل حد يشغّل المطابقة بسرعة معقولة |
| الفوترة | حسب الطلبات (CPU وقت الطلب فقط) | الطبقة المجانية تغطيها |
| تعزيز بدء التشغيل | **مطفي** | يضيف تكلفة بدون حاجة |
| الطلبات المتزامنة | 4 | المطابقة ثقيلة |
| مهلة الطلب | 120 ثانية | |
| التخزين الدائم | حاوية Cloud Storage في `us-central1` | 5 GB مجانية؛ تنشأ تلقائيًا |

**تقدير الاستخدام:** كل تحقق ≈ 8 ثواني × 2 vCPU. الطبقة المجانية الشهرية (180,000 vCPU-ثانية و360,000 GiB-ثانية) تغطي آلاف عمليات التحقق.

**الشي الوحيد اللي ممكن يكلّف قروش:** صورة النظام بعد الضغط **0.50 GB** (قسناها ببناء تجريبي)، والمجاني في Artifact Registry ‏0.5 GB. يعني إذا تراكمت النسخ القديمة، تبدأ تكلفة بسيطة (حوالي 0.10 دولار لكل GB إضافي بالشهر). الخطوة 6 تخلي نسخة وحدة بس.

## الخطوات

### 1. المشروع والفوترة
1. افتح **console.cloud.google.com** وسجّل بحساب Google.
2. أنشئ مشروعًا جديدًا اسمه `khatm`.
3. Google يطلب ربط **حساب فوترة** (بطاقة) حتى للطبقة المجانية. الحسابات الجديدة تاخذ رصيدًا تجريبيًا مجانيًا.

### 2. تنبيه الميزانية (أمان)
**Billing > Budgets & alerts > Create budget**: المبلغ **1 USD**، والتنبيهات عند 50% و90% و100%.
> التنبيه يرسل إيميل، لكنه ما يوقف الخدمة تلقائيًا.

### 3. إنشاء الخدمة
1. افتح **Cloud Run > Deploy container > Service**.
2. اختر **Continuously deploy from a repository** ثم **Set up with Cloud Build**.
3. اربط GitHub، واختر الـ repo `Moh7sahow/khatm-`.
4. الفرع: `^app/system$` · نوع البناء: **Dockerfile** · المسار: `/Dockerfile`.
5. **Service name:** `khatm` · **Region:** `us-central1`.
6. **Authentication:** Allow unauthenticated invocations، عشان يفتح من أي جوال.
7. **Billing:** Request-based.
8. **Service scaling / Auto scaling:** Minimum `0` · Maximum `1`.

### 4. إعدادات الحاوية (Container(s), Volumes, Networking, Security)
- **Resources:** Memory `4 GiB` · CPU `2`.
- **Startup CPU boost:** مطفي.
- **Request timeout:** `120` · **Maximum concurrent requests:** `4`.
- **Variables & Secrets > Environment variables:**
  - `KHATM_GCS_BUCKET` = `auto`
  - `KHATM_ADMIN_PIN` = رمز من اختيارك (6 أرقام) لحماية لوحة التوثيق

اضغط **Create**. أول بناء ياخذ 10 – 15 دقيقة.

### 5. الرابط
بعد ما يخلص، يطلع رابط مثل `https://khatm-xxxxxxxx-uc.a.run.app`:
- **لوحة التوثيق:** `الرابط/admin`
- **فحص الحالة:** `الرابط/api/health`. لازم يطلع `"backend": "gcs"` و`"ok": true`، وهذا يعني إن التخزين الدائم شغّال.

### 6. منع تراكم النسخ القديمة
**Artifact Registry > cloud-run-source-deploy > Edit > Cleanup policies**:
- **Keep most recent versions:** `1`
- اختر **Delete artifacts**.

## إذا `/api/health` أظهر خطأ في التخزين
الخدمة تحتاج صلاحية إنشاء حاوية Cloud Storage. الحل:
**Cloud Storage > Buckets > Create**: الاسم `PROJECT_ID-khatm-data` (بدّل PROJECT_ID برقم مشروعك)، Region `us-central1`، Storage class `Standard`. بعدها أعد تشغيل الخدمة (**Edit & deploy new revision**).
