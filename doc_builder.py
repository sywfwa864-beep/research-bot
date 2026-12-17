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
    "oral_file": "Oral Discussion Guide",
    "oral_intro": "Use this guide to prepare before the assessment. Read your role and the model answers carefully and know exactly what you contributed. If the teacher asks about a teammate's axis, name that teammate clearly and say briefly what you know about it.",
    "roles_table": "Team Roles at a Glance",
    "role_col": "Research questions handled",
    "axes_done": "Research questions you handled",
    "contrib": "What you did in the research",
    "expected": "Questions the supervising teacher is likely to ask you",
    "ords": ORD_EN,
}


def _lang_pack(info):
    rtl = info["lang"] == "ar"
    return rtl, (L_AR if rtl else L_EN)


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
             keep_next=False, page_break=False, shade=None, border=None):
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


def build_docx(info: dict, c: dict, path: str):
    rtl, L = _lang_pack(info)
    font = FONT_AR if rtl else FONT_EN
    body = 16 if rtl else 12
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
    _add_field(fp, "PAGE", font, 11, rtl)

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

    def H1(text, page_break=False):
        P(text, size=body + 6, bold=True, color=NAVY, before=12, after=8,
          border=GOLD, keep_next=True, page_break=page_break)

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

    PL(L["team"], info["team_name"], size=cb, align="center", before=18, after=3)
    P(f"{L['year']}: {_academic_year()}", size=cb, bold=True, color=NAVY,
      align="center", before=2, after=0)

    # ================= الفهرس =================
    H1(L["toc"], page_break=True)
    toc = [L["intro"], L["axes_title"]]
    toc_sub = [f"{_axis_label(L, i)}" for i in range(5)]
    toc_tail = [c["applied"]["title"] or L["applied"], L["conclusion"], L["refs"]]
    n = 1
    for t in toc:
        P(f"{n}. {t}", size=body + 1, bold=True, after=3)
        n += 1
        if t == L["axes_title"]:
            for s in toc_sub:
                P(f"    {s}", size=body, after=1)
    for t in toc_tail:
        P(f"{n}. {t}", size=body + 1, bold=True, after=3)
        n += 1

    # ================= المحتوى =================
    H1(L["intro"], page_break=True)
    body_pars(c["intro"])

    H1(L["axes_title"])
    for i, axis in enumerate(info["axes"]):
        H2(f"{_axis_label(L, i)}: {_clean(axis)}")
        PL(L["owner"], students[asg[i]], size=body - 1, after=3)
        body_pars(c["axes"][i])

    H1(c["applied"]["title"] or L["applied"])
    body_pars(c["applied"]["paragraphs"])

    H1(L["conclusion"])
    body_pars(c["conclusion"])
    H2(L["recs"])
    for i, r in enumerate(c["recommendations"], 1):
        P(f"{i}. {r}", align="both", after=3, line=1.3)

    H1(L["refs"])
    for i, r in enumerate(c["references"], 1):
        P(f"{i}. {r}", after=3, line=1.25)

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
h1.pb { break-before: page; margin-top: 0; }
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
.tasks-page { break-after: page; }
.tasks-page h1 { margin-top: 0; }
.tasks-page table.tasks { font-size: 1em; line-height: 1.7; }
.tasks-page table.tasks th { padding: 6pt 8pt; }
.tasks-page table.tasks td { padding: 8pt 10pt; }
.toc ul { list-style: none; margin: 0; padding: 0; }
.toc li { margin: .4em 0; font-weight: bold; }
.toc li.sub { font-weight: normal; margin: .1em 0; }
.rtl .toc li.sub { margin-right: 1.8em; }
.ltr .toc li.sub { margin-left: 1.8em; }
.toc a { color: inherit; text-decoration: none; display: block; }
.toc a::after { content: leader('.') target-counter(attr(href), page); }
.qa { background: #F3F6FA; border: .6pt solid #c9d3e0; border-radius: 4pt;
      padding: 5pt 8pt; margin-bottom: .6em; break-inside: avoid; }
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
.tasks-page { display: flex; flex-direction: column; justify-content: center; height: 236mm; }
.tasks-page h1 { text-align: center; font-size: 1.9em; margin: 0 0 .9em; }
.tasks-page table.tasks { font-size: 1.1em; line-height: 1.7; table-layout: fixed; }
.tasks-page table.tasks th { padding: 8pt; font-size: 1.05em; }
.tasks-page table.tasks td { padding: 10pt 12pt; height: 27mm; vertical-align: middle; }
.tasks-page p.foot { text-align: center; text-indent: 0; margin: .9em 0 0; }
"""


def _h(x) -> str:
    return html.escape(_clean(x))


def _paras_html(items) -> str:
    return "".join(f"<p>{_h(t)}</p>" for t in items)


def build_pdf(info: dict, c: dict, path: str):
    from weasyprint import HTML  # استيراد متأخر حتى لا يتعطل البوت إن غابت المكتبات

    rtl, L = _lang_pack(info)
    students, asg = info["students"], info["assignments"]
    applied_title = c["applied"]["title"] or L["applied"]

    rows = "".join(
        f"<tr><td class='c'>{i + 1}</td><td>{_h(a)}</td><td>{_h(students[asg[i]])}</td></tr>"
        for i, a in enumerate(info["axes"])
    )
    student_list = "<br>".join(f"{i}. {_h(s)}" for i, s in enumerate(students, 1))

    cover_sc = _pdf_cover_scale(info, L, rtl)
    table_em = round(1.1 * _pdf_table_scale(info, L, rtl), 3)
    cover = f"""
