# تشغيل تجاربك من GitHub إلى Colab بدون فتح دفتر Colab في كل مرة

## فكرة المشروع

تكتب البرنامج على الحاسوب، وتضعه في مجلد experiment، ثم ترفع التعديلات
إلى GitHub. يبدأ GitHub Actions جلسة Google Colab باستخدام أداة Google
الرسمية، يرفع لقطة من الكود الملتزم في Git، ويشغّل التجربة، ويستعيد النتائج
ويحاول إغلاق الجلسة. تستطيع رؤية تقدم البرنامج مباشرة في سجل Actions.

## الإعداد لأول مرة

1. فك ضغط الملف بالكامل مع المجلد المخفي .github.
2. أنشئ مستودعاً فارغاً باسم GitHub-Colab-Runner في GitHub. يُفضّل أن يكون
   خاصاً خلال مرحلة الإعداد.
3. افتح PowerShell داخل مجلد المشروع ونفّذ:

```powershell
git init -b main
git add .
git commit -m "Initialize GitHub-Colab-Runner"
git remote add origin https://github.com/yamenetoo/GitHub-Colab-Runner.git
git push -u origin main
```

4. ثبّت [Google Cloud CLI](https://cloud.google.com/sdk/docs/install).
5. من PowerShell نفّذ الأمر الرسمي للمصادقة:

```powershell
gcloud auth application-default login --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
```

سيفتح Google نافذة المصادقة لأول مرة. قد تحتاج إلى قبول شروط Colab
ومراجعة حالة الرصيد. هذا الإعداد لا يضمن GPU مجانياً، ولا يلغي شروط Google.

6. داخل المستودع، افتح Settings ثم Environments وأنشئ بيئة اسمها colab.
   قيّد نشرها بالفرع main، واحمِ هذا الفرع وصلاحيات تعديل workflow.
7. أنشئ داخل البيئة سراً باسم COLAB_ADC_JSON. استخدم محتوى ملف بيانات
   ADC المحلي دون عرضه أو رفعه كمصدر. الملف على Windows عادةً:

```text
%APPDATA%\gcloud\application_default_credentials.json
```

   على Linux وmacOS: ~/.config/gcloud/application_default_credentials.json.
   احتفظ بهذه البيانات سرية جداً لأنها قد تحتوي رمز تجديد طويل الأجل.
   يفضّل حساب بحث مخصص، ولا ترسل هذه البيانات في المحادثة أو عبر Git.
8. ضمن Settings → Secrets and variables → Actions → Variables
   أضف متغير المستودع COLAB_ENABLED وقيمته true بعد قبول احتمال استهلاك
   رصيد الحوسبة. بدون هذا المتغير لن يبدأ المشروع تشغيل Colab.
9. من Actions اختر Run research on Google Colab ثم Run workflow واختر
   cpu للتجربة الأولى، ثم T4 بعد نجاح الاتصال.

## التشغيل التلقائي بعد ذلك

كلما عدّلت تجربة أو ملف colab-runner.json على الفرع main، نفّذ:

```powershell
git add experiment colab-runner.json
git commit -m "Run the experiment"
git push
```

بعد وصول الـ push تستطيع إغلاق الحاسوب؛ التنفيذ يحدث على GitHub وColab.
لا يلزم إبقاء جهازك مشغلاً، لكن الجلسة قد تنتهي بسبب حدود الخدمة.

## تعديل الإعدادات

في colab-runner.json:

| المفتاح | الوظيفة |
|---|---|
| accelerator | cpu أو T4 أو L4 أو A100 أو H100 أو G4 |
| entrypoint | اسم ملف Python داخل experiment |
| arguments | قائمة المعاملات النصية |
| requirements | مسار requirements.txt داخل experiment، أو null |
| timeout_minutes | المدة القصوى للتثبيت والتجربة، من 1 إلى 240 دقيقة |

ضع ملفات ResNet أو U-Net أو محاكاة Monte Carlo داخل experiment.
يمكنك إضافة requirements.txt فيه وتحديده في الإعدادات. احفظ جميع
النتائج التي تريد إرجاعها إلى GitHub في مجلد يحدده GCR_OUTPUT_DIR.

```python
import os
from pathlib import Path
out = Path(os.environ.get("GCR_OUTPUT_DIR", "results"))
out.mkdir(parents=True, exist_ok=True)
```

ستجد النتائج عبر صفحة Actions ثم تشغيل التجربة ثم Artifacts.
الملفات المحفوظة تشمل سجل التدريب والنتائج ومعلومات GPU والالتزام Git
ووقت التنفيذ ونتيجة محاولة إغلاق الجلسة. مدة الاحتفاظ الافتراضية 14 يوماً.

## الحدود والاختبارات

- أجريت اختبارات محلية على منطق المشروع والحمولة البرمجية، وليس على حسابك.
- يلزم إعداد المصادقة مرة أولى وقد يلزم تجديدها لاحقاً.
- اختيار GPU يعتمد على استحقاق الحساب والتوفر والرصيد.
- لا توجد محاولة لتجاوز حدود Colab أو إبقاء الجلسة نشطة اصطناعياً.
- إذا انتهت الجلسة أو انقطعت الشبكة، قد لا تُسترجع النتائج وقد لا يتم تأكيد الإغلاق.
- إذا ظهر cleanup=unconfirmed، تحقق من جلسات Colab وأغلق الجلسة إن بقيت.
- أوقف التشغيل التلقائي بتغيير COLAB_ENABLED إلى false.
- استخدم GitHub Artifacts للنتائج الصغيرة؛ النماذج الكبيرة تحتاج إلى تخزين خارجي.
- ملفات بيانات ADC لا تدخل في أرشيف الكود، ما لم تقم أنت بوضعها خطأ داخل الملفات الملتزم بها.
- للحالات الإنتاجية عالية الحساسية استخدم Colab Enterprise مع هويات Cloud المدعومة.

رابط الأداة الرسمية: https://github.com/googlecolab/google-colab-cli
