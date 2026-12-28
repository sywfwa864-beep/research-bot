# -*- coding: utf-8 -*-
"""توليد ملفي Word (.docx) و PDF منسقين (RTL للعربية، LTR للإنجليزية)."""
import datetime
import html
import os
import re

from docx import Document
from docx.shared import Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

FONT_AR = "Traditional Arabic"
FONT_EN = "Times New Roman"
NAVY = "1F3A5F"
GOLD = "B08D3C"
LIGHT = "E8EEF5"

ORD_AR = ["الأول", "الثاني", "الثالث", "الرابع", "الخامس"]
ORD_EN = ["First", "Second", "Third", "Fourth", "Fifth"]

L_AR = {
    "republic": "جمهورية مصر العربية",
    "ministry": "وزارة التربية والتعليم والتعليم الفني",
    "directorate": "مديرية التربية والتعليم بمحافظة {gov}",
    "area": "إدارة {area} التعليمية",
    "school": "مدرسة {school}",
    "grade": "الصف الثاني الثانوي – نظام البكالوريا المصرية",
    "project": "مشروع بحثي",
    "subject": "مادة {subject}",
    "driving": "السؤال الرئيسي",
    "team": "اسم الفريق",
    "teacher": "المعلم المشرف",
    "students": "أعضاء الفريق",
    "year": "العام الدراسي",
    "tasks": "جدول توزيع المهام",
    "no": "م",
    "axis_col": "المحور",
    "student_col": "الطالب المسؤول",
    "toc": "فهرس المحتويات",
    "intro": "المقدمة",
    "axes_title": "محاور البحث",
    "axis": "المحور {ord}",
    "owner": "الطالب المسؤول",
    "applied": "الجانب التطبيقي والتحليلي",
    "conclusion": "الخاتمة والنتائج",
    "recs": "التوصيات العملية",
    "refs": "قائمة المصادر والمراجع",
    "oral": "دليل المناقشة الشفوية",
    "oral_note": "سؤال وجواب مركّز لكل طالب لمساعدته عند مناقشة المعلم.",
    "q": "السؤال",
    "a": "الإجابة النموذجية",
    "student": "الطالب",
    "chapter_sources": "مصادر هذا المحور",
    "src_cols": ["م", "المصدر والجهة", "الرابط", "وجه الاستفادة"],
    "variables_title": "متغيرات المشروع",
    "objectives_title": "الأهداف والأسئلة البحثية",
    "objectives_h": "أهداف البحث",
    "subq_h": "الأسئلة الفرعية وتوزيعها",
    "limits_h": "حدود الدراسة",
    "notes_title": "ملاحظات المشرف",
    "accessed": "تاريخ الاطلاع",
    "disc_title": "نموذج إفصاح عن استخدام أدوات الذكاء الاصطناعي (اختياري)",
    "disc_intro": "إن طلبت مدرستك أو معلمك إفصاحاً عن استخدام الذكاء الاصطناعي، فاملؤوا هذه البيانات بصدق وسلّموها مع البحث. إن لم يُطلب منكم فاحتفظوا بها لأنفسكم.",
    "disc_fields": ["اسم الأداة المستخدمة", "الغرض من الاستخدام (أفكار / تنظيم محاور / مراجعة لغوية / غير ذلك)",
                    "الأجزاء التي استُعين فيها بالأداة", "كيف تحققنا من المعلومات والمصادر قبل اعتمادها"],
    "disc_pledge": "نقرّ بأننا راجعنا محتوى هذا البحث وتحققنا من مصادره، وأننا نتحمل مسؤولية كل ما ورد فيه، وأن دورنا كباحثين لم يُستبدل بالأداة.",
    "disc_sign": "توقيع الطالب",
    "curriculum_title": "الصلة بالمنهج الدراسي",
    "outcomes_title": "نواتج التعلم المستهدفة",
    "cards": ["محاور بحثية", "مصادر موثقة", "كلمة تقريباً", "طلاب في الفريق"],
    "page_word": "صفحة",
    "of_word": "من",
    "oral_file": "دليل المناقشة الشفوية",
    "oral_intro": "هذا الدليل مخصص لمذاكرتك قبل التقييم. اقرأ دورك وإجاباتك النموذجية جيداً، وتأكد أنك تعرف حدود مساهمتك داخل البحث. وإن سألك المعلم عن محور زميلك فاذكر اسمه بوضوح وقل ما تعرفه عنه باختصار.",
    "roles_table": "ملخص أدوار الفريق",
    "role_col": "المحاور التي تولّاها",
    "axes_done": "المحاور التي تولّيتها",
    "contrib": "ما أنجزته داخل البحث",
    "expected": "الأسئلة المتوقعة من المعلم المشرف",
    "ords": ORD_AR,
}

L_EN = {
    "republic": "Arab Republic of Egypt",
    "ministry": "Ministry of Education and Technical Education",
    "directorate": "{gov} Governorate Directorate of Education",
    "area": "{area} Educational Administration",
    "school": "{school} School",
    "grade": "Second Year of Secondary School – Egyptian Baccalaureate",
    "project": "Research Project",
    "subject": "Subject: {subject}",
    "driving": "Driving Question",
    "team": "Team Name",
    "teacher": "Supervising Teacher",
    "students": "Team Members",
    "year": "Academic Year",
    "tasks": "Task Distribution",
    "no": "No.",
    "axis_col": "Research Question",
    "student_col": "Responsible Student",
    "toc": "Table of Contents",
    "intro": "Introduction",
    "axes_title": "Research Questions",
    "axis": "Research Question {n}",
    "owner": "Responsible student",
    "applied": "Applied Component",
    "conclusion": "Conclusion and Findings",
    "recs": "Practical Recommendations",
    "refs": "References",
    "oral": "Oral Discussion Guide",
    "oral_note": "A focused question and answer for each student to prepare for the teacher's discussion.",
    "q": "Question",
    "a": "Model answer",
    "student": "Student",
    "chapter_sources": "Sources for this section",
    "src_cols": ["No.", "Source and publisher", "Link", "How it was used"],
    "variables_title": "Project variables",
    "objectives_title": "Objectives and Research Questions",
    "objectives_h": "Research objectives",
    "subq_h": "Sub-questions and who handles them",
    "limits_h": "Limitations of the study",
    "notes_title": "Supervisor notes",
    "accessed": "Date accessed",
    "disc_title": "AI Tool Use Disclosure (optional)",
    "disc_intro": "If your school or teacher asks for a disclosure about AI use, fill in this form honestly and submit it with the research. If it is not requested, keep it for yourselves.",
    "disc_fields": ["Tool used", "Purpose (ideas / organising sections / language review / other)",
                    "Parts where the tool was used", "How we verified the information and sources before using them"],
    "disc_pledge": "We confirm that we reviewed this research, verified its sources and take responsibility for everything in it, and that the tool did not replace our role as researchers.",
    "disc_sign": "Student signature",
    "curriculum_title": "Link to the curriculum",
    "outcomes_title": "Targeted learning outcomes",
    "cards": ["research questions", "documented sources", "words approx.", "team members"],
    "page_word": "Page",
    "of_word": "of",
    "oral_file": "Oral Discussion Guide",
    "oral_intro": "Use this guide to prepare before the assessment. Read your role and the model answers carefully and know exactly what you contributed. If the teacher asks about a teammate's axis, name that teammate clearly and say briefly what you know about it.",
    "roles_table": "Team Roles at a Glance",
    "role_col": "Research questions handled",
    "axes_done": "Research questions you handled",
    "contrib": "What you did in the research",
    "expected": "Questions the supervising teacher is likely to ask you",
    "ords": ORD_EN,
}


L_FR = {**L_EN, **{'republic': 'République Arabe d’Égypte', 'ministry': 'Ministère de l’Éducation', 'directorate': 'Direction de l’Éducation de {gov}', 'area': 'Administration éducative de {area}', 'school': 'École {school}', 'grade': '2e année secondaire – Baccalauréat égyptien', 'project': 'Projet de recherche', 'subject': 'Matière : {subject}', 'driving': 'La question principale', 'team': 'Nom de l’équipe', 'teacher': 'Professeur responsable', 'students': 'Membres de l’équipe', 'year': 'Année scolaire', 'tasks': 'Répartition des tâches', 'no': 'N°', 'axis_col': 'Question de recherche', 'student_col': 'Élève responsable', 'toc': 'Sommaire', 'intro': 'Introduction', 'axes_title': 'Questions de recherche', 'axis': 'Question {n}', 'owner': 'Élève responsable', 'applied': 'Partie pratique', 'conclusion': 'Conclusion et résultats', 'recs': 'Recommandations', 'refs': 'Références', 'oral': 'Guide de discussion orale', 'oral_note': 'Questions et réponses pour préparer la discussion.', 'q': 'Question', 'a': 'Réponse modèle', 'student': 'Élève', 'chapter_sources': 'Sources de cette partie', 'variables_title': 'Variables', 'objectives_title': 'Objectifs et questions', 'objectives_h': 'Objectifs de la recherche', 'subq_h': 'Questions et répartition', 'limits_h': 'Limites de l’étude', 'notes_title': 'Notes du professeur', 'accessed': 'Consulté le', 'disc_title': 'Déclaration d’usage de l’IA (facultatif)', 'disc_intro': 'Remplissez ce formulaire si l’école le demande.', 'disc_pledge': 'Nous avons vérifié ce travail et ses sources et nous en sommes responsables.', 'disc_sign': 'Signature', 'curriculum_title': 'Lien avec le programme', 'outcomes_title': 'Objectifs d’apprentissage', 'page_word': 'Page', 'of_word': 'sur', 'oral_file': 'Guide de discussion orale', 'oral_intro': 'Lisez votre rôle et les réponses modèles avant la discussion.', 'roles_table': 'Rôles de l’équipe', 'role_col': 'Questions traitées', 'axes_done': 'Vos questions', 'contrib': 'Votre travail', 'expected': 'Questions probables du professeur', 'src_cols': ['N°', 'Source et éditeur', 'Lien', 'Utilisation'], 'disc_fields': ['Outil utilisé', 'Objectif', 'Parties concernées', 'Comment nous avons vérifié'], 'cards': ['questions', 'sources', 'mots env.', 'élèves']},
        'ords': ['1', '2', '3', '4', '5']}


