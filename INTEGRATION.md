# تركيب فيتشر التلوين في المشروع

الملف المضغوط فيه ملفات جديدة بس، ومفيش أي ملف قديم بيتغيّر لما تفك الضغط. بعد كده
فيه تلات سطور بس بتتضاف بإيدك: سطرين في `webapp/app.py` وسطر في `webapp/templates/index.html`.

الصفحة بتلوّن بموديل مدرّب جاهز، وألوانه قريبة من الحقيقة. القواعد اللي كتبناها هي
الاحتياطي: لو torch مش متسطّب أو الموديل مش موجود، الصفحة بتقول كده بوضوح وبتلوّن
بالقواعد بداله، فالفيتشر ما بيكسرش أبداً.

## ١. فك الضغط في جذر الريبو

في PowerShell، وأنت واقف في فولدر الريبو اللي فيه `docker-compose.yml`:

```powershell
Rename-Item .\capstone-colorize.zip.txt capstone-colorize.zip
Expand-Archive .\capstone-colorize.zip -DestinationPath . -Force
```

أو من Git Bash:

```bash
mv capstone-colorize.zip.txt capstone-colorize.zip && unzip -o capstone-colorize.zip
```

بعد الفك هتلاقي الملفات دي بقت في مكانها:

```
src/common/colorize.py              القواعد والتلوين
src/distributed/colorize_mpi.py     نفس الشغل على رانكات، بلوك وسايكليك
src/advanced/colorize_ai.py         الوضع المتقدم، الموديل المدرّب
tests/test_colorize.py              اختبارات القواعد
tests/test_advanced.py              اختبارات الوضع المتقدم
webapp/colorize_route.py            الصفحة على /colorize
webapp/templates/colorize.html      الصفحة نفسها
webapp/requirements-advanced.txt    torch، للوضع المتقدم بس
models/.gitignore                   بيخلي ملف الموديل ما يترفعش على git
docs/COLORIZE.md                    الشرح الكامل
samples/landscape_bw.png            صورة أبيض وأسود
samples/landscape_color.png         نتيجتها
samples/old_photo_bw.png            صورة قديمة فيها تراب وخدوش
samples/old_photo_color.png         نتيجتها بعد التنضيف
INTEGRATION.md                      (الملف ده، تقدر تمسحه بعد التركيب)
```

## ٢. سطرين في webapp/app.py

دوّر على السطرين دول:

```python
import colorlab
import runner
```

وخلّيهم كده:

```python
import colorlab
import runner
from colorize_route import colorize_bp
```

وبعدين دوّر على السطر:

```python
app.config["MAX_CONTENT_LENGTH"] = colorlab.MAX_UPLOAD_BYTES + 1024 * 1024
```

وضيف تحته على طول:

```python
app.register_blueprint(colorize_bp, url_prefix="/colorize")
```

## ٣. سطر في webapp/templates/index.html

دوّر على:

```html
      <button class="tab-chip" data-tab="tab2">Color Lab</button>
```

وضيف تحته:

```html
      <a class="tab-chip" href="{{ url_for('colorize.index') }}" style="text-decoration:none;">Colour a B&amp;W photo</a>
```

## ٤. شغّل وجرّب

من جذر الريبو، والكلستر شغال:

```bash
python3 webapp/app.py
```

افتح `http://127.0.0.1:5000/colorize/` وارفع `samples/landscape_bw.png`. لازم تطلع صورة
بسما زرقا وسحاب أبيض وعشب أخضر، وجنبها الصورة الأصلية، وتحتها نسبة كل منطقة ورقم الأفق.

الاختبارات (مش محتاجة MPI ولا شاشة):

```bash
python3 tests/test_colorize.py        # RESULT: PASS (23 of 23 checks)
python3 tests/test_advanced.py        # اختبارات الموديل، أو SKIP لو torch مش متسطّب
```

نسخة MPI، على ٤ عمال، وبعدها البلوك والسايكليك:

```bash
mpirun --hostfile hostfile -n 4 python3 src/distributed/colorize_mpi.py \
    --in samples/landscape_bw.png --out results/landscape_color_block.png --mode block
mpirun --hostfile hostfile -n 4 python3 src/distributed/colorize_mpi.py \
    --in samples/landscape_bw.png --out results/landscape_color_cyclic.png --mode cyclic
```

الصورتين لازم يطلعوا زي بعض بالظبط، وزي صورة التشغيل الواحد.

## ٥. الموديل (خطوة واحدة قبل ما تشغّل الصفحة)

الصفحة بتستخدم موديل جاهز من بحث منشور، إحنا مش مدرّبينه ولا معدّلينه، بنشغّله بس.
أمر واحد:

```bash
python3 -m pip install -r webapp/requirements-advanced.txt
```