<section class="cover" style="font-size:{cover_sc}em">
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
    <p><span class="lbl">{_h(L['team'])}:</span> {_h(info['team_name'])}</p>
    <p><span class="lbl">{_h(L['teacher'])}:</span> {_h(info['teacher'])}</p>
    <p><span class="lbl">{_h(L['students'])}:</span><br>{student_list}</p>
    <p class="lbl year">{_h(L['year'])}: {_academic_year()}</p>
  </div>
</section>"""

    tasks_page = f"""
<section class="tasks-page">
  <h1>{_h(L['tasks'])}</h1>
  <table class="tasks" style="font-size:{table_em}em">
    <colgroup><col style="width:8%"><col style="width:62%"><col style="width:30%"></colgroup>
    <tr><th>{_h(L['no'])}</th><th>{_h(L['axis_col'])}</th><th>{_h(L['student_col'])}</th></tr>
    {rows}
  </table>
  <p class="foot"><span class="lbl">{_h(L['team'])}:</span> {_h(info['team_name'])}</p>
  <p class="foot lbl">{_h(L['year'])}: {_academic_year()}</p>
</section>"""

    toc_items = [f"<li><a href='#intro'>{_h(L['intro'])}</a></li>",
                 f"<li><a href='#axes'>{_h(L['axes_title'])}</a></li>"]
    for i in range(5):
        toc_items.append(f"<li class='sub'><a href='#ax{i + 1}'>{_h(_axis_label(L, i))}</a></li>")
    toc_items += [
        f"<li><a href='#applied'>{_h(applied_title)}</a></li>",
        f"<li><a href='#concl'>{_h(L['conclusion'])}</a></li>",
        f"<li><a href='#refs'>{_h(L['refs'])}</a></li>",
    ]
    toc = f"<section class='toc'><h1 class='pb'>{_h(L['toc'])}</h1><ul>{''.join(toc_items)}</ul></section>"

    axes_html = ""
    for i, axis in enumerate(info["axes"]):
        axes_html += (
            f"<h2 id='ax{i + 1}'>{_h(_axis_label(L, i))}: {_h(axis)}</h2>"
            f"<p class='owner'>{_h(L['owner'])}: {_h(students[asg[i]])}</p>"
            f"{_paras_html(c['axes'][i])}"
        )

    recs = "".join(f"<p>{i}. {_h(r)}</p>" for i, r in enumerate(c["recommendations"], 1))
    refs = "".join(f"<p>{i}. {_h(r)}</p>" for i, r in enumerate(c["references"], 1))
    doc = f"""<!DOCTYPE html>