L_DE = {**L_EN, **{'republic': 'Arabische Republik Ägypten', 'ministry': 'Ministerium für Bildung', 'directorate': 'Bildungsdirektion {gov}', 'area': 'Bildungsverwaltung {area}', 'school': '{school} Schule', 'grade': '2. Sekundarstufe – Ägyptisches Baccalaureat', 'project': 'Forschungsprojekt', 'subject': 'Fach: {subject}', 'driving': 'Die Leitfrage', 'team': 'Teamname', 'teacher': 'Betreuende Lehrkraft', 'students': 'Teammitglieder', 'year': 'Schuljahr', 'tasks': 'Aufgabenverteilung', 'no': 'Nr.', 'axis_col': 'Forschungsfrage', 'student_col': 'Verantwortlich', 'toc': 'Inhalt', 'intro': 'Einleitung', 'axes_title': 'Forschungsfragen', 'axis': 'Frage {n}', 'owner': 'Verantwortlich', 'applied': 'Praktischer Teil', 'conclusion': 'Schluss und Ergebnisse', 'recs': 'Empfehlungen', 'refs': 'Quellen', 'oral': 'Leitfaden für das Gespräch', 'oral_note': 'Fragen und Antworten zur Vorbereitung.', 'q': 'Frage', 'a': 'Musterantwort', 'student': 'Schüler/in', 'chapter_sources': 'Quellen dieses Teils', 'variables_title': 'Variablen', 'objectives_title': 'Ziele und Fragen', 'objectives_h': 'Ziele der Forschung', 'subq_h': 'Fragen und Verteilung', 'limits_h': 'Grenzen der Arbeit', 'notes_title': 'Notizen der Lehrkraft', 'accessed': 'Abgerufen am', 'disc_title': 'Erklärung zur KI-Nutzung (freiwillig)', 'disc_intro': 'Bitte ausfüllen, wenn die Schule es verlangt.', 'disc_pledge': 'Wir haben die Arbeit und die Quellen geprüft und sind dafür verantwortlich.', 'disc_sign': 'Unterschrift', 'curriculum_title': 'Bezug zum Lehrplan', 'outcomes_title': 'Lernziele', 'page_word': 'Seite', 'of_word': 'von', 'oral_file': 'Leitfaden für das Gespräch', 'oral_intro': 'Lies deine Rolle und die Musterantworten vor dem Gespräch.', 'roles_table': 'Rollen im Team', 'role_col': 'Bearbeitete Fragen', 'axes_done': 'Deine Fragen', 'contrib': 'Deine Arbeit', 'expected': 'Mögliche Fragen der Lehrkraft', 'src_cols': ['Nr.', 'Quelle und Herausgeber', 'Link', 'Verwendung'], 'disc_fields': ['Verwendetes Werkzeug', 'Zweck', 'Betroffene Teile', 'Wie wir geprüft haben'], 'cards': ['Fragen', 'Quellen', 'Wörter ca.', 'Mitglieder']},
        'ords': ['1', '2', '3', '4', '5']}


def _lang_pack(info):
    rtl, L = _base_lang_pack(info)
    if len(info.get("students") or []) == 1:  # بحث فردي: لا ذكر للفريق
        L = dict(L)
        L["students"] = "إعداد الطالب" if rtl else {"fr": "Réalisé par", "de": "Erstellt von"}.get(info["lang"], "Prepared by")
        L["cards"] = list(L["cards"][:3]) + ["باحث" if rtl else {"fr": "élève", "de": "Person"}.get(info["lang"], "researcher")]
    return rtl, L


def _base_lang_pack(info):
    rtl = info["lang"] == "ar"
    return rtl, (L_AR if rtl else {"fr": L_FR, "de": L_DE}.get(info["lang"], L_EN))


def _clean(text) -> str:
    s = str(text or "")
    s = re.sub(r"\*\*|__", "", s)
    s = re.sub(r"^\s*#+\s*", "", s)
    s = re.sub(r"^\s*[\*\-•]\s+", "", s)
    return s.strip()


def _academic_year() -> str:
    d = datetime.date.today()
    return f"{d.year}/{d.year + 1}" if d.month >= 9 else f"{d.year - 1}/{d.year}"


import textwrap

CM_PT = 28.35  # نقطة لكل سنتيمتر


_GREEK = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "theta": "θ", "lambda": "λ",
          "mu": "μ", "pi": "π", "omega": "ω", "Delta": "Δ"}


def _pretty_eq(t: str) -> str:
    t = re.sub(r"(?<![A-Za-z])(" + "|".join(_GREEK) + r")(?![A-Za-z])", lambda m: _GREEK[m[1]], str(t))
    t = re.sub(r"sqrt\s*\(", "√(", t).replace("*", "×").replace("^2", "²").replace("^3", "³")
    return re.sub(r"_([0-9])", lambda m: "₀₁₂₃₄₅₆₇₈₉"[int(m[1])], t)


def _blocks(x) -> list:
    """يقبل الشكل القديم (قائمة نصوص) أو الجديد (قائمة كتل) ويرجع قائمة كتل."""
    if isinstance(x, dict):
        x = x.get("blocks") or x.get("paragraphs") or []
    if isinstance(x, str):
        x = [x]
    out = []
    for b in x or []:
        if isinstance(b, str):
            if b.strip():
                out.append({"type": "p", "text": b})
        elif isinstance(b, dict) and b.get("type"):
            out.append(b)
    return out


def _words(x) -> int:
    if isinstance(x, str):
        return len(x.split())
    if isinstance(x, dict):
        return sum(_words(v) for k, v in x.items() if k != "type")
    if isinstance(x, (list, tuple)):
        return sum(_words(i) for i in x)
    return 0


def _content_words(c: dict) -> int:
    if c.get("word_count"):
        return int(c["word_count"])
    return (_words(c.get("intro")) + sum(_words(a) for a in c.get("axes", []))
            + _words((c.get("applied") or {}).get("blocks") or (c.get("applied") or {}).get("paragraphs"))
            + _words(c.get("conclusion")) + _words(c.get("recommendations")))


def _get_sources(c: dict) -> list:
    """مصادر منظمة؛ ويحوّل الشكل القديم (قائمة نصوص references) إن وُجد."""
    if c.get("sources"):
        return c["sources"]
    return [{"n": i, "name": r, "org": "", "url": "", "use": ""}
            for i, r in enumerate(c.get("references", []), 1)]


def _used_sources(blocks) -> list:
    import re as _re
    text = " ".join(
        str(v) for b in _blocks(blocks) for v in (
            [b.get("text", ""), b.get("title", "")] + list(b.get("items", []))
            + list(b.get("steps", [])) + [c for r in b.get("rows", []) for c in r]))
    return sorted({int(n) for n in _re.findall(r"\[(\d{1,2})\]", text)})


def _est_lines(text, size_pt, width_pt, k):
    """تقدير متحفظ لعدد أسطر نص بمقاس معين (k = متوسط عرض الحرف بالنسبة للمقاس)."""
    cpl = max(6, int(width_pt / (k * size_pt)))
    return max(1, len(textwrap.wrap(_clean(text), width=cpl)))


def _word_cover_h(info, L, cb):
    """ارتفاع الغلاف المتوقع في Word (نقطة) عند مقاس أساسي cb."""
    k, W, kw = cb / 16.0, 470.0, 0.5

    def blk(text, size, line, before=0.0, after=0.0):
        return _est_lines(text, size, W, kw) * size * 1.2 * line + (before + after) * k

    h = blk(L["republic"], cb + 3, 1.3, 0, 2) + blk(L["ministry"], cb + 2, 1.3, 0, 2)
    h += blk(L["directorate"].format(gov=info["governorate"]), cb + 1, 1.3)
    h += blk(L["area"].format(area=info["area"]), cb + 1, 1.3, 0, 2)
    h += blk(L["school"].format(school=info["school"]), cb + 6, 1.3, 10, 2)
    h += blk(L["grade"], cb, 1.3, 2, 0)
    h += blk(L["project"], cb + 12, 1.6, 34, 0)
    h += blk(L["subject"].format(subject=info["subject_name"]), cb + 4, 1.3, 18, 3)
    h += blk(info["topic_title"], cb + 8, 1.3, 2, 12)
    h += blk(f"{L['driving']}: {info['question']}", cb, 1.25, 0, 22)
    h += blk(f"{L['team']}: {info['team_name']}", cb + 1, 1.25, 18, 3)
    h += blk(f"{L['teacher']}: {info['teacher']}", cb + 1, 1.25, 0, 3)
    h += blk(L["students"] + ":", cb + 1, 1.3, 0, 1)
    for i, n in enumerate(info["students"], 1):
        h += blk(f"{i}. {n}", cb, 1.2)
    h += blk(f"{L['year']}: 2026/2027", cb + 1, 1.3, 18, 0)
    return h


def _pick_word_cb(info, L) -> int:
    for cb in (16, 15, 14, 13, 12, 11, 10):
        if _word_cover_h(info, L, cb) <= 650:
            return cb
    return 10


