# -*- coding: utf-8 -*-
"""توليد البحث عبر Gemini على أجزاء لضمان طول البحث بين 3000 و5000 كلمة.

الخطوات:
  1) كل محور من الخمسة يُكتب في طلب مستقل (550-650 كلمة لكل محور).
  2) بعد اكتمال المحاور: طلب للمقدمة والجانب التطبيقي والخاتمة والتوصيات والمراجع،
     وطلب لدليل المناقشة الشفوية (بالتوازي).
  3) فحص الطول الكلي وإعادة كتابة أقصر/أطول محور عند الحاجة.
"""
import asyncio
import json
import logging
import os
import re

from google import genai
from google.genai import types

log = logging.getLogger("ai_generator")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "")
GEN_TIMEOUT = 180
MAX_CALL_ATTEMPTS = 8
PARALLEL = max(1, int(os.getenv("GEMINI_PARALLEL", "3") or 3))

# طول متن البحث (مقدمة + محاور + تطبيقي + خاتمة + توصيات) المطلوب 3000-5000 مع هامش أمان
MIN_TOTAL = 3300
MAX_TOTAL = 4800

DATA_DIR = os.getenv("DATA_DIR", "./data")
_client = None
_api_sem = None


def _cache_path(code: str) -> str:
    return os.path.join(DATA_DIR, "partial", f"{code}.json")