<html lang="{'ar' if rtl else 'en'}" dir="{'rtl' if rtl else 'ltr'}">
<head><meta charset="utf-8"><title>{_h(info['topic_title'])}</title><style>{_CSS}</style></head>
<body class="{'ar rtl' if rtl else 'en ltr'}">
{cover}
{tasks_page}
{toc}
<h1 class="pb" id="intro">{_h(L['intro'])}</h1>
{_paras_html(c['intro'])}
<h1 id="axes">{_h(L['axes_title'])}</h1>
{axes_html}
<h1 id="applied">{_h(applied_title)}</h1>
{_paras_html(c['applied']['paragraphs'])}
<h1 id="concl">{_h(L['conclusion'])}</h1>
{_paras_html(c['conclusion'])}
<h2>{_h(L['recs'])}</h2>
<div class="recs">{recs}</div>
<h1 id="refs">{_h(L['refs'])}</h1>
<div class="refs">{refs}</div>
</body></html>"""

    HTML(string=doc).write_pdf(path)


# ======================================================================
#                  PDF دليل المناقشة الشفوية (ملف مستقل)
# ======================================================================
_CSS_ORAL = """
@page :first { @bottom-center { content: counter(page); } }
.otitle { background: #1F3A5F; color: #fff; text-align: center; font-size: 1.7em;
          font-weight: bold; padding: .3em; border-radius: 4pt; text-indent: 0; margin: 0 0 .4em; }
.ometa { text-align: center; text-indent: 0; margin: 0; line-height: 1.5; }
.ometa b { color: #1F3A5F; }
.ointro { background: #FBF6E9; border: .6pt solid #B08D3C; border-radius: 4pt;
          padding: 5pt 9pt; margin: .7em 0; text-indent: 0; }
h2.stu { background: #1F3A5F; color: #fff; padding: 3pt 9pt; border-radius: 4pt;
         font-size: 1.3em; margin: 0 0 .5em; }
.stu-page { break-before: page; }
.lbl2 { color: #B08D3C; font-weight: bold; margin: .7em 0 .2em; text-indent: 0; }
ul.ax { list-style: none; margin: 0 0 .3em; padding: 0; }
ul.ax li { margin: .1em 0; }
.role { text-indent: 0; }
.qa .q { font-weight: bold; color: #1F3A5F; }
.qa .a { margin-bottom: 0; }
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

    doc = f"""<!DOCTYPE html>
<html lang="{'ar' if rtl else 'en'}" dir="{'rtl' if rtl else 'ltr'}">
<head><meta charset="utf-8"><title>{_h(L['oral_file'])}</title><style>{_CSS}{_CSS_ORAL}</style></head>
<body class="{'ar rtl' if rtl else 'en ltr'}">
<p class="otitle">{_h(L['oral_file'])}</p>
<p class="ometa"><b>{_h(info['topic_title'])}</b></p>
<p class="ometa">{_h(L['school'].format(school=info['school']))}</p>
<p class="ometa"><b>{_h(L['team'])}:</b> {_h(info['team_name'])} &nbsp;|&nbsp; <b>{_h(L['teacher'])}:</b> {_h(info['teacher'])}</p>
<p class="ointro">{_h(L['oral_intro'])}</p>
<h2>{_h(L['roles_table'])}</h2>
<table class="tasks">
  <tr><th>{_h(L['no'])}</th><th>{_h(L['student'])}</th><th>{_h(L['role_col'])}</th></tr>
  {roles_rows}
</table>
{pages}
</body></html>"""
    HTML(string=doc).write_pdf(path)


# ======================================================================
def build_documents(info: dict, content: dict, out_dir: str):
    """يرجع (docx البحث، pdf البحث، pdf دليل المناقشة)."""
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"Research_{info['code']}")
    docx_path, pdf_path = base + ".docx", base + ".pdf"
    oral_path = os.path.join(out_dir, f"Oral_Guide_{info['code']}.pdf")
    build_docx(info, content, docx_path)
    build_pdf(info, content, pdf_path)
    build_oral_pdf(info, content, oral_path)
    return docx_path, pdf_path, oral_path
