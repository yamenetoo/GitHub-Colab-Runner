# GitHub-Colab-Runner — الدليل العربي الكامل للتشغيل

[English README](../README.md) · [دليل الأمان](SECURITY.md) · [GitHub Actions](https://github.com/yamenetoo/GitHub-Colab-Runner/actions)

**الهدف:** تكتب كود البحث على حاسوبك الشخصي بنظام Windows، ثم ترفعه إلى GitHub،
ويتولى GitHub Actions طلب جلسة Colab وتشغيل البرنامج واسترجاع النتائج ومحاولة
إغلاق الجلسة. لا تحتاج إلى فتح دفتر Colab في كل مرة، ولا إلى تثبيت CUDA على حاسوبك.

> الإصدار 1.0.0: نجحت الاختبارات المحلية لمنطق التحكم وحمولة التنفيذ على CPU.
> لا تزال المصادقة الفعلية وتخصيص موارد Colab بحاجة إلى اختبار باستخدام حسابك.
> لا يحتوي المستودع على بيانات اعتماد، ولا يضمن توفر GPU مجاناً أو مدة تشغيل غير محدودة.

## 1. بنية النظام

~~~mermaid
flowchart TD
    A["الحاسوب الشخصي<br/>VS Code وPowerShell"] --> B["رفع الالتزام إلى GitHub"]
    B --> C["GitHub Actions"]
    C --> D["التحقق من الإعدادات والاختبارات"]
    D --> E["Google Colab CLI"]
    E --> F["طلب CPU أو GPU"]
    F --> G["رفع الكود الملتزم في Git"]
    G --> H["تثبيت المكتبات وتشغيل Python"]
    H --> I["تجميع النتائج والسجلات"]
    I --> J["إرجاع GitHub Artifacts"]
    I --> K["محاولة إغلاق الجلسة"]
~~~

## 2. البرامج والحسابات المطلوبة

| المتطلب | أين؟ | هل هو إلزامي؟ |
|---|---|---|
| Git | حاسوبك | نعم لتطوير المشروع ورفع الكود |
| حساب GitHub | الإنترنت | نعم |
| حساب Google مؤهل لاستخدام Colab | الإنترنت | نعم |
| Google Cloud CLI | حاسوبك | نعم لإعداد المصادقة ADC |
| GitHub CLI (gh) | حاسوبك | اختياري، لكنه يجعل جميع الخطوات من PowerShell |
| Python 3.12 | حاسوبك | اختياري للاختبار المحلي |
| GPU وCUDA | حاسوبك | لا، يستخدم التنفيذ السحابي موارد Colab |
| Google Colab CLI | GitHub Actions | يثبته النظام تلقائياً |

## 3. تثبيت الأدوات لأول مرة على Windows

نزّل البرامج من المصادر الرسمية:

- [Git for Windows](https://git-scm.com/download/win)
- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- [GitHub CLI](https://cli.github.com/) — اختياري
- [Python](https://www.python.org/downloads/) — اختياري للتحقق المحلي
- [VS Code](https://code.visualstudio.com/) — محرر اختياري

إذا لم يكن winget متوفراً في Windows، استخدم المثبت الرسمي لكل برنامج.
أغلق PowerShell وافتحه بعد التثبيت، ثم نفّذ:

~~~powershell
git --version
gcloud --version
gh --version
~~~

إذا ظهر خطأ "not recognized"، تحقق من التثبيت ومسار PATH. لا تعطّل
إعدادات الأمان في Windows. إذا لم تثبّت gh، يمكنك استخدام واجهة GitHub
لإعداد الأسرار وتشغيل التجارب بدلاً منه.

## 4. تنزيل المشروع الموجود على GitHub

المستودع موجود بالفعل، لذلك لا تحتاج إلى إنشائه أو رفع ملفاته من جديد.

~~~powershell
cd $HOME
git clone https://github.com/yamenetoo/GitHub-Colab-Runner.git
cd GitHub-Colab-Runner
git remote -v
git status
Get-ChildItem .github/workflows
~~~

للمشاريع الأخرى استخدم مستودعاً خاصاً بك أو نسخة Fork مناسبة واستبدل
عنوان المستودع في الأوامر. كل مستودع يحتاج إعداد الأسرار والمتغيرات الخاصة به.
في حال بدأت من ZIP ومستودع فارغ جديد فقط، يمكنك فك الضغط ثم git init -b main
وإضافة الملفات وتنفيذ commit وضبط عنوان origin ورفع الكود.

إذا أردت استخدام gh، سجّل الدخول إلى GitHub:

~~~powershell
gh auth login --hostname github.com --web --git-protocol https
gh auth status
gh auth setup-git
~~~

## 5. ربط حساب Google Colab لأول مرة

هذه أهم خطوة. يلزم منك تسجيل الدخول إلى Google والموافقة على الصلاحيات المطلوبة.
بعد تسجيل الدخول لا يلزم فتح دفتر Colab عند كل تشغيل، لكن قد يلزم تجديد المصادقة
إذا ألغيت الرمز أو انتهت صلاحيته. وقد تحتاج إلى قبول شروط Colab واتاحة الرصيد.

نفّذ السطر التالي كاملاً في PowerShell:

~~~powershell
gcloud auth application-default login --scopes=openid,https://www.googleapis.com/auth/cloud-platform,https://www.googleapis.com/auth/userinfo.email,https://www.googleapis.com/auth/colaboratory
~~~

تعرّض نافذة Google الحسابات والصلاحيات. اختر حساب البحث الخاص بك وراجع
الصلاحيات قبل الموافقة. يطلب الأمر النطاقات الموثقة لأداة Colab CLI.
إذا رفضت Google الصلاحيات أو كانت سياسة مؤسستك تمنعها، لا تتجاوز هذه القيود.

ينشئ الأمر ملف ADC عادةً في المسار:

~~~text
%APPDATA%\gcloud\application_default_credentials.json
~~~

تحقق فقط من وجود الملف دون عرضه:

~~~powershell
$adc = Join-Path $env:APPDATA 'gcloud\application_default_credentials.json'
Test-Path -LiteralPath $adc
~~~

النتيجة المتوقعة True. على Linux وmacOS يكون المسار الافتراضي
~/.config/gcloud/application_default_credentials.json، وقد يختلف إذا استخدمت
مجلد إعدادات Cloud SDK خاصاً.

**تحذير أمني:** ملف ADC قد يحتوي رمز OAuth للتجديد طويل الأجل وصلاحيات تشمل
cloud-platform. لا تضعه داخل المشروع، ولا ترسله عبر المحادثة أو البريد أو
تطبعه في السجلات. يفضل حساب Google مخصص للبحث ومستودع خاص للنتائج غير المنشورة.
من يمتلك صلاحية تعديل كود الـworkflow الذي يستخدم السر قد يتمكن من الوصول إليه.
للأعمال الإنتاجية الحساسة يفضّل Colab Enterprise مع هويات Cloud المدعومة.

- [وثائق ADC في Google Cloud](https://docs.cloud.google.com/docs/authentication/application-default-credentials)
- [وثائق المصادقة لأداة Colab CLI الرسمية](https://github.com/googlecolab/google-colab-cli/blob/main/skills/colab-operator/SKILL.md)

## 6. إعداد GitHub Secrets وVariables

في [Settings → Environments](https://github.com/yamenetoo/GitHub-Colab-Runner/settings/environments):

1. اضغط New environment وسَمِّ البيئة colab بالضبط.
2. قيّد فروع التشغيل بالفرع main، واحمِ صلاحية تعديل هذا الفرع والكود المسؤول
   عن التشغيل. يمكن إضافة Required reviewers، لكن ذلك يتطلب الموافقة على كل تجربة.
3. ضمن Environment secrets أنشئ سراً اسمه COLAB_ADC_JSON.
4. لا تعرض قيمة JSON. استخدم أحد الخيارين: الإدخال مباشرة في نموذج GitHub
   الآمن أو تمرير الملف إلى gh بهذه الطريقة من داخل المشروع:

~~~powershell
$adc = Join-Path $env:APPDATA 'gcloud\application_default_credentials.json'
if (-not (Test-Path -LiteralPath $adc)) { throw "Google ADC file not found" }
Get-Content -Raw -LiteralPath $adc | gh secret set COLAB_ADC_JSON --env colab
gh secret list --env colab
~~~

يجب أن يظهر اسم السر فقط في القائمة. ثم افتح
[Settings → Secrets and variables → Actions → Variables](https://github.com/yamenetoo/GitHub-Colab-Runner/settings/variables/actions).

أنشئ **Repository variable** باسم COLAB_ENABLED. اجعله false خلال الإعداد:

~~~powershell
gh variable set COLAB_ENABLED --body false
gh variable list
~~~

بعد التأكد من الإعداد وقبول احتمال استهلاك وحدات الحوسبة اجعله true:

~~~powershell
gh variable set COLAB_ENABLED --body true
~~~

| العنصر | القيمة | النوع |
|---|---|---|
| Environment | colab | بيئة تشغيل |
| COLAB_ADC_JSON | ملف الاعتماد الخاص بك | سر البيئة، وليس Variable |
| COLAB_ENABLED | true | متغير المستودع |
| Branch | main | فرع التشغيل |

لا تضع ملف الاعتماد في GitHub Variables أو الملفات العامة. الـworkflow يكتب
الملف مؤقتاً في GitHub runner ويزيله عند الخروج الطبيعي، ولا يرفعه عمداً إلى Colab.

## 7. أول تجربة سحابية (CPU)

ابدأ باختبار CPU البسيط الموجود في المشروع قبل طلب GPU. إن اختيار CPU
لا يضمن بالضرورة تشغيله مجاناً أو توفره.

1. افتح [GitHub Actions](https://github.com/yamenetoo/GitHub-Colab-Runner/actions).
2. اختر Run research on Google Colab.
3. اضغط Run workflow، وحدد main.
4. اختر accelerator=cpu. هذا اختيار مؤقت لهذه التجربة فقط.
5. اضغط Run workflow.
6. افتح التشغيل الجديد ثم Execute on Colab.
7. انتظر انتهاء جميع الخطوات، وافتح قسم Artifacts لتنزيل colab-results-....

الخطوات داخل Actions:

| المرحلة | ماذا يحصل؟ |
|---|---|
| Validate | فحص الإعدادات والاختبارات المحلية |
| Install official CLI | تثبيت Colab CLI مثبت الإصدار على GitHub runner |
| New session | طلب جلسة من حسابك في Colab |
| Upload | نقل الملفات الملتزم بها داخل experiment |
| Exec | تثبيت المتطلبات وتشغيل برنامج Python وعرض السجلات |
| Download | محاولة استرجاع أرشيف النتائج |
| Stop | محاولة إغلاق الجلسة |
| Upload artifact | إتاحة الملفات للتنزيل من GitHub |

مثال توضيحي على شكل التقدم، وليس نتيجة تجربة سحابية حقيقية:

~~~text
[  1/40]    2.5% | MSE=...
[ 20/40]   50.0% | MSE=...
[ 40/40]  100.0% | MSE=...
GCR_JOB_STATUS=success
~~~

افتح manifest.json وتحقق من status=success، وتحقق كذلك من
runner-status.json حتى تتأكد من cleanup=stopped. إذا نجح الاختبار انتقل إلى T4.

## 8. التشغيل بالكامل من PowerShell

بعد الإعداد لأول مرة، يمكنك طلب تجربة من Terminal دون فتح Colab أو GitHub UI:

~~~powershell
gh workflow run colab.yml --ref main -f accelerator=cpu
gh run list --workflow colab.yml --limit 5
~~~

استخدم رقم التشغيل Run ID الظاهر في القائمة. الرقم التالي مثال فقط:

~~~powershell
$runId = 123456789
gh run watch $runId --exit-status
gh run view $runId
gh run download $runId --dir ".\downloads\$runId"
~~~

سيقوم watch بعرض التقدم على جهازك. ليس ضرورياً إبقاء PowerShell مفتوحاً
بعد إرسال أمر التشغيل؛ التنفيذ على GitHub وColab. إذا انتهت الخدمة أو نفد الرصيد،
قد يتوقف التشغيل.

لطلب GPU:

~~~powershell
gh workflow run colab.yml --ref main -f accelerator=T4
~~~

لاستخدام المعالج الموجود في ملف الإعدادات كما هو:

~~~powershell
gh workflow run colab.yml --ref main -f accelerator=config
~~~

## 9. التشغيل التلقائي من الحاسوب بمجرد Git Push

افتح المشروع في VS Code، عدّل الكود تحت experiment أو ملف
colab-runner.json، احفظه ثم نفّذ:

~~~powershell
git status
git add experiment colab-runner.json
git commit -m "Run next experiment"
git push origin main
~~~

يبدأ التشغيل تلقائياً إذا كانت التغييرات في الملفات المحددة وعلى main وإذا
كان COLAB_ENABLED=true. لا تحتاج لتشغيل نفس التجربة يدوياً بعد ذلك إلا إذا
أردت تكرارها. بعد وصول push يمكنك إغلاق حاسوبك.

لا يشغّل تحديث README وحده تجربة Colab. قد تبدأ اختبارات Offline tests،
التي تعمل على GitHub دون مصرف حوسبة Colab.

يستخدم المشروع مجموعة تشغيل متزامنة واحدة لتقليل تداخل الجلسات. التجربة
قيد التشغيل لا تُلغى تلقائياً عند push جديد، لكن قد يحل تشغيل أحدث مكان
تشغيل ما زال منتظراً في قائمة GitHub. إذا أردت حفظ كل التجارب، انتظر
انتهاء كل تجربة قبل إرسال تعديل آخر.

## 10. شرح ملف الإعدادات

~~~json
{
  "accelerator": "T4",
  "entrypoint": "train.py",
  "arguments": ["--steps", "40", "--seed", "42"],
  "requirements": null,
  "timeout_minutes": 30
}
~~~

| المفتاح | التفسير |
|---|---|
| accelerator | cpu أو T4 أو L4 أو A100 أو H100 أو G4 حسب توفر الحساب |
| entrypoint | ملف Python المطلوب داخل experiment |
| arguments | معاملات البرنامج؛ كل معامل وكل قيمة نص مستقل |
| requirements | مسار requirements.txt داخل experiment، أو null إذا لا يلزم تثبيت |
| timeout_minutes | من 1 إلى 240 دقيقة للتثبيت والتجربة، إضافة إلى مهل النقل |

لا تضع مسار Windows محلياً مثل C:\Users\... في الملف. تعمل Colab على Linux.
الأداة تنقل لقطة Git HEAD من experiment فقط، بحجم أقصى 50 MiB للملفات المضغوطة
وكذلك قبل الضغط، ولا تنقل الملفات التي لم تضفها إلى Git. لا تضف بيانات اعتماد،
نماذج كبيرة أو بيانات حساسة داخل experiment.

## 11. مثال كامل — تشغيل محاكاة Monte Carlo

مثال بسيط على كتابة ملف experiment/simulation.py:

~~~python
import argparse
import csv
import os
import random
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--reps", type=int, default=1000)
p.add_argument("--seed", type=int, default=42)
args = p.parse_args()
if args.reps <= 0:
    p.error("--reps must be positive")

rng = random.Random(args.seed)
out = Path(os.environ.get("GCR_OUTPUT_DIR", "results"))
out.mkdir(parents=True, exist_ok=True)

with (out / "simulation.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["replicate", "sample_mean"])
    for i in range(1, args.reps + 1):
        m = sum(rng.gauss(0, 1) for _ in range(100)) / 100
        writer.writerow([i, m])
        if i % max(1, args.reps // 10) == 0 or i == args.reps:
            f.flush()
            print(f"{100*i/args.reps:.1f}% complete", flush=True)
~~~

غيّر colab-runner.json إلى:

~~~json
{
  "accelerator": "cpu",
  "entrypoint": "simulation.py",
  "arguments": ["--reps", "1000", "--seed", "42"],
  "requirements": null,
  "timeout_minutes": 15
}
~~~

نفّذ git add ثم commit ثم push كما في الخطوة 9. ابحث عن simulation.csv داخل
results.zip بعد نجاح التجربة. المثال يوضح آلية نقل وحفظ النتائج، ولا يمثل
نتائج دراسة علمية منشورة.

## 12. تشغيل ResNet أو U-Net أو ANN من مشروعك

ضع ملفات المشروع الصغيرة تحت experiment، مثلاً:

~~~text
experiment/
  train.py
  models/
    __init__.py
    resnet.py
  data_utils.py
  requirements.txt
~~~

أعد استخدام برنامج التدريب الخاص بك، وحدد أسماء المعاملات الفعلية التي يقبلها.
مثال توضيحي لبرنامج يدعم epochs وbatch-size وseed:

~~~json
{
  "accelerator": "L4",
  "entrypoint": "train.py",
  "arguments": ["--epochs", "5", "--batch-size", "32", "--seed", "42"],
  "requirements": "requirements.txt",
  "timeout_minutes": 120
}
~~~

في requirements.txt أضف المكتبات التي يحتاجها البرنامج فقط. استخدم الإصدارات
المتوافقة التي تحققت منها. لا تعِد تثبيت PyTorch أو CUDA عشوائياً لأن ذلك قد
يفسد البيئة. يمكنك البدء باختبار توفر GPU كما في
[المثال الإنجليزي](../README.md#c-run-a-gpu-availability-check-before-a-large-ann-experiment).

استخدم هذا النمط لحفظ أي مخرجات:

~~~python
import os
from pathlib import Path

out = Path(os.environ.get("GCR_OUTPUT_DIR", "results"))
out.mkdir(parents=True, exist_ok=True)
(out / "summary.txt").write_text("Experiment complete", encoding="utf-8")
~~~

إذا كان لديك نموذج PyTorch مدرب مسبقاً أو شكل Matplotlib، يمكنك حفظه داخل out:

~~~python
# بعد إنشاء model وfig داخل البرنامج الخاص بك
torch.save(model.state_dict(), out / "checkpoint.pt")
fig.savefig(out / "loss.png", dpi=150, bbox_inches="tight")
~~~

استخدم ملفات CSV للنتائج، ولا تتوقع ظهور نافذة عرض رسومات على Colab headless.
احفظ أيضاً seed ونسخ المكتبات والبيانات. تنزيل البيانات الخاصة أو النماذج الكبيرة
يحتاج وسيلة وصول مسموحاً بها وتخزيناً مناسباً؛ المشروع لا ينفذ مصادقتها تلقائياً.

## 13. أين نجد النتائج؟

من Actions افتح التشغيل المقصود ثم Artifacts. بعد التنزيل وفك الضغط:

~~~text
colab-results-RUN_ID-RUN_ATTEMPT/
  runner-status.json
  manifest.json
  results.zip
~~~

داخل results.zip (عند نجاح المثال الأصلي):

~~~text
manifest.json
training.log
metrics.csv
summary.json
~~~

ملفات مشروعك الإضافية مثل model.pt وloss.png تظهر إذا حفظتها في
GCR_OUTPUT_DIR وتم استرجاع الأرشيف بنجاح. يحتفظ GitHub بالآثار افتراضياً لمدة
14 يوماً؛ نزّل ملفات البحث المهمة قبل انتهاء المدة. لا تُرفع النتائج إلى git
تلقائياً تجنباً لتضخم المستودع وحلقات التشغيل وتسريب البيانات.

## 14. ماذا أفعل عند حدوث خطأ؟

| الخطأ/الحالة | الحل |
|---|---|
| Job skipped | تحقق أن COLAB_ENABLED=true وأن الفرع main، ثم أعد تشغيل الاختبار |
| COLAB_ADC_JSON missing | أنشئ سر البيئة colab بالاسم الصحيح، ولا تعرض قيمته |
| gcloud not recognized | ثبّت Google Cloud CLI وأعد فتح PowerShell |
| ADC file missing | أكمل المصادقة الرسمية وتحقق من المسار |
| HTTP 401/403 أو invalid_grant | راجع الصلاحيات والأهلية وتاريخ المصادقة؛ جدّد السر عند الحاجة |
| GPU غير متوفر | جرّب CPU أو اطلب معالجاً متاحاً لحسابك؛ لا يوجد ضمان للموارد المجانية |
| ModuleNotFoundError | أضف المكتبة إلى requirements.txt وحدد الملف في JSON |
| File not found | تحقق من المسار وحالة الأحرف وأضف الملف إلى Git ثم commit |
| Source archive exceeds 50 MiB | انقل البيانات الكبيرة إلى تخزين خارجي مناسب |
| البرنامج تجاوز المهلة | قلّل عدد التكرارات أو زد timeout_minutes ضمن الحد المسموح |
| لا تظهر النتائج | احفظ الملفات داخل GCR_OUTPUT_DIR، وراجع حالة download وupload artifact |
| cleanup=unconfirmed | افتح لوحة جلسات Colab وتحقق من إغلاق الجلسة والاستهلاك |
| تجربة جديدة تنتظر أو أُلغيت قبل التشغيل | تحقق من مجموعة التزامن، ولا ترسل تجارب متتالية بسرعة |
| اختبارات GitHub خضراء لكن تجربة Colab لم تعمل | Offline tests لا تختبر حسابك؛ شغّل workflow الحقيقي بعد المصادقة |

إذا فشلت المصادقة لا تضع ملف JSON في المحادثة أو السجلات لتصحيح المشكلة.

## 15. إيقاف التشغيل وإدارة التكلفة

لإيقاف التجارب الجديدة:

~~~powershell
gh variable set COLAB_ENABLED --body false
~~~

لا يوقف هذا الأمر الجلسة الحالية. يمكنك إلغاء تشغيل GitHub المحدد من Actions،
لكن تحقق من Colab إن لم يتأكد إغلاق الجلسة. عند الحاجة لإلغاء الاعتماد نفسه،
راجع أمر gcloud auth application-default revoke الرسمي، واحذف سر البيئة من
GitHub بعد التحقق من الحساب المقصود. قد يؤثر إلغاء ADC على تطبيقات أخرى
تستخدم الاعتماد ذاته.

## 16. اختبار المشروع محلياً بدون Google Colab

هذه الخطوات اختيارية ولا تحتاج إلى مصادقة أو حجز GPU. يجب أن يتوفر Python 3.12
وGit:

~~~powershell
py -3.12 scripts/runner.py --dry-run
py -3.12 -m unittest discover -s tests -v
py -3.12 experiment/train.py --steps 10 --seed 42
~~~

dry-run يعرض الإعدادات فقط، والاختبارات تحاكي اتصالات Colab وتنفذ الحمولة
محلياً على CPU. البرنامج التجريبي يحفظ نتائجه المحلية في results عند عدم ضبط
GCR_OUTPUT_DIR. لا تعتبر نجاحها دليلاً على تخصيص GPU من حسابك.

## 17. حدود المشروع والأسئلة المتكررة

- هل أحتاج لفتح Colab عند كل تشغيل؟ لا بعد إعداد المصادقة بنجاح.
- هل أحتاج لبقاء حاسوبي مشغلاً؟ لا بعد قبول push أو طلب التشغيل على GitHub.
- هل يدعم GPU مجاناً بلا حدود؟ لا. يعتمد الأمر على رصيدك وأهلية حسابك والتوفر
  وشروط Google وحدود GitHub.
- هل يشغّل .ipynb مباشرة؟ النسخة الحالية تتطلب ملف Python .py.
- هل يدعم Kaggle أو استئناف checkpoint تلقائياً أو تشغيل مجدول؟ هذه ميزات
  غير مدمجة في النسخة الحالية.
- هل تعاد كل التجارب في قائمة انتظار دون إلغاء؟ ليس مضموناً؛ قد يستبدل
  GitHub تشغيلًا منتظراً بتشغيل أحدث ضمن مجموعة التزامن.
- هل يمكن رفع النماذج الكبيرة؟ Artifacts ونقل Colab لهما حدود؛ استخدم تخزيناً
  مناسباً للنتائج الكبيرة.
- هل الإغلاق مضمون بعد إلغاء مفاجئ؟ لا، يحاول النظام الإغلاق ويبلغ عن النتيجة؛
  تحقق من Colab عند انقطاع الجلسة أو ظهور unconfirmed.

## 18. قائمة تحقق لإجراء تجارب قابلة لإعادة الإنتاج

- [ ] تسجيل Git commit SHA ورقم تشغيل GitHub.
- [ ] توثيق مصدر وإصدار البيانات من دون نشر البيانات الخاصة.
- [ ] تثبيت الإصدارات البرمجية التي جرى التحقق منها.
- [ ] تسجيل random seed والمعاملات وحجم عينة التدريب.
- [ ] التأكد من اسم GPU الفعلي وليس المطلوب فقط.
- [ ] حفظ CSV والرسومات والنماذج اللازمة في GCR_OUTPUT_DIR.
- [ ] التحقق من ملف manifest ونتيجة محاولة الإغلاق.
- [ ] تنزيل النتائج وأرشفتها قبل انتهاء مدة الاحتفاظ.

## 19. المراجع الرسمية

- [Google Colab CLI الرسمي](https://github.com/googlecolab/google-colab-cli)
- [Google Colab FAQ وشروط الاستخدام](https://research.google.com/colaboratory/faq.html)
- [GitHub CLI: تشغيل workflow](https://cli.github.com/manual/gh_workflow_run)
- [GitHub CLI: تنزيل النتائج](https://cli.github.com/manual/gh_run_download)
- [Google Colab Enterprise](https://docs.cloud.google.com/colab/docs/schedule-notebook-run)