def _load_cache(code: str) -> dict:
    try:
        with open(_cache_path(code), encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def _save_cache(code: str, cache: dict):
    try:
        path = _cache_path(code)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception as exc:  # noqa: BLE001
        log.warning("تعذر حفظ كاش %s: %s", code, exc)


def _clear_cache(code: str):
    try:
        os.remove(_cache_path(code))
    except OSError:
        pass



def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def _sem() -> asyncio.Semaphore:
    global _api_sem
    if _api_sem is None:
        _api_sem = asyncio.Semaphore(PARALLEL)
    return _api_sem


# ----------------------------------------------------------------------
# أدوات
# ----------------------------------------------------------------------
def _parse(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise
        return json.loads(text[start:end + 1])


def _paras(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        value = re.split(r"\n\s*\n", value)
    return [str(p).strip() for p in value if str(p).strip()]


def _wc(paras) -> int:
    return sum(len(p.split()) for p in paras)


def _is_transient(exc: Exception) -> bool:
    msg = str(exc)
    return isinstance(exc, asyncio.TimeoutError) or any(
        k in msg for k in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "overloaded", "500", "INTERNAL")
    )


def is_transient_error(exc: Exception) -> bool:
    return _is_transient(exc)


async def _call_json(prompt: str, tag: str, max_tokens: int = 8000) -> dict:
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.7,
        max_output_tokens=max_tokens,
    )
    transient_fails = 0
    last = None
    for attempt in range(1, MAX_CALL_ATTEMPTS + 1):
        model = FALLBACK_MODEL if (FALLBACK_MODEL and transient_fails >= 2) else MODEL
        try:
            async with _sem():
                resp = await asyncio.wait_for(
                    _get_client().aio.models.generate_content(
                        model=model, contents=prompt, config=config
                    ),
                    timeout=GEN_TIMEOUT,
                )
            return _parse(resp.text)
        except Exception as exc:  # noqa: BLE001
            last = exc
            transient = _is_transient(exc)
            if transient:
                transient_fails += 1
            log.warning("%s attempt %d failed: %s", tag, attempt, exc)
            await asyncio.sleep(min(15 * attempt, 90) if transient else 3 * attempt)
    raise RuntimeError(f"فشل طلب التوليد ({tag}): {last}")


# ----------------------------------------------------------------------
# البرومبتات
# ----------------------------------------------------------------------
def _axes_list(info: dict, ar: bool) -> str:
    return "\n".join(f"{i + 1}) {a}" for i, a in enumerate(info["axes"]))


def _axis_prompt(info: dict, i: int, lo: int, hi: int, minimum: int, extra: str) -> str:
    axes = _axes_list(info, info["lang"] == "ar")
    if info["lang"] == "en":
        return f"""You are an expert Egyptian English teacher and academic writer. Write ONE section of a formal school research project in clear, correct academic English suited to a second-year secondary student (Egyptian Baccalaureate).

Topic: {info['topic_title']}
Driving question: {info['question']}
All five research questions (for context, avoid repeating what the others will cover):
{axes}

Write now the section for research question {i + 1}: {info['axes'][i]}

Rules:
1. Length: {lo} to {hi} words in 5 or 6 paragraphs (strict minimum {minimum} words). Count carefully; do not write less.
2. Answer the question directly with explanation, analysis, concrete examples and a link back to the driving question.
3. Do not invent dates, names, statistics or quotations. Use only well-established information.
4. Plain text only (no Markdown, no headings, no bullet points).
{extra}
Return valid JSON only: {{"paragraphs": ["paragraph", "paragraph", "..."]}}"""
    history = ""
    if info["subject_name"] == "التاريخ الوطني":
        history = "5. التزم بالدقة التاريخية الكاملة: الأحداث والشخصيات والتواريخ المؤكدة فقط، مع التحليل والمقارنة والاستنتاج للإجابة عن عبارة «إلى أي مدى».\n"
    if info["subject_name"] == "البرمجة والذكاء الاصطناعي":
        history = "5. هذا بحث في مادة تقنية: اكتب المصطلحات الإنجليزية الفنية بين قوسين عند أول ذكر لها، واستخدم أمثلة حقيقية موثقة، ولا تذكر أرقاماً أو إحصاءات دقيقة إلا إن كنت متأكداً منها (وإلا فاذكر الاتجاه العام دون رقم). وإن طلب المحور تجربة أو استبياناً فاشرح تصميمها وطريقة تحليلها وقدّم أمثلة استرشادية موضحاً أنها ليست نتائج حقيقية.\n"
    return f"""أنت معلم وباحث أكاديمي مصري خبير في مادة «{info['subject_name']}» للصف الثاني الثانوي (نظام البكالوريا المصرية). اكتب جزءاً واحداً من بحث مدرسي رسمي بلغة عربية فصيحة سليمة وأسلوب أكاديمي مناسب لطالب في المرحلة الثانوية.

الموضوع: {info['topic_title']}
السؤال الرئيسي: {info['question']}
محاور البحث الخمسة (للسياق فقط، تجنب تكرار ما ستغطيه المحاور الأخرى):
{axes}

المطلوب كتابته الآن هو المحور رقم {i + 1}: {info['axes'][i]}

القواعد:
1. الطول: من {lo} إلى {hi} كلمة موزعة على 5 أو 6 فقرات (حد أدنى صارم {minimum} كلمة). احسب الكلمات بعناية ولا تكتب أقل من ذلك.
2. أجب مباشرة عن نص المحور مع الشرح والتحليل والأمثلة الملموسة، واربطه بالسؤال الرئيسي.
3. لا تختلق تواريخ أو أسماء أو إحصاءات أو اقتباسات؛ التزم بالمعلومات المؤكدة.
4. نص عادي بلا Markdown ولا عناوين ولا نقاط.
{history}{extra}
أخرج JSON صالحاً فقط: {{"paragraphs": ["فقرة", "فقرة", "..."]}}"""


def _axes_text(info: dict, axes: list) -> str:
    return "\n\n".join(
        f"[{i + 1}] {info['axes'][i]}\n" + "\n".join(axes[i]) for i in range(5)
    )


def _frame_prompt(info: dict, axes: list) -> str:
    body = _axes_text(info, axes)
    if info["lang"] == "en":
        return f"""You are an expert Egyptian English teacher and academic writer. The five main sections of a school research project are already written (below). Write the remaining parts, consistent with them.

Topic: {info['topic_title']}
Driving question: {info['question']}

Written sections:
{body}

Write:
1. "intro": 250 to 320 words in 2-3 paragraphs: why the topic matters and the driving question.
2. "applied": {{"title": "...", "paragraphs": [...]}}: 400 to 500 words of applied work suited to the topic (a short survey with its questions and method of analysis, a text analysis, or a case study). If you give example numbers, state clearly that they are illustrative examples, not real results, and that the team must replace them with its own findings.
3. "conclusion": 250 to 320 words in 2-3 paragraphs summarising findings and answering the driving question.
4. "recommendations": exactly 5 practical recommendations, one or two sentences each.
5. "references": 6 to 8 sources, including the school textbook, the Egyptian Knowledge Bank (EKB) and reliable general sources. Never invent book titles, authors, URLs or page numbers; if unsure, cite only the institution or general site.
Do not invent dates, names, statistics or quotations. Plain text only (no Markdown).

Return valid JSON only: {{"intro": ["..."], "applied": {{"title": "...", "paragraphs": ["..."]}}, "conclusion": ["..."], "recommendations": ["..."], "references": ["..."]}}"""
    return f"""أنت معلم وباحث أكاديمي مصري خبير في مادة «{info['subject_name']}» للصف الثاني الثانوي. المحاور الخمسة لبحث مدرسي رسمي مكتوبة بالفعل (أدناه). اكتب بقية أجزاء البحث بما ينسجم معها.

الموضوع: {info['topic_title']}
السؤال الرئيسي: {info['question']}

المحاور المكتوبة:
{body}

اكتب:
1. "intro": مقدمة من 250 إلى 320 كلمة في فقرتين أو ثلاث توضح أهمية البحث وتطرح السؤال الرئيسي.
2. "applied": {{"title": "...", "paragraphs": [...]}}: الجانب التطبيقي والتحليلي من 400 إلى 500 كلمة مرتبط بالمادة (استبيان مبسط بأسئلته وطريقة تحليله، أو تحليل نص، أو دراسة حالة) بحسب ما يناسب الموضوع. وإن ذكرت أرقاماً توضيحية فاذكر صراحةً أنها أمثلة استرشادية وليست نتائج حقيقية وأن على الفريق استبدالها بنتائجه الفعلية.
3. "conclusion": خاتمة من 250 إلى 320 كلمة في فقرتين أو ثلاث تلخص النتائج وتجيب عن السؤال الرئيسي.
4. "recommendations": 5 توصيات عملية بالضبط، كل توصية جملة أو جملتان.
5. "references": من 6 إلى 8 مصادر، منها الكتاب المدرسي للمادة للصف الثاني الثانوي وبنك المعرفة المصري EKB ومصادر عامة موثوقة. لا تختلق عناوين كتب أو مؤلفين أو روابط أو أرقام صفحات؛ إن لم تكن متأكداً فاذكر الجهة أو الموقع العام فقط.
لا تختلق تواريخ أو أسماء أو إحصاءات أو اقتباسات. نص عادي بلا Markdown.

أخرج JSON صالحاً فقط: {{"intro": ["..."], "applied": {{"title": "...", "paragraphs": ["..."]}}, "conclusion": ["..."], "recommendations": ["..."], "references": ["..."]}}"""


def _oral_prompt(info: dict, axes: list) -> str:
    n = len(info["students"])
    body = _axes_text(info, axes)
    assign = "\n".join(
        f"{k + 1}) {name}: " + "، ".join(
            f"المحور {j + 1}" for j, s in enumerate(info["assignments"]) if s == k
        )
        for k, name in enumerate(info["students"])
    )
    if info["lang"] == "en":
        assign = "\n".join(
            f"{k + 1}) {name}: " + ", ".join(
                f"question {j + 1}" for j, s in enumerate(info["assignments"]) if s == k
            )
            for k, name in enumerate(info["students"])
        )
        return f"""You are an expert Egyptian English teacher. Using the written research sections below, prepare an oral discussion guide.

Topic: {info['topic_title']}
Students and the research questions each handled:
{assign}

Written sections:
{body}

For each of the {n} students, in the same order, write: a "role_summary" of 2 to 3 sentences addressed to the student ("You handled... you explained... you concluded...") stating precisely what they did based only on their own questions, and a "qa" list of 4 individual questions the supervising teacher is likely to ask that student about their own questions (from a direct question to an analytical one), each with a short clear model answer of 35 to 60 words consistent with the written text. Plain text only.

Return valid JSON only: {{"oral": [{{"role_summary": "...", "qa": [{{"question": "...", "answer": "..."}}]}}]}}"""
    return f"""أنت معلم مصري خبير. اعتماداً على أجزاء البحث المكتوبة أدناه، أعدّ دليل المناقشة الشفوية.

الموضوع: {info['topic_title']}
الطلاب والمحاور التي تولاها كل منهم:
{assign}

أجزاء البحث المكتوبة:
{body}

لكل طالب من الطلاب ({n}) وبنفس الترتيب اكتب: "role_summary" من جملتين إلى ثلاث بصيغة المخاطب (تولّيت كذا وتناولت كذا وخلصت إلى كذا) توضح بدقة ما أنجزه بحسب محاوره هو فقط، و"qa" تضم 4 أسئلة فردية متوقعة من المعلم المشرف مبنية على محاور هذا الطالب تحديداً (تتدرج من سؤال مباشر إلى سؤال تحليلي)، ولكل سؤال إجابة نموذجية مختصرة وواضحة من 35 إلى 60 كلمة متسقة مع النص المكتوب. نص عادي بلا Markdown.

أخرج JSON صالحاً فقط: {{"oral": [{{"role_summary": "...", "qa": [{{"question": "...", "answer": "..."}}]}}]}}"""


# ----------------------------------------------------------------------
# بناء الأجزاء
# ----------------------------------------------------------------------
async def _gen_axis(info: dict, i: int, lo=550, hi=650, minimum=520, extra="") -> list:
    tag = f"{info['code']}-axis{i + 1}"
    best, best_words = None, -1
    note = extra
    for _ in range(2):
        data = await _call_json(_axis_prompt(info, i, lo, hi, minimum, note), tag)
        paras = _paras(data.get("paragraphs"))
        words = _wc(paras)
        log.info("%s: %d words", tag, words)
        if paras and words > best_words:
            best, best_words = paras, words
        if words >= minimum:
            break
        note = (extra + f"\nملاحظة: المحاولة السابقة كانت {words} كلمة فقط وهذا قصير؛ "
                f"اكتب نصاً أطول وأعمق بين {lo} و{hi} كلمة.\n")
        if info["lang"] == "en":
            note = (extra + f"\nNote: the previous attempt had only {words} words, which is too short; "
                    f"write a longer, deeper text of {lo} to {hi} words.\n")
    if not best:
        raise RuntimeError(f"محور فارغ ({tag})")
    return best


def _normalize_oral(raw: dict, info: dict) -> list:
    items = raw.get("oral") or []
    oral = []
    for i, name in enumerate(info["students"]):
        item = items[i] if i < len(items) and isinstance(items[i], dict) else {}
        qa = []
        for x in item.get("qa") or []:
            if isinstance(x, dict) and str(x.get("question", "")).strip():
                qa.append({"question": str(x["question"]).strip(),
                           "answer": str(x.get("answer", "")).strip()})
        oral.append({"student": name,
                     "role_summary": str(item.get("role_summary", "")).strip(),
                     "qa": qa})
    return oral


def _body_words(r: dict) -> int:
    return (_wc(r["intro"]) + sum(_wc(a) for a in r["axes"]) + _wc(r["applied"]["paragraphs"])
            + _wc(r["conclusion"]) + _wc(r["recommendations"]))


async def _rebalance(info: dict, r: dict):
    for _ in range(2):
        total = _body_words(r)
        if MIN_TOTAL <= total <= MAX_TOTAL:
            return
        if total < MIN_TOTAL:
            i = min(range(5), key=lambda k: _wc(r["axes"][k]))
            new = await _gen_axis(info, i, lo=720, hi=820, minimum=680,
                                  extra="هذا المحور يجب أن يكون أطول وأكثر تفصيلاً من المعتاد.\n"
                                  if info["lang"] == "ar" else
                                  "This section must be longer and more detailed than usual.\n")
            if _wc(new) > _wc(r["axes"][i]):
                r["axes"][i] = new
        else:
            i = max(range(5), key=lambda k: _wc(r["axes"][k]))
            new = await _gen_axis(info, i, lo=420, hi=500, minimum=380)
            if _wc(new) < _wc(r["axes"][i]):
                r["axes"][i] = new


async def generate_research(info: dict) -> dict:
    code = info["code"]
    cache = _load_cache(code)   # أجزاء اكتملت في محاولة سابقة فلا نعيد كتابتها
    if cache:
        log.info("%s: استئناف من الكاش (%s)", code, ", ".join(sorted(cache)))

    async def axis_task(i: int) -> list:
        key = f"axis{i}"
        if key not in cache:
            cache[key] = await _gen_axis(info, i)
            _save_cache(code, cache)
        return cache[key]

    async def part_task(key: str, prompt: str, max_tokens: int) -> dict:
        if key not in cache:
            cache[key] = await _call_json(prompt, f"{code}-{key}", max_tokens=max_tokens)
            _save_cache(code, cache)
        return cache[key]

    # 1) المحاور الخمسة بالتوازي (يحدّ _sem عدد الطلبات المتزامنة)
    axes = list(await asyncio.gather(*[axis_task(i) for i in range(5)]))

    # 2) باقي الأجزاء + دليل المناقشة بالتوازي
    frame_raw, oral_raw = await asyncio.gather(
        part_task("frame", _frame_prompt(info, axes), 9000),
        part_task("oral", _oral_prompt(info, axes), 8000),
    )
    applied = frame_raw.get("applied") or {}
    result = {
        "intro": _paras(frame_raw.get("intro")),
        "axes": axes,
        "applied": {
            "title": str(applied.get("title", "")).strip(),
            "paragraphs": _paras(applied.get("paragraphs")),
        },
        "conclusion": _paras(frame_raw.get("conclusion")),
        "recommendations": _paras(frame_raw.get("recommendations")),
        "references": _paras(frame_raw.get("references")),
        "oral": _normalize_oral(oral_raw, info),
    }
    if not result["intro"] or not result["conclusion"] or not result["applied"]["paragraphs"]:
        cache.pop("frame", None)
        _save_cache(code, cache)
        raise RuntimeError("أجزاء ناقصة في الرد (مقدمة/خاتمة/تطبيقي)")

    # 3) ضبط الطول الكلي 3000-5000 كلمة (لو فشل الضبط لا نفقد البحث)
    try:
        await _rebalance(info, result)
    except Exception as exc:  # noqa: BLE001
        log.warning("%s: تعذر ضبط الطول: %s", code, exc)
    result["word_count"] = _body_words(result)
    log.info("%s: total body words = %d", code, result["word_count"])
    _clear_cache(code)
    return result