def _word_table_h(info, L, fs, cb):
    kw = 0.5
    w_axis, w_stu = 11.2 * CM_PT - 12, 4.2 * CM_PT - 12
    line = fs * 1.2 * 1.2
    h = 1.6 * CM_PT
    for i, axis in enumerate(info["axes"]):
        stu = info["students"][info["assignments"][i]]
        n = max(_est_lines(axis, fs, w_axis, kw), _est_lines(stu, fs, w_stu, kw))
        h += max(3.4 * CM_PT, n * line + 8)
    h += (cb + 10) * 1.2 * 1.3 + 20          # عنوان الصفحة
    h += 2 * (cb * 1.2 * 1.3) + 28           # الفريق + العام الدراسي
    return h


def _pick_word_table_fs(info, L, cb) -> int:
    for fs in (17, 16, 15, 14, 13, 12, 11, 10):
        if _word_table_h(info, L, fs, cb) <= 690:
            return fs
    return 10


def _pdf_cover_scale(info, L, rtl) -> float:
    F, kw, W = (14.5, 0.5, 456.0) if rtl else (11.0, 0.56, 456.0)

    def est(sc):
        base = F * sc

        def blk(text, em, lh, mt=0.0, mb=0.0):
            size = base * em
            return _est_lines(text, size, W, kw) * size * lh + (mt + mb) * size

        h = blk(L["republic"], 1.12, 1.5) + blk(L["ministry"], 1.12, 1.5)
        h += blk(L["directorate"].format(gov=info["governorate"]), 1.0, 1.5)
        h += blk(L["area"].format(area=info["area"]), 1.0, 1.5)
        h += blk(L["school"].format(school=info["school"]), 1.5, 1.5, 0.5)
        h += blk(L["grade"], 1.0, 1.5)
        h += blk(L["project"], 2.3, 1.5, 0, 1.3)
        h += blk(L["subject"].format(subject=info["subject_name"]), 1.3, 1.5)
        h += blk(info["topic_title"], 1.75, 1.4, 0.15, 0.15)
        h += blk(f"{L['driving']}: {info['question']}", 1.0, 1.5, 0.5)
        h += 2 + 0.7 * base
        h += blk(f"{L['team']}: {info['team_name']}", 1.08, 1.5)
        h += blk(f"{L['teacher']}: {info['teacher']}", 1.08, 1.5)
        h += blk(L["students"], 1.08, 1.5)
        for i, n in enumerate(info["students"], 1):
            h += blk(f"{i}. {n}", 1.08, 1.5)
        h += blk(f"{L['year']}: 2026/2027", 1.1, 1.5, 0.7)
        return h * 0.3528  # مم

    for sc in (1.0, 0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.65, 0.6):
        if est(sc) <= 218:
            return sc
    return 0.55


def _pdf_table_scale(info, L, rtl) -> float:
    F, kw = (14.5, 0.5) if rtl else (11.0, 0.56)
    w_axis, w_stu = 456 * 0.62 - 24, 456 * 0.30 - 24

    def est(sc):
        fs = F * 1.1 * sc
        h = fs * 1.05 * 1.7 + 16
        for i, axis in enumerate(info["axes"]):
            stu = info["students"][info["assignments"][i]]
            n = max(_est_lines(axis, fs, w_axis, kw), _est_lines(stu, fs, w_stu, kw))
            h += max(27 / 0.3528, n * fs * 1.7 + 20)
        return h + 4.2 * F + 75  # العنوان + السطرين السفليين

    for sc in (1.0, 0.92, 0.85, 0.78, 0.7, 0.62, 0.55):
        if est(sc) <= 610:
            return sc
    return 0.5


def _axis_label(L, i):
    return L["axis"].format(ord=L["ords"][i], n=i + 1)


# ======================================================================
#                              Word (.docx)
# ======================================================================
def _fmt_run(run, font, size, bold=False, italic=False, color=None, rtl=False):
    r = run._r
    old = r.find(qn("w:rPr"))
    if old is not None:
        r.remove(old)
    rpr = OxmlElement("w:rPr")
    r.insert(0, rpr)
    rf = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(attr), font)
    rpr.append(rf)
    if bold:
        rpr.append(OxmlElement("w:b"))
        rpr.append(OxmlElement("w:bCs"))
    if italic:
        rpr.append(OxmlElement("w:i"))
        rpr.append(OxmlElement("w:iCs"))
    if color:
        c = OxmlElement("w:color")
        c.set(qn("w:val"), color)
        rpr.append(c)
    half = str(int(round(size * 2)))
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), half)
    rpr.append(sz)
    szcs = OxmlElement("w:szCs")
    szcs.set(qn("w:val"), half)
    rpr.append(szcs)
    if rtl:
        rpr.append(OxmlElement("w:rtl"))


def _fmt_par(p, rtl, align=None, before=0, after=6, line=1.3, first=0,
             keep_next=False, page_break=False, shade=None, border=None, outline=None):
    ppr = p._p.get_or_add_pPr()
    for ch in list(ppr):
        ppr.remove(ch)
    if keep_next:
        ppr.append(OxmlElement("w:keepNext"))
    if page_break:
        ppr.append(OxmlElement("w:pageBreakBefore"))
    if border:
        bdr = OxmlElement("w:pBdr")
        b = OxmlElement("w:bottom")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), "10")
        b.set(qn("w:space"), "4")
        b.set(qn("w:color"), border)
        bdr.append(b)
        ppr.append(bdr)
    if shade:
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), shade)
        ppr.append(shd)
    if rtl:
        ppr.append(OxmlElement("w:bidi"))
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:before"), str(int(before * 20)))
    sp.set(qn("w:after"), str(int(after * 20)))
    sp.set(qn("w:line"), str(int(240 * line)))
    sp.set(qn("w:lineRule"), "auto")
    ppr.append(sp)
    if first:
        ind = OxmlElement("w:ind")
        ind.set(qn("w:firstLine"), str(int(first)))
        ppr.append(ind)
    if align in ("both", "center"):   # "start" = بدون jc (يمين في RTL ويسار في LTR)
        jc = OxmlElement("w:jc")
        jc.set(qn("w:val"), align)
        ppr.append(jc)
    if outline is not None:           # مستوى العنوان لفهرس Word الحقيقي
        ol = OxmlElement("w:outlineLvl")
        ol.set(qn("w:val"), str(outline))
        ppr.append(ol)


def _add_field(p, instr, font, size, rtl):
    def run_with(child):
        r = p.add_run()
        r._r.append(child)
        _fmt_run(r, font, size, rtl=rtl)
        return r

    for kind in ("begin",):
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), kind)
        run_with(fc)
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    run_with(it)
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "separate")
    run_with(fc)
    r = p.add_run("1")
    _fmt_run(r, font, size, rtl=rtl)
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "end")
    run_with(fc)