وبعد كده افتح الصفحة واضغط الزرار. أول مرة بس هينزّل ملف الموديل (حوالي ١٣٠ ميجا) في
فولدر `models/`، ويتأكد من البصمة بتاعته قبل ما يستخدمه. بعد كده كل صورة بتاخد نص ثانية
تقريباً على المعالج.

ملف الموديل مش بيترفع على git: `models/.gitignore` بيتجاهله، فمفيش داعي تعمل أي حاجة.
اللي عايز يشغّله على جهاز تاني هينزّله تاني أول مرة، وده الطبيعي.

من غير الصفحة، على طول من التيرمنال:

```bash
python3 -m src.advanced.colorize_ai --in samples/landscape_bw.png --out results/landscape_ai.png
```

لو torch مش متسطّب، الصفحة هتقولك في بوكس أحمر إن الموديل مش موجود والأمر اللي تشغّله،
وهتلوّن بالقواعد في نفس الوقت. القواعد شغالة عادي من غير torch خالص.

## ٦. بلوك الـREADME

افتح `README.md`، وفي آخر الجدول اللي في القسم ٧ (جدول الإضافات) ضيف الصف ده:

```markdown
| Colouring of black and white photos (pretrained model, our own rules as the fallback) | `src/advanced/colorize_ai.py`, `src/common/colorize.py`, page at `/colorize/` |
```

وبعد الجدول، قبل سطر `Sources we read before building the extension:`، ضيف البلوك ده:

````markdown
### Bonus: colouring a black and white photo

The page colours a photo with a pretrained colouring network from the paper "Colorful
Image Colorization" (Zhang, Isola, Efros, ECCV 2016, BSD-2-Clause). We do not train it:
the weights are downloaded once into `models/` (git ignores them), and the original
light of the photo is always kept, so only the colours come from the model.

If `torch` or the model is not there, the page says so and falls back to our own rules:
a pixel is sky, cloud, water, grass or ground depending on how bright it is and how busy
the area around it is, and then it is coloured with the shade of its own gray value. The
horizon is decided on the median of five rows, so a scratch cannot move it, a dark dusk
sky is compared with its own top rows instead of a fixed brightness, and water is the
smooth area under the horizon that mirrors the sky.

```bash
python3 src/distributed/colorize_mpi.py --in samples/landscape_bw.png --out results/landscape_color.png
mpirun --hostfile hostfile -n 4 python3 src/distributed/colorize_mpi.py \
    --in samples/landscape_bw.png --out results/landscape_color_block.png --mode block
python3 -m src.advanced.colorize_ai --in samples/landscape_bw.png --out results/landscape_ai.png
```

`tests/test_colorize.py` checks the rules in 23 cases, and the page at `/colorize/` does
the same in the browser. How the rules work, the parameters and what they cannot do:
[docs/COLORIZE.md](docs/COLORIZE.md).
````

## ٧. الرفع على GitHub

```bash
git status                     # لازم تشوف الملفات الجديدة + webapp/app.py + index.html + README.md
git add src/common/colorize.py src/distributed/colorize_mpi.py src/advanced \
        tests/test_colorize.py tests/test_advanced.py \
        webapp/colorize_route.py webapp/templates/colorize.html \
        webapp/requirements-advanced.txt models/.gitignore docs/COLORIZE.md \
        samples webapp/app.py webapp/templates/index.html README.md
git commit -m "feat(colorize): colour black and white photos, rule-based and pretrained"
git push
```

مفيش داعي تضيف حاجة للـ`.gitignore`: `webapp/uploads/` و`webapp/static/generated/` متجاهلين
من الأول، و`models/` بيتجاهل نفسه بـ`models/.gitignore`، فمخرجات التشغيل وملف الموديل
مش هيتزحزحوا على git.

## لو حصلت مشكلة

* الصفحة بتقول 404: السطرين في `app.py` مش متضافين، أو الأبلكيشن محتاج إعادة تشغيل.
* الصورة كلها لون واحد: الصورة مش منظر طبيعي، أو السما مش فوق. جرّب حرّك سلايدر
  "Sky brightness" لتحت شوية، أو "Grass texture" لفوق.
* الصفحة فيها بوكس أحمر بيقول إن الموديل مش موجود: شغّل `python3 -m pip install -r webapp/requirements-advanced.txt`.
* أول صورة واقفة شوية: بينزّل الموديل، سيب الاتصال مفتوح لحد ما يخلص.
* رسالة إن التحميل مش متطابق: الملف نزل ناقص، امسح `models/eccv16.pth` وجرّب تاني.
* `ModuleNotFoundError: PIL`: شغّل `python3 -m pip install -r webapp/requirements.txt`.
* على ويندوز، لو الـ`python3` مش موجود استخدم `py` بدالها في كل الأوامر.