def _shade_cell(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def _vcenter(cell):
    tcpr = cell._tc.get_or_add_tcPr()
    va = OxmlElement("w:vAlign")
    va.set(qn("w:val"), "center")
    tcpr.append(va)


def _bidi_table(table, rtl: bool):
    if rtl:
        bv = OxmlElement("w:bidiVisual")
        table._tbl.tblPr.insert_element_before(
            bv, "w:tblStyleRowBandSize", "w:tblStyleColBandSize", "w:tblW", "w:jc",
            "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd", "w:tblLayout",
            "w:tblCellMar", "w:tblLook")


def build_docx(info: dict, c: dict, path: str, scale: float = 1.0):
    rtl, L = _lang_pack(info)
    font = FONT_AR if rtl else FONT_EN
    body = max(12, min(20, int(round(16 * scale)))) if rtl else max(10, min(16, int(round(12 * scale))))
    doc = Document()
    doc.core_properties.title = info["topic_title"]
    doc.core_properties.author = info["school"]

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    sec.different_first_page_header_footer = True

    sect_pr = sec._sectPr
    # إطار الصفحات
    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "double")
        el.set(qn("w:sz"), "12")
        el.set(qn("w:space"), "24")
        el.set(qn("w:color"), NAVY)
        borders.append(el)
    pg_mar = sect_pr.find(qn("w:pgMar"))
    pg_mar.addnext(borders)
    if rtl:
        bidi = OxmlElement("w:bidi")
        grid = sect_pr.find(qn("w:docGrid"))
        if grid is not None:
            grid.addprevious(bidi)
        else:
            sect_pr.append(bidi)

    # رقم الصفحة في التذييل (الغلاف بدون رقم)
    fp = sec.footer.paragraphs[0]
    _fmt_par(fp, rtl, align="center", after=0)
    r1 = fp.add_run(L["page_word"] + " ")
    _fmt_run(r1, font, 11, rtl=rtl)
    _add_field(fp, "PAGE", font, 11, rtl)
    r2 = fp.add_run(" " + L["of_word"] + " ")
    _fmt_run(r2, font, 11, rtl=rtl)
    _add_field(fp, "NUMPAGES", font, 11, rtl)

    # ---- أدوات مساعدة ----
    def P(text="", size=body, bold=False, italic=False, color=None, align=None,
          before=0, after=6, line=1.3, first=0, container=None, **kw):
        p = (container or doc).add_paragraph()
        _fmt_par(p, rtl, align, before, after, line, first, **kw)
        if text:
            _fmt_run(p.add_run(_clean(text)), font, size, bold, italic, color, rtl)
        return p

    def PL(label, text, size=body, align=None, after=4, before=0):
        p = doc.add_paragraph()
        _fmt_par(p, rtl, align, before, after, 1.25)
        _fmt_run(p.add_run(f"{label}: "), font, size, True, False, NAVY, rtl)
        _fmt_run(p.add_run(_clean(text)), font, size, False, False, None, rtl)
        return p

    def H1(text, page_break=False, outline=0):
        P(text, size=body + 6, bold=True, color=NAVY, before=12, after=8,
          border=GOLD, keep_next=True, page_break=page_break, outline=outline)

    def H2(text, align=None):
        P(text, size=body + 1, bold=True, color=NAVY, before=10, after=3,
          keep_next=True, align=align)

    def body_pars(items):
        for t in items:
            P(t, align="both", first=340, after=6, line=1.35)

    students = info["students"]
    asg = info["assignments"]

    # ================= الغلاف (يملأ الصفحة دون أن يفيض) =================
    cb = _pick_word_cb(info, L)   # مقاس الغلاف يتكيف مع طول النصوص
    k = cb / 16.0                 # تقليص المسافات بنفس النسبة
    P(L["republic"], size=cb + 3, bold=True, color=NAVY, align="center", after=2 * k)
    P(L["ministry"], size=cb + 2, bold=True, color=NAVY, align="center", after=2 * k)
    P(L["directorate"].format(gov=info["governorate"]), size=cb + 1, align="center", after=0)
    P(L["area"].format(area=info["area"]), size=cb + 1, align="center", after=2 * k)
    P(L["school"].format(school=info["school"]), size=cb + 6, bold=True,
      color=GOLD, align="center", before=10 * k, after=2 * k)
    P(L["grade"], size=cb, align="center", before=2 * k, after=0)

    P(L["project"], size=cb + 12, bold=True, color="FFFFFF", align="center",
      before=34 * k, after=0, shade=NAVY, line=1.6)
    P(L["subject"].format(subject=info["subject_name"]), size=cb + 4, bold=True,
      color=GOLD, align="center", before=18 * k, after=3 * k)
    P(info["topic_title"], size=cb + 8, bold=True, color=NAVY, align="center",
      before=2 * k, after=12 * k, line=1.3)
    P(f"{L['driving']}: {info['question']}", size=cb, italic=True,
      align="center", after=22 * k, line=1.25)

    if info["team_name"]:
        PL(L["team"], info["team_name"], size=cb + 1, align="center", before=18 * k, after=3 * k)
    PL(L["teacher"], info["teacher"], size=cb + 1, align="center", after=3 * k)
    P(L["students"] + ":", size=cb + 1, bold=True, color=NAVY, align="center", after=1 * k)
    for i, name in enumerate(students, 1):
        P(f"{i}. {name}", size=cb, align="center", after=0, line=1.2)

    P(f"{L['year']}: {_academic_year()}", size=cb + 1, bold=True, color=NAVY,
      align="center", before=18 * k, after=0)

    # ================= صفحة جدول توزيع المهام (مستقلة، بحجم الصفحة، لا تفيض) =================
    P(L["tasks"], size=cb + 10, bold=True, color=NAVY, align="center", after=16,
      border=GOLD, keep_next=True, page_break=True)
    table = doc.add_table(rows=1 + len(info["axes"]), cols=3)
    table.style = "Table Grid"
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    if rtl:
        bv = OxmlElement("w:bidiVisual")
        tbl_pr.insert_element_before(
            bv, "w:tblStyleRowBandSize", "w:tblStyleColBandSize", "w:tblW", "w:jc",
            "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd", "w:tblLayout",
            "w:tblCellMar", "w:tblLook")
    widths = [Cm(1.2), Cm(11.2), Cm(4.2)]
    heads = [L["no"], L["axis_col"], L["student_col"]]
    small = _pick_word_table_fs(info, L, cb)   # مقاس خط الجدول يتكيف مع طول المحاور

    def set_row(row, cm):
        trpr = row._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))
        h = OxmlElement("w:trHeight")
        h.set(qn("w:val"), str(int(cm * 567)))
        h.set(qn("w:hRule"), "atLeast")
        trpr.append(h)

    def vcenter(cell):
        tcpr = cell._tc.get_or_add_tcPr()
        va = OxmlElement("w:vAlign")
        va.set(qn("w:val"), "center")
        tcpr.append(va)

    set_row(table.rows[0], 1.6)
    for ci, h in enumerate(heads):
        cell = table.rows[0].cells[ci]
        cell.width = widths[ci]
        _shade_cell(cell, NAVY)
        vcenter(cell)
        cp = cell.paragraphs[0]
        _fmt_par(cp, rtl, "center", 4, 4, 1.2)
        _fmt_run(cp.add_run(h), font, small, True, False, "FFFFFF", rtl)
    for ri, axis in enumerate(info["axes"], 1):
        set_row(table.rows[ri], 3.4)
        vals = [str(ri), axis, students[asg[ri - 1]]]
        for ci, v in enumerate(vals):
            cell = table.rows[ri].cells[ci]
            cell.width = widths[ci]
            if ri % 2 == 0:
                _shade_cell(cell, LIGHT)
            vcenter(cell)
            cp = cell.paragraphs[0]
            _fmt_par(cp, rtl, "center" if ci != 1 else None, 4, 4, 1.2)
            _fmt_run(cp.add_run(_clean(v)), font, small, ci == 0, False, None, rtl)

    if info["team_name"]:
        PL(L["team"], info["team_name"], size=cb, align="center", before=18, after=3)
    P(f"{L['year']}: {_academic_year()}", size=cb, bold=True, color=NAVY,
      align="center", before=2, after=0)

    # ---------- أدوات عرض الكتل (جداول، مربعات، مخططات) ----------
    sources = _get_sources(c)
    wc = _content_words(c)

    def make_table(headers, rows, widths_cm=None, size=None):
        size = size or (body - 3)
        ncols = len(headers)
        t = doc.add_table(rows=1 + len(rows), cols=ncols)
        t.style = "Table Grid"
        t.autofit = False
        _bidi_table(t, rtl)
        widths = [Cm(w) for w in (widths_cm or [16.6 / ncols] * ncols)]
        for ci, htxt in enumerate(headers):
            cell = t.rows[0].cells[ci]
            cell.width = widths[ci]
            _shade_cell(cell, NAVY)
            _vcenter(cell)
            cp = cell.paragraphs[0]
            _fmt_par(cp, rtl, "center", 3, 3, 1.15)
            _fmt_run(cp.add_run(_clean(htxt)), font, size, True, False, "FFFFFF", rtl)
        for ri, row in enumerate(rows, 1):
            for ci in range(ncols):
                v = row[ci] if ci < len(row) else ""
                cell = t.rows[ri].cells[ci]
                cell.width = widths[ci]
                if ri % 2 == 0:
                    _shade_cell(cell, LIGHT)
                _vcenter(cell)
                cp = cell.paragraphs[0]
                _fmt_par(cp, rtl, None, 3, 3, 1.15)
                _fmt_run(cp.add_run(_clean(v)), font, size, False, False, None, rtl)
        P("", after=4)

    def callout(title, text):
        t = doc.add_table(rows=1, cols=1)
        t.style = "Table Grid"
        t.autofit = False
        _bidi_table(t, rtl)
        cell = t.rows[0].cells[0]
        cell.width = Cm(16.6)
        _shade_cell(cell, "FBF6E9")
        cp = cell.paragraphs[0]
        _fmt_par(cp, rtl, None, 3, 2, 1.25)
        if title:
            _fmt_run(cp.add_run(_clean(title)), font, body, True, False, GOLD, rtl)
            p2 = cell.add_paragraph()
            _fmt_par(p2, rtl, "both", 0, 3, 1.3)
            _fmt_run(p2.add_run(_clean(text)), font, body - 1, False, False, None, rtl)
        else:
            _fmt_run(cp.add_run(_clean(text)), font, body - 1, False, False, None, rtl)
        P("", after=4)

    def flow(title, steps):
        if title:
            P(title, size=body - 1, bold=True, color=NAVY, align="center", after=2, keep_next=True)
        n = len(steps)
        t = doc.add_table(rows=1, cols=2 * n - 1)
        t.style = "Table Grid"
        t.autofit = False
        _bidi_table(t, rtl)
        arrow = "←" if rtl else "→"
        step_w = (16.6 - 0.9 * (n - 1)) / n
        for ci in range(2 * n - 1):
            cell = t.rows[0].cells[ci]
            is_step = ci % 2 == 0
            cell.width = Cm(step_w if is_step else 0.9)
            if is_step:
                _shade_cell(cell, LIGHT)
            _vcenter(cell)
            cp = cell.paragraphs[0]
            _fmt_par(cp, rtl, "center", 4, 4, 1.15)
            if is_step:
                _fmt_run(cp.add_run(_clean(steps[ci // 2])), font, body - 3, False, False, None, rtl)
            else:
                _fmt_run(cp.add_run(arrow), font, body, True, False, GOLD, rtl)
        P("", after=4)

    def cards(items):
        n = len(items)
        t = doc.add_table(rows=1, cols=n)
        t.style = "Table Grid"
        t.autofit = False
        _bidi_table(t, rtl)
        for ci, (num, label) in enumerate(items):
            cell = t.rows[0].cells[ci]
            cell.width = Cm(16.6 / n)
            _shade_cell(cell, LIGHT)
            _vcenter(cell)
            p1 = cell.paragraphs[0]
            _fmt_par(p1, rtl, "center", 4, 0, 1.1)
            _fmt_run(p1.add_run(str(num)), font, body + 8, True, False, GOLD, rtl)
            p2 = cell.add_paragraph()
            _fmt_par(p2, rtl, "center", 0, 4, 1.1)
            _fmt_run(p2.add_run(_clean(label)), font, body - 3, False, False, NAVY, rtl)
        P("", after=6)

    def render_blocks(blocks):
        for blk in _blocks(blocks):
            t = blk["type"]
            if t == "h":
                P(blk["text"], size=body + 1, bold=True, color=NAVY, before=8, after=3, keep_next=True,
                  outline=1)
            elif t == "p":
                P(blk["text"], align="both", first=340, after=6, line=1.35)
            elif t == "ul":
                for it in blk["items"]:
                    P("▪ " + it, align="both", after=2, line=1.3)
            elif t == "table":
                if blk.get("title"):
                    P(blk["title"], size=body - 1, bold=True, color=NAVY, align="center",
                      before=4, after=2, keep_next=True)
                make_table(blk["headers"], blk["rows"])
            elif t == "eq":
                ep = doc.add_paragraph()
                _fmt_par(ep, False, "center", 4, 4, 1.2, shade=LIGHT)
                _fmt_run(ep.add_run(_clean(_pretty_eq(blk["text"]))), "Times New Roman", body, False, False, None, False)
            elif t == "callout":
                callout(blk.get("title"), blk["text"])
            elif t == "flow":
                flow(blk.get("title"), blk["steps"])

    # ================= الفهرس (حقل Word حقيقي يتحدّث بأرقام الصفحات) =================
    target = int(info.get("pages") or 25)
    title_pages = False  # صفحات العناوين المنفصلة تترك فراغاً
    applied_title = c["applied"]["title"] or L["applied"]
    toc_entries = [L["intro"], L["objectives_title"]]
    toc_entries += [f"{_axis_label(L, i)}: {_clean(a_)}"[:110] for i, a_ in enumerate(info["axes"])]
    toc_entries += [applied_title, L["conclusion"], L["refs"]]

    def fld(par, kind, instr=None):
        r = par.add_run()
        if instr is None:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = instr
        r._r.append(el)

    H1(L["toc"], page_break=True, outline=None)
    for k, text in enumerate(toc_entries):
        tp = doc.add_paragraph()
        _fmt_par(tp, rtl, None, 0, 4, 1.3)
        if k == 0:
            fld(tp, "begin")
            fld(tp, None, ' TOC \\o "1-2" \\h \\z \\u ')
            fld(tp, "separate")
        _fmt_run(tp.add_run(f"{k + 1}. {text}"), font, body, k < 2 or k >= len(toc_entries) - 3, False, None, rtl)
        if k == len(toc_entries) - 1:
            fld(tp, "end")
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    doc.settings.element.append(upd)

    # ================= المقدمة =================
    H1(L["intro"], page_break=True)
    cards([(str(len(info["axes"])), L["cards"][0]), (str(len(sources)), L["cards"][1]),
           (f"{wc:,}", L["cards"][2]), (str(len(students)), L["cards"][3])])
    render_blocks(c["intro"])
    if info.get("curriculum"):
        callout(L["curriculum_title"], info["curriculum"])
    if info.get("outcomes"):
        callout(L["outcomes_title"], info["outcomes"])

    # ================= الأهداف والأسئلة =================
    H1(L["objectives_title"], page_break=True)
    callout(L["driving"], info["question"])
    if info.get("variables"):
        callout(L["variables_title"], info["variables"])
    P(L["subq_h"], size=body + 1, bold=True, color=NAVY, before=6, after=3, keep_next=True, outline=1)
    for i, a_ in enumerate(info["axes"]):
        P(f"▪ {_axis_label(L, i)}: {_clean(a_)} — {students[asg[i]]}", align="both", after=3, line=1.3)
    if c.get("objectives"):
        P(L["objectives_h"], size=body + 1, bold=True, color=NAVY, before=8, after=3, keep_next=True, outline=1)
        for o_ in c["objectives"]:
            P("▪ " + o_, align="both", after=3, line=1.3)

    # ================= المحاور: كل محور يبدأ في صفحة جديدة =================
    for i, axis in enumerate(info["axes"]):
        label = f"{_axis_label(L, i)}: {_clean(axis)}"
        used = _used_sources(c["axes"][i])
        if title_pages:
            P(_axis_label(L, i), size=body + 14, bold=True, color=GOLD, align="center",
              before=150, after=6, page_break=True)
            P(_clean(axis), size=body + 7, bold=True, color=NAVY, align="center", after=14, line=1.4,
              border=GOLD, outline=0)
            P(f"{L['owner']}: {students[asg[i]]}", size=body + 2, align="center", after=4)
            if used:
                P(f"{L['chapter_sources']}: " + " ".join(f"[{n}]" for n in used),
                  size=body - 2, align="center", after=0)
            P(label, size=body, bold=True, color=NAVY, after=6, border=GOLD, keep_next=True)
        else:
            P(label, size=body + 2, bold=True, color=NAVY, after=4, border=GOLD,
              outline=0, keep_next=True, page_break=True)
            PL(L["owner"], students[asg[i]], size=body - 1, after=3)
            if used:
                PL(L["chapter_sources"], " ".join(f"[{n}]" for n in used), size=body - 2, after=3)
        render_blocks(c["axes"][i])

    # ================= التطبيقي والخاتمة والمراجع =================
    H1(applied_title, page_break=True)
    render_blocks((c.get("applied") or {}).get("blocks") or (c.get("applied") or {}).get("paragraphs"))

    H1(L["conclusion"], page_break=True)
    render_blocks(c["conclusion"])
    if c.get("limitations"):
        P(L["limits_h"], size=body + 1, bold=True, color=NAVY, before=8, after=3, keep_next=True, outline=1)
        for x_ in c["limitations"]:
            P("▪ " + x_, align="both", after=3, line=1.3)
    P(L["recs"], size=body + 1, bold=True, color=NAVY, before=8, after=3, keep_next=True, outline=1)
    for i, r in enumerate(c["recommendations"], 1):
        P(f"{i}. {r}", align="both", after=3, line=1.3)

    H1(L["refs"], page_break=True)
    make_table(
        L["src_cols"],
        [[str(x["n"]), _clean(x["name"]) + (" — " + _clean(x["org"]) if x.get("org") else ""),
          (x.get("url") or "—") + (f" ({L['accessed']}: {x['accessed']})" if x.get("accessed") and x.get("url") else ""),
          x.get("use", "")] for x in sources],
        widths_cm=[1.2, 6.2, 4.8, 4.4], size=body - 4,
    )

    doc.save(path)


# ======================================================================
#                                PDF
# ======================================================================
_CSS = """
@page { size: A4; margin: 13mm 13mm 18mm 13mm; padding: 9mm 11mm;
        border: 2.2pt double #1F3A5F;
        @bottom-center { content: counter(page); font-size: 11pt; color: #555; } }
@page :first { @bottom-center { content: none; } }
body { margin: 0; color: #1b1b1b; }
body.ar { font-family: 'Amiri', 'Noto Naskh Arabic', 'Noto Sans Arabic', serif;
          font-size: 14.5pt; line-height: 1.85; direction: rtl; }
body.en { font-family: 'Noto Serif', 'DejaVu Serif', serif;
          font-size: 11pt; line-height: 1.6; direction: ltr; }
p { text-align: justify; margin: 0 0 .55em; text-indent: 1.3em; orphans: 3; widows: 3; }
h1 { color: #1F3A5F; font-size: 1.45em; margin: .9em 0 .5em; padding-bottom: .15em;
     border-bottom: 1.6pt solid #B08D3C; break-after: avoid; }
h2 { color: #1F3A5F; font-size: 1.08em; margin: .8em 0 .2em; break-after: avoid; }
h1.pb { margin-top: .9em; }
.owner { color: #B08D3C; font-weight: bold; text-indent: 0; margin-bottom: .3em; }
.center { text-align: center; text-indent: 0; }
.cover { text-align: center; break-after: page; }
.cover p { text-align: center; text-indent: 0; margin: 0; line-height: 1.5; }
.cover .gov { font-weight: bold; color: #1F3A5F; }
.cover .school { font-size: 1.25em; font-weight: bold; color: #B08D3C; margin-top: .2em; }
.cover .title-box { background: #1F3A5F; color: #fff; font-size: 2em; font-weight: bold;
                    padding: .25em 0; margin: 1.1em 0 .5em; border-radius: 4pt; }
.cover .subject { font-size: 1.2em; font-weight: bold; color: #B08D3C; margin-top: .4em; }
.cover .topic { font-size: 1.5em; font-weight: bold; color: #1F3A5F; margin: .1em 0 .2em; line-height: 1.35; }
.cover .driving { font-style: italic; font-size: .92em; margin-bottom: .6em; }
.cover .lbl { font-weight: bold; color: #1F3A5F; }
table.tasks { width: 100%; border-collapse: collapse; margin: .4em 0; font-size: .82em; line-height: 1.4; }
table.tasks th { background: #1F3A5F; color: #fff; padding: 3pt 5pt; border: .6pt solid #1F3A5F; }
table.tasks td { border: .6pt solid #8a93a0; padding: 3pt 6pt; text-align: start; }
table.tasks td.c { text-align: center; width: 8%; }
table.tasks tr:nth-child(even) td { background: #E8EEF5; }
.tasks-page h1 { margin-top: 0; }
.tasks-page table.tasks { font-size: 1em; line-height: 1.7; }
.tasks-page table.tasks th { padding: 6pt 8pt; }
.tasks-page table.tasks td { padding: 8pt 10pt; }
.toc ul { list-style: none; margin: 0; padding: 0; }
.toc li { margin: .4em 0; font-weight: bold; }
.toc a { color: inherit; text-decoration: none; display: block; }
.toc a::after { content: leader('.') target-counter(attr(href), page); }
.qa { background: #F3F6FA; border: .6pt solid #c9d3e0; border-radius: 4pt;
      padding: 5pt 8pt; margin-bottom: .6em; break-inside: auto; }
.qa p { text-indent: 0; margin: 0 0 .25em; }
.refs p, .recs p { text-indent: 0; margin-bottom: .25em; }
.cover { display: flex; flex-direction: column; justify-content: space-between; height: 236mm; }
.cover .gov { font-size: 1.12em; }
.cover .school { font-size: 1.5em; margin-top: .5em; }
.cover .title-box { font-size: 2.3em; padding: .35em 0; margin: 0 0 .6em; }
.cover .subject { font-size: 1.3em; }
.cover .topic { font-size: 1.75em; line-height: 1.4; margin: .15em 0; }
.cover .driving { font-size: 1em; margin-top: .5em; }
.cover p.rule { width: 40%; height: 2pt; background: #B08D3C; margin: 0 auto .7em; }
.cover .c-bot p { font-size: 1.08em; }
.cover .c-bot .year { margin-top: .7em; font-size: 1.1em; }
.tasks-page h1 { text-align: center; font-size: 1.9em; margin: 0 0 .9em; }
.tasks-page table.tasks { font-size: 1.1em; line-height: 1.7; table-layout: fixed; }
.tasks-page table.tasks th { padding: 8pt; font-size: 1.05em; }
.tasks-page table.tasks td { padding: 10pt 12pt; height: 34mm; vertical-align: middle; }
.tasks-page p.foot { text-align: center; text-indent: 0; margin: .9em 0 0; }
p.eq { text-align: center; text-indent: 0; direction: ltr; unicode-bidi: isolate; margin: .5em 0;
       font-family: 'DejaVu Serif', 'Noto Serif', serif; font-size: .95em; background: #F3F6FA; padding: 3pt 0; }
h3.sub { color: #1F3A5F; font-size: 1.06em; margin: .7em 0 .15em; break-after: avoid; }
ul.bl { margin: .2em 0 .5em; padding: 0 1.4em; }
ul.bl li { margin: .15em 0; text-align: justify; }
p.tcap { text-indent: 0; text-align: center; font-weight: bold; color: #1F3A5F; margin: .5em 0 .15em; break-after: avoid; }
table.dt { width: 100%; border-collapse: collapse; margin: .2em 0 .7em; font-size: .88em; line-height: 1.5; break-inside: auto; }
table.dt th { background: #1F3A5F; color: #fff; padding: 4pt 6pt; border: .6pt solid #1F3A5F; text-align: center; }
table.dt td { border: .6pt solid #8a93a0; padding: 4pt 6pt; vertical-align: middle; text-align: start; }
table.dt tr:nth-child(even) td { background: #E8EEF5; }
div.callout { background: #FBF6E9; border: .8pt solid #B08D3C; border-radius: 4pt; padding: 5pt 9pt; margin: .5em 0 .8em; break-inside: avoid; }
.axl { font-weight: bold; color: #1F3A5F; }
div.callout p.ct { color: #B08D3C; font-weight: bold; margin: 0 0 .15em; text-indent: 0; }
div.callout p { text-indent: 0; margin: 0; }
table.flow { width: 100%; border-collapse: separate; border-spacing: 0; margin: .2em 0 .7em; break-inside: auto; }
table.flow td.st { background: #E8EEF5; border: .8pt solid #1F3A5F; border-radius: 4pt; padding: 5pt 6pt; text-align: center; font-size: .88em; line-height: 1.5; }
table.flow td.ar { width: 6%; text-align: center; color: #B08D3C; font-weight: bold; font-size: 1.3em; }
table.cards { width: 100%; border-collapse: separate; border-spacing: 6pt 0; margin: .2em 0 .8em; }
table.cards td { background: #E8EEF5; border-radius: 5pt; text-align: center; padding: 6pt 2pt; width: 25%; line-height: 1.4; }
table.cards td b { display: block; color: #B08D3C; font-size: 1.5em; }
table.cards td span { color: #1F3A5F; font-size: .8em; }
.chap { break-inside: avoid; margin-bottom: .2em; }
.chap h2 { margin-bottom: .1em; }
p.srcs { text-indent: 0; font-size: .82em; color: #555; margin: 0 0 .4em; }
.sec { margin-top: .9em; }
.axbody { margin-top: .9em; }
.chtitle { break-before: page; display: flex; flex-direction: column; justify-content: center; align-items: center;
           height: 228mm; text-align: center; }
.chtitle p.num { font-size: 26pt; color: #B08D3C; font-weight: bold; margin: 0; text-indent: 0; }
.chtitle h2 { font-size: 19pt; color: #1F3A5F; margin: .4em 6mm .6em; line-height: 1.5; border: none; }
.chtitle p.who { font-size: 15pt; text-indent: 0; text-align: center; margin: .2em 0; }
.chtitle p.srcs2 { font-size: 11pt; color: #555; text-indent: 0; text-align: center; margin-top: 1em; }
.chtitle .bar { width: 40%; height: 2pt; background: #B08D3C; margin: .6em 0; }
.notes { break-before: page; height: 228mm; font-size: 12pt; }
.notes h1 { font-size: 18pt; text-align: center; }
.notes .ln { border-bottom: .6pt solid #b9b9b9; height: 11mm; }
.toc { font-size: 12pt; line-height: 1.65; }
.toc li { margin: .18em 0; font-weight: normal; }
.toc li.l1 { font-weight: bold; margin-top: .45em; }
.toc li.l2 { font-size: 11pt; }
.tasks-page, .toc, .sec, .axbody { break-before: page; }
.tasks-page, .toc { break-inside: avoid; }
.tasks-page h1 { margin-bottom: .5em; }
.tasks-page table.tasks { break-inside: avoid; font-size: 1em; line-height: 1.5; }
.tasks-page table.tasks td { padding: 6pt 8pt; height: 22mm; }
table.dt:not(.refs-t), table.flow { break-inside: avoid; }
tr { break-inside: avoid; }
.toc { font-size: 11pt; line-height: 1.45; }
.toc li.l2 { font-size: 10pt; margin: .08em 0; }
.rtl .toc li.l2 { margin-right: 1.6em; }
.ltr .toc li.l2 { margin-left: 1.6em; }
"""


def _footer_css(rtl: bool, first: bool) -> str:
    w1, w2 = ("صفحة", "من") if rtl else ("Page", "of")
    rule = f'@bottom-center {{ content: "{w1} " counter(page) " {w2} " counter(pages); }}'
    css = f"@page {{ {rule} }}\n"
    if first:
        css += f"@page :first {{ {rule} }}\n"
    return css


def _blocks_html(blocks, rtl: bool, prefix: str = "", heads=None) -> str:
    arrow = "←" if rtl else "→"
    out = []
    for b in _blocks(blocks):
        t = b.get("type")
        if t == "h":
            if heads is not None:
                hid = f"{prefix}-h{len(heads) + 1}"
                heads.append((hid, b["text"]))
                out.append(f"<h3 class='sub' id='{hid}'>{_h(b['text'])}</h3>")
            else:
                out.append(f"<h3 class='sub'>{_h(b['text'])}</h3>")
        elif t == "p":
            out.append(f"<p>{_h(b['text'])}</p>")
        elif t == "ul":
            out.append("<ul class='bl'>" + "".join(f"<li>{_h(i)}</li>" for i in b["items"]) + "</ul>")
        elif t == "table":
            cap = f"<p class='tcap'>{_h(b['title'])}</p>" if b.get("title") else ""
            head = "".join(f"<th>{_h(x)}</th>" for x in b["headers"])
            rows = "".join("<tr>" + "".join(f"<td>{_h(x)}</td>" for x in r) + "</tr>" for r in b["rows"])
            out.append(f"{cap}<table class='dt'><tr>{head}</tr>{rows}</table>")
        elif t == "eq":
            out.append(f"<p class='eq' dir='ltr'>{_h(_pretty_eq(b['text']))}</p>")
        elif t == "callout":
            ttl = f"<p class='ct'>{_h(b['title'])}</p>" if b.get("title") else ""
            out.append(f"<div class='callout'>{ttl}<p>{_h(b['text'])}</p></div>")
        elif t == "flow":
            cap = f"<p class='tcap'>{_h(b['title'])}</p>" if b.get("title") else ""
            cells = f"<td class='ar'>{arrow}</td>".join(f"<td class='st'>{_h(x)}</td>" for x in b["steps"])
            out.append(f"{cap}<table class='flow'><tr>{cells}</tr></table>")
    return "".join(out)


def _h(x) -> str:
    return html.escape(_clean(x))


def _paras_html(items) -> str:
    return "".join(f"<p>{_h(t)}</p>" for t in items)


def _scale_params(z: float):
    """z من 0 إلى 1 -> (مقياس الخط، تباعد الأسطر)."""
    return 0.62 + 0.76 * z, 1.55 + 0.35 * z


def _scale_css(rtl: bool, z: float) -> str:
    sc, lh = _scale_params(z)
    F = 14.5 if rtl else 11.0
    cls = "ar" if rtl else "en"
    return f"body.{cls} {{ font-size: {F * sc:.2f}pt; line-height: {lh:.2f}; }}\n"


def _page_fill(page) -> float:
    """نسبة ارتفاع الصفحة المستخدمة فعلياً (حتى آخر سطر)."""
    box = page._page_box
    body = next(b for b in box.children if type(b).__name__ == "BlockBox")
    last = max((b.position_y + b.height for b in body.descendants()
                if type(b).__name__ in ("LineBox", "TableCellBox")), default=body.position_y)
    return min(1.0, (last - body.position_y) / box.height)


def _team_p(info, L, cls):
    if not info["team_name"]:
        return ""
    return f'<p class="{cls}"><span class="lbl">{_h(L["team"])}:</span> {_h(info["team_name"])}</p>'


def _team_inline(info, L):
    if not info["team_name"]:
        return ""
    return f"<b>{_h(L['team'])}:</b> {_h(info['team_name'])} &nbsp;|&nbsp; "


def _fit_pages(render, target: int, fill=None):
    """أكبر خط مقروء لا يتجاوز العدد المطلوب، ثم صفحات ملاحظات لإكمال العدد بالظبط."""
    for relax in (False, True):
        lo, hi = 0.15, 1.0
        d = render(lo, 0, relax)
        if len(d.pages) <= target:
            break
    z = lo
    if len(d.pages) <= target:
        for _ in range(9):
            mid = (z + hi) / 2
            t = render(mid, 0, relax)
            if len(t.pages) <= target:
                z, d = mid, t
            else:
                hi = mid
    # جرّب خطوطاً أصغر قليلاً واختر الأقل في الصفحات شبه الفاضية (والملاحظات)
    fill = fill or _page_fill

    def cost(doc):
        return sum(fill(p) < 0.2 for p in doc.pages[1:]) + max(0, target - len(doc.pages))

    if len(d.pages) <= target and cost(d):
        best, chosen = cost(d), z
        for f in (0.97, 0.93, 0.89, 0.84, 0.79, 0.73, 0.66):
            zz = max(0.15, z * f)
            t = render(zz, 0, relax)
            if len(t.pages) <= target and cost(t) < best:
                best, chosen, d = cost(t), zz, t
                if not best:
                    break
        z = chosen
    notes = max(0, target - len(d.pages))
    if notes:
        d = render(z, notes, relax)
    return d, z, notes, relax


def build_pdf(info: dict, c: dict, path: str) -> dict:
    """يبني PDF البحث ويضبط حجم الخط ليطلع بعدد الصفحات المطلوب (25 أو 16) بالضبط."""
    from weasyprint import HTML  # استيراد متأخر حتى لا يتعطل البوت إن غابت المكتبات

    rtl, L = _lang_pack(info)
    F = 14.5 if rtl else 11.0
    target = int(info.get("pages") or 25)
    title_pages = False  # صفحات العناوين المنفصلة تترك فراغاً
    students, asg = info["students"], info["assignments"]
    applied_title = c["applied"]["title"] or L["applied"]
    sources = _get_sources(c)
    wc = _content_words(c)

    rows = "".join(
        f"<tr><td class='c'>{i + 1}</td><td>{_h(a)}</td><td>{_h(students[asg[i]])}</td></tr>"
        for i, a in enumerate(info["axes"])
    )
    student_list = "<br>".join(f"{i}. {_h(s)}" for i, s in enumerate(students, 1))

    cover_pt = round(F * _pdf_cover_scale(info, L, rtl), 2)
    table_pt = round(F * 1.1 * _pdf_table_scale(info, L, rtl), 2)
    cover = f"""
<section class="cover" style="font-size:{cover_pt}pt">
  <div class="c-top">
    <p class="gov">{_h(L['republic'])}</p>
    <p class="gov">{_h(L['ministry'])}</p>
    <p>{_h(L['directorate'].format(gov=info['governorate']))}</p>
    <p>{_h(L['area'].format(area=info['area']))}</p>
    <p class="school">{_h(L['school'].format(school=info['school']))}</p>
    <p>{_h(L['grade'])}</p>
  </div>
  <div class="c-mid">
    <p class="title-box">{_h(L['project'])}</p>
    <p class="subject">{_h(L['subject'].format(subject=info['subject_name']))}</p>
    <p class="topic">{_h(info['topic_title'])}</p>
    <p class="driving">{_h(L['driving'])}: {_h(info['question'])}</p>
  </div>
  <div class="c-bot">
    <p class="rule"></p>
    {_team_p(info, L, "")}
    <p><span class="lbl">{_h(L['teacher'])}:</span> {_h(info['teacher'])}</p>
    <p><span class="lbl">{_h(L['students'])}:</span><br>{student_list}</p>
    <p class="lbl year">{_h(L['year'])}: {_academic_year()}</p>
  </div>
</section>"""

    tasks_page = f"""
<section class="tasks-page" style="font-size:{F}pt">
  <h1>{_h(L['tasks'])}</h1>
  <table class="tasks" style="font-size:{table_pt}pt">
    <colgroup><col style="width:8%"><col style="width:62%"><col style="width:30%"></colgroup>
    <tr><th>{_h(L['no'])}</th><th>{_h(L['axis_col'])}</th><th>{_h(L['student_col'])}</th></tr>
    {rows}
  </table>
  {_team_p(info, L, "foot")}
  <p class="foot lbl">{_h(L['year'])}: {_academic_year()}</p>
</section>"""

    # ---------- المتن (نجمع العناوين الفرعية للفهرس) ----------
    toc = []  # (المستوى، المعرّف، النص)
    heads_intro, heads_applied, heads_concl = [], [], []
    cards = "".join(
        f"<td><b>{v}</b><span>{_h(lbl)}</span></td>"
        for v, lbl in zip((len(info["axes"]), len(sources), f"{wc:,}", len(students)), L["cards"])
    )
    curriculum = ""
    if info.get("curriculum"):
        curriculum += (f"<div class='callout'><p class='ct'>{_h(L['curriculum_title'])}</p>"
                       f"<p>{_h(info['curriculum'])}</p></div>")
    if info.get("outcomes"):
        curriculum += (f"<div class='callout'><p class='ct'>{_h(L['outcomes_title'])}</p>"
                       f"<p>{_h(info['outcomes'])}</p></div>")
    intro_html = (f"<section class='sec' id='intro'><h1>{_h(L['intro'])}</h1>"
                  f"<table class='cards'><tr>{cards}</tr></table>"
                  f"{_blocks_html(c['intro'], rtl, 'in', heads_intro)}{curriculum}</section>")
    toc.append((1, "intro", L["intro"]))
    toc += [(2, i, t) for i, t in heads_intro]

    objs = c.get("objectives") or []
    subq = "".join(
        f"<li><div class='axl'>{_h(_axis_label(L, i))}</div>{_h(a)} — <i>{_h(students[asg[i]])}</i></li>"
        for i, a in enumerate(info["axes"])
    )
    vars_html = (f"<div class='callout'><p class='ct'>{_h(L['variables_title'])}</p>"
                 f"<p>{_h(info['variables'])}</p></div>") if info.get("variables") else ""
    objs_html = (f"<h3 class='sub'>{_h(L['objectives_h'])}</h3><ul class='bl'>"
                 + "".join(f"<li>{_h(o)}</li>" for o in objs) + "</ul>") if objs else ""
    obj_html = (f"<section class='sec' id='objs'><h1>{_h(L['objectives_title'])}</h1>"
                f"<div class='callout'><p class='ct'>{_h(L['driving'])}</p><p>{_h(info['question'])}</p></div>"
                f"{vars_html}"
                f"<h3 class='sub'>{_h(L['subq_h'])}</h3><ul class='bl'>{subq}</ul>"
                f"{objs_html}</section>")
    toc.append((1, "objs", L["objectives_title"]))

    axes_html = ""
    for i, axis in enumerate(info["axes"]):
        heads = []
        used = _used_sources(c["axes"][i])
        srcs_txt = " ".join(f"[{n}]" for n in used)
        body_html = _blocks_html(c["axes"][i], rtl, f"ax{i + 1}", heads)
        label = f"{_axis_label(L, i)}: {axis}"
        if title_pages:
            axes_html += (
                f"<section class='chtitle' id='ax{i + 1}'><p class='num'>{_h(_axis_label(L, i))}</p>"
                f"<div class='bar'></div><h2>{_h(axis)}</h2>"
                f"<p class='who'><b>{_h(L['owner'])}:</b> {_h(students[asg[i]])}</p>"
                + (f"<p class='srcs2'>{_h(L['chapter_sources'])}: {srcs_txt}</p>" if used else "")
                + f"</section><div class='axbody'>{body_html}</div>"
            )
        else:
            srcs = f"<p class='srcs'>{_h(L['chapter_sources'])}: {srcs_txt}</p>" if used else ""
            axes_html += (
                f"<div class='axbody'><div class='chap'><h2 id='ax{i + 1}'>{_h(label)}</h2>"
                f"<p class='owner'>{_h(L['owner'])}: {_h(students[asg[i]])}</p>{srcs}</div>{body_html}</div>"
            )
        toc.append((1, f"ax{i + 1}", label[:110]))
        toc += [(2, hid, t) for hid, t in heads]

    applied_blocks = (c.get("applied") or {}).get("blocks") or (c.get("applied") or {}).get("paragraphs")
    applied_html = (f"<section class='sec' id='applied'><h1>{_h(applied_title)}</h1>"
                    f"{_blocks_html(applied_blocks, rtl, 'ap', heads_applied)}</section>")
    toc.append((1, "applied", applied_title))
    toc += [(2, i, t) for i, t in heads_applied]

    limits = c.get("limitations") or []
    limits_html = (f"<h3 class='sub' id='limits'>{_h(L['limits_h'])}</h3><ul class='bl'>"
                   + "".join(f"<li>{_h(x)}</li>" for x in limits) + "</ul>") if limits else ""
    recs = "".join(f"<p>{i}. {_h(r)}</p>" for i, r in enumerate(c["recommendations"], 1))
    concl_html = (f"<section class='sec' id='concl'><h1>{_h(L['conclusion'])}</h1>"
                  f"{_blocks_html(c['conclusion'], rtl, 'cn', heads_concl)}{limits_html}"
                  f"<h3 class='sub' id='recs'>{_h(L['recs'])}</h3><div class='recs'>{recs}</div></section>")
    toc.append((1, "concl", L["conclusion"]))
    toc += [(2, i, t) for i, t in heads_concl]
    if limits:
        toc.append((2, "limits", L["limits_h"]))
    toc.append((2, "recs", L["recs"]))

    src_rows = "".join(
        f"<tr><td>{_h(x['n'])}</td><td>{_h(x['name'])}"
        + (f"<br><small>{_h(x['org'])}</small>" if x.get("org") else "")
        + f"</td><td dir='ltr'>{_h(x['url']) if x.get('url') else '—'}"
        + (f"<br><small>{_h(L['accessed'])}: {_h(x['accessed'])}</small>" if x.get("accessed") and x.get("url") else "")
        + f"</td><td>{_h(x.get('use', ''))}</td></tr>"
        for x in sources
    )
    src_head = "".join(f"<th>{_h(t)}</th>" for t in L["src_cols"])
    refs_html = (f"<section class='sec' id='refs'><h1>{_h(L['refs'])}</h1>"
                 f"<table class='dt refs-t'><tr>{src_head}</tr>{src_rows}</table></section>")
    toc.append((1, "refs", L["refs"]))

    if len(toc) > 30:
        toc = [t for t in toc if t[0] == 1]
    toc_items = "".join(
        f"<li class='l{lvl}'><a href='#{hid}'>{_h(text)}</a></li>" for lvl, hid, text in toc
    )
    toc_html = f"<section class='toc'><h1 class='pb'>{_h(L['toc'])}</h1><ul>{toc_items}</ul></section>"

    def notes_html(n: int) -> str:
        lines = "<div class='ln'></div>" * 18
        return "".join(f"<section class='notes'><h1>{_h(L['notes_title'])}</h1>{lines}</section>"
                       for _ in range(n))

    def make_html(z: float, notes: int) -> str:
        return f"""<!DOCTYPE html>
<html lang="{'ar' if rtl else 'en'}" dir="{'rtl' if rtl else 'ltr'}">
<head><meta charset="utf-8"><title>{_h(info['topic_title'])}</title><style>{_CSS}{_footer_css(rtl, False)}{_scale_css(rtl, z)}</style></head>
<body class="{'ar rtl' if rtl else 'en ltr'}">
{cover}
{tasks_page}
{toc_html}
{intro_html}
{obj_html}
{axes_html}
{applied_html}
{concl_html}
{refs_html}
{notes_html(notes)}
</body></html>"""

    # ---------- ضبط عدد الصفحات ----------
    # relax: يُستخدم فقط لو المحتوى لا يتسع، فتُلغى فواصل الأهداف/التطبيقي/الخاتمة
    def render(z: float, notes: int = 0, relax: bool = False):
        html = make_html(z, notes)
        if relax:
            html = html.replace("</style>", "#objs, #applied, #concl { break-before: auto; }</style>", 1)
        return HTML(string=html).render()

    doc_obj, z, notes, relax = _fit_pages(render, target)
    fills = [_page_fill(p) for p in doc_obj.pages[1:]]  # بدون الغلاف
    doc_obj.write_pdf(path)
    pages = len(doc_obj.pages)
    sc, _ = _scale_params(z)
    return {"pages": pages, "target": target, "z": z, "scale": sc, "notes": notes,
            "min_fill": round(min(fills, default=1.0), 2)}


# ======================================================================
#                  PDF دليل المناقشة الشفوية (ملف مستقل)
# ======================================================================
_CSS_ORAL = """
tr { break-inside: avoid; }
@page :first { @bottom-center { content: counter(page); } }
.otitle { background: #1F3A5F; color: #fff; text-align: center; font-size: 1.7em;
          font-weight: bold; padding: .3em; border-radius: 4pt; text-indent: 0; margin: 0 0 .4em; }
.ometa { text-align: center; text-indent: 0; margin: 0; line-height: 1.5; }
.ometa b { color: #1F3A5F; }
.ointro { background: #FBF6E9; border: .6pt solid #B08D3C; border-radius: 4pt;
          padding: 5pt 9pt; margin: .7em 0; text-indent: 0; }
h2.stu { background: #1F3A5F; color: #fff; padding: 3pt 9pt; border-radius: 4pt;
         font-size: 1.3em; margin: 0 0 .5em; }
.stu-page { margin-top: 1.2em; }
.lbl2 { color: #B08D3C; font-weight: bold; margin: .7em 0 .2em; text-indent: 0; }
ul.ax { list-style: none; margin: 0 0 .3em; padding: 0; }
ul.ax li { margin: .1em 0; }
.role { text-indent: 0; }
.qa .q { font-weight: bold; color: #1F3A5F; }
.qa .a { margin-bottom: 0; }
.ln2 { border-bottom: .6pt solid #999; height: 9mm; margin-bottom: .4em; }
"""


def _oral_items(info: dict, c: dict) -> list:
    """يوحّد شكل بيانات المناقشة (يدعم الأبحاث القديمة المحفوظة بصيغة سؤال/جواب واحد)."""
    raw = c.get("oral") or []
    items = []
    for i, name in enumerate(info["students"]):
        o = raw[i] if i < len(raw) and isinstance(raw[i], dict) else {}
        qa = o.get("qa") or []
        if not qa and o.get("question"):
            qa = [{"question": o["question"], "answer": o.get("answer", "")}]
        axes = [(k, info["axes"][k]) for k, s in enumerate(info["assignments"]) if s == i]
        items.append({"student": name, "role": o.get("role_summary", ""), "qa": qa, "axes": axes})
    return items


def build_oral_pdf(info: dict, c: dict, path: str):
    from weasyprint import HTML

    rtl, L = _lang_pack(info)
    items = _oral_items(info, c)

    roles_rows = "".join(
        f"<tr><td class='c'>{i + 1}</td><td>{_h(it['student'])}</td>"
        f"<td>{'<br>'.join(_h(_axis_label(L, k) + ': ' + a) for k, a in it['axes'])}</td></tr>"
        for i, it in enumerate(items)
    )

    pages = ""
    for it in items:
        axes_li = "".join(
            f"<li>▪ <b>{_h(_axis_label(L, k))}:</b> {_h(a)}</li>" for k, a in it["axes"]
        )
        role = f"<p class='lbl2'>{_h(L['contrib'])}</p><p class='role'>{_h(it['role'])}</p>" if it["role"] else ""
        qa = "".join(
            f"<div class='qa'><p class='q'>{n}. {_h(x.get('question', ''))}</p>"
            f"<p class='a'>{_h(x.get('answer', ''))}</p></div>"
            for n, x in enumerate(it["qa"], 1)
        )
        pages += (
            f"<section class='stu-page'><h2 class='stu'>{_h(L['student'])}: {_h(it['student'])}</h2>"
            f"<p class='lbl2'>{_h(L['axes_done'])}</p><ul class='ax'>{axes_li}</ul>"
            f"{role}"
            f"<p class='lbl2'>{_h(L['expected'])}</p>{qa}</section>"
        )

    d_fields = "".join(f"<p class='lbl2'>{_h(f)}</p><div class='ln2'></div>" for f in L["disc_fields"])
    d_sign = "".join(f"<tr><td>{_h(n)}</td><td></td></tr>" for n in info["students"])
    disclosure = (f"<section class='stu-page'><h2 class='stu'>{_h(L['disc_title'])}</h2>"
                  f"<p class='role'>{_h(L['disc_intro'])}</p>{d_fields}"
                  f"<div class='callout'><p>{_h(L['disc_pledge'])}</p></div>"
                  f"<table class='dt'><tr><th>{_h(L['student'])}</th><th>{_h(L['disc_sign'])}</th></tr>{d_sign}</table></section>")

    doc = f"""<!DOCTYPE html>
<html lang="{'ar' if rtl else 'en'}" dir="{'rtl' if rtl else 'ltr'}">
<head><meta charset="utf-8"><title>{_h(L['oral_file'])}</title><style>{_CSS}{_CSS_ORAL}{_footer_css(rtl, True)}</style></head>
<body class="{'ar rtl' if rtl else 'en ltr'}">
<p class="otitle">{_h(L['oral_file'])}</p>
<p class="ometa"><b>{_h(info['topic_title'])}</b></p>
<p class="ometa">{_h(L['school'].format(school=info['school']))}</p>
<p class="ometa">{_team_inline(info, L)}<b>{_h(L['teacher'])}:</b> {_h(info['teacher'])}</p>
<p class="ointro">{_h(L['oral_intro'])}</p>
<h2>{_h(L['roles_table'])}</h2>
<table class="tasks">
  <tr><th>{_h(L['no'])}</th><th>{_h(L['student'])}</th><th>{_h(L['role_col'])}</th></tr>
  {roles_rows}
</table>
{pages}
{disclosure}
</body></html>"""
    HTML(string=doc).write_pdf(path)


# ======================================================================
def build_documents(info: dict, content: dict, out_dir: str):
    """يرجع (docx البحث، pdf البحث، pdf دليل المناقشة) ويضع info['layout'] بنتيجة ضبط الصفحات."""
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"Research_{info['code']}")
    docx_path, pdf_path = base + ".docx", base + ".pdf"
    oral_path = os.path.join(out_dir, f"Oral_Guide_{info['code']}.pdf")
    layout = build_pdf(info, content, pdf_path)
    info["layout"] = layout
    build_docx(info, content, docx_path, scale=layout.get("scale", 1.0))
    build_oral_pdf(info, content, oral_path)
    return docx_path, pdf_path, oral_path
