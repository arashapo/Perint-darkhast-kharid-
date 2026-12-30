# -*- coding: utf-8 -*-
"""نرم‌افزار مدیریت درخواست خرید — PySide6 — اجرا: python main.py"""
import copy
import base64
import subprocess
import tempfile
import datetime
import json
import math
import os
import re
import shutil
import sys
import uuid
import traceback

from PySide6.QtCore import (QUrl, Qt, QEasingCurve, QMarginsF, QPoint, QPropertyAnimation, QRectF,
                            QStandardPaths, QStringListModel, QTimer)
from PySide6.QtGui import (QDesktopServices, QColor, QFont, QFontDatabase, QImage, QPageLayout, QPageSize,
                           QPainter, QPdfWriter, QPen, QPixmap, QTextOption)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QCompleter, QDialog,
    QFileDialog, QFontComboBox, QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton, QScrollArea,
    QSpinBox, QStackedWidget, QStyle, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QMenu,
    QGraphicsScene, QGraphicsView, QGraphicsRectItem, QGraphicsTextItem,
    QVBoxLayout, QWidget, QTextEdit)

ITEMS_PER_PAGE = 10
SIGNER_COUNT = 7
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
EN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def fa(value):
    return str(value).translate(FA_DIGITS)


def to_number(text):
    clean = str(text).translate(EN_DIGITS).replace(",", "").replace("٬", "").replace("٫", ".").strip()
    try:
        number = float(clean)
        return number if math.isfinite(number) else None
    except ValueError:
        return None


def show_error(parent, title, message, error):
    """نمایش پیام فارسی؛ جزئیات فنی فقط در بخش بازشونده قرار می‌گیرد."""
    if isinstance(error, PermissionError):
        summary = "دسترسی لازم برای انجام این کار وجود ندارد. مجوز فایل یا پوشه را بررسی کنید."
    elif isinstance(error, FileNotFoundError):
        summary = "فایل یا مسیر موردنظر پیدا نشد. مسیر انتخاب‌شده را بررسی کنید."
    elif isinstance(error, subprocess.TimeoutExpired):
        summary = "زمان مجاز عملیات به پایان رسید. دوباره تلاش کنید و از باز بودن برنامه‌های موردنیاز مطمئن شوید."
    elif isinstance(error, ImportError):
        summary = "یکی از کتابخانه‌های موردنیاز نصب نیست. راهنمای نصب را بررسی کنید."
    elif isinstance(error, OSError):
        summary = "هنگام خواندن، نوشتن یا دسترسی به فایل خطایی رخ داد."
    elif isinstance(error, (ValueError, TypeError)):
        summary = "اطلاعات واردشده یا ساختار فایل معتبر نیست."
    else:
        summary = "عملیات با خطا روبه‌رو شد. جزئیات فنی در بخش «جزئیات» قابل مشاهده است."
    box = QMessageBox(QMessageBox.Critical, title, message, parent=parent)
    box.setInformativeText(summary)
    try:
        details = "".join(traceback.format_exception(type(error), error, error.__traceback__))
    except Exception:
        details = str(error)
    cause = error.__cause__
    while cause is not None:
        details += "\nعلت داخلی:\n" + "".join(
            traceback.format_exception(type(cause), cause, cause.__traceback__))
        cause = cause.__cause__
    box.setDetailedText(details or str(error))
    box.setStandardButtons(QMessageBox.Ok)
    box.exec()


def money(value):
    return fa(f"{value:,.0f}")


def jalali_today():
    g = datetime.date.today()
    gy, gm, gd = g.year, g.month, g.day
    offsets = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
            + (gy2 + 399) // 400 + gd + offsets[gm - 1])
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return fa(f"{jy}/{jm:02d}/{jd:02d}")


# ───────────────────────── داده‌ها ─────────────────────────
def build_default_goods():
    """ساخت بانک اولیه بیش از هزار قلم کالای رایج، بدون نیاز به اینترنت هنگام اجرا."""
    groups = [
        ("نوشت‌افزار", "عدد",
         ["خودکار", "روان‌نویس", "مداد مشکی", "مداد قرمز", "مداد رنگی", "ماژیک وایت‌برد",
          "ماژیک دائمی", "ماژیک هایلایت", "ماژیک نقاشی", "مداد نوکی", "مغز اتود",
          "خودنویس", "غلط‌گیر قلمی", "لاک غلط‌گیر", "گچ تحریر"],
         ["رنگ مشکی", "رنگ آبی", "رنگ قرمز", "رنگ سبز", "نوک ۰٫۵", "نوک ۰٫۷",
          "بسته ۶ عددی", "بسته ۱۲ عددی", "بسته ۲۴ عددی"]),
        ("کاغذ و اقلام چاپ", "بسته",
         ["کاغذ A4", "کاغذ A3", "کاغذ A5", "کاغذ A6", "کاغذ رنگی", "کاغذ گلاسه",
          "کاغذ پشت چسب‌دار", "کاغذ عکس", "کاغذ فاکتور", "کاغذ کاربن", "مقوای سفید",
          "مقوای رنگی"],
         ["گرماژ ۶۰ گرم", "گرماژ ۷۰ گرم", "گرماژ ۸۰ گرم", "گرماژ ۱۰۰ گرم",
          "گرماژ ۱۲۰ گرم", "بسته ۱۰۰ برگ", "بسته ۲۵۰ برگ", "بسته ۵۰۰ برگ",
          "رنگ سفید", "رنگ کرم"]),
        ("بایگانی و لوازم رومیزی", "عدد",
         ["زونکن", "پوشه دکمه‌دار", "پوشه کش‌دار", "پوشه آویز", "پوشه مقوایی",
          "پوشه پلاستیکی", "کاور پلاستیکی", "طلق صحافی", "شیرازه", "کلاسور",
          "دفتر یادداشت", "دفتر ثبت", "دفتر حضور و غیاب", "دفتر اندیکاتور"],
         ["سایز A4", "سایز A5", "رنگ آبی", "رنگ مشکی", "رنگ قرمز",
          "رنگ سبز", "بسته ۱۰ عددی", "بسته ۵۰ عددی"]),
        ("چسب و نوار", "عدد",
         ["چسب ۱۲۳", "چسب رازی", "چسب موش", "چسب نواری", "چسب نواری پهن",
          "چسب کاغذی", "چسب ماتیکی", "چسب مایع", "چسب دوطرفه", "چسب برق"],
         ["شفاف", "رنگی", "عرض باریک", "عرض متوسط", "عرض پهن",
          "بسته کوچک", "بسته بزرگ", "بسته چندتایی"]),
        ("رایانه و لوازم جانبی", "عدد",
         ["ماوس", "کیبورد", "مانیتور", "پایه مانیتور", "پد ماوس", "فلش مموری",
          "هارد اکسترنال", "حافظه SSD", "حافظه RAM", "کارت شبکه", "دانگل بلوتوث",
          "هاب USB", "وب‌کم", "هدست رایانه", "بلندگوی رایانه", "کابل HDMI",
          "کابل VGA", "کابل DisplayPort", "کابل USB", "کابل شبکه"],
         ["مدل سیمی", "مدل بی‌سیم", "رنگ مشکی", "رنگ سفید", "ظرفیت ۳۲ گیگابایت",
          "ظرفیت ۶۴ گیگابایت", "ظرفیت ۱۲۸ گیگابایت", "طول ۱ متر"]),
        ("پرینتر و ملزومات چاپگر", "عدد",
         ["پرینتر لیزری", "پرینتر جوهرافشان", "اسکنر", "کارتریج مشکی", "کارتریج رنگی",
          "تونر مشکی", "تونر رنگی", "درام پرینتر", "چیپ کارتریج", "مخزن جوهر"],
         ["مدل اصلی", "مدل سازگار", "ظرفیت معمولی", "ظرفیت بالا",
          "بسته تکی", "بسته دوتایی", "رنگ مشکی", "رنگ سه‌رنگ"]),
        ("برق و روشنایی", "عدد",
         ["لامپ LED", "چراغ سقفی", "چراغ رومیزی", "چراغ اضطراری", "چراغ مطالعه",
          "چندراهی برق", "محافظ برق", "دوشاخه برق", "پریز برق", "کلید برق",
          "سرپیچ لامپ", "باتری قلمی", "باتری نیم‌قلمی", "باتری کتابی",
          "شارژر باتری", "آداپتور برق", "سیم رابط", "نوار عایق برق"],
         ["توان ۵ وات", "توان ۹ وات", "توان ۱۲ وات", "توان ۱۸ وات",
          "مدل روکار", "مدل توکار", "رنگ سفید", "رنگ مشکی"]),
        ("تأسیسات و اتصالات", "عدد",
         ["شلنگ آب", "شلنگ رابط", "لوله آب", "اتصال زانویی", "اتصال سه‌راهی",
          "مغزی لوله", "بوشن", "مهره ماسوره", "شیر آب", "شیر پیسوار",
          "واشر آب‌بندی", "نوار تفلون", "بست لوله", "سرشیر", "سردوش"],
         ["سایز ۱/۲ اینچ", "سایز ۳/۴ اینچ", "سایز ۱ اینچ", "قطر ۲۰ میلی‌متر",
          "قطر ۲۵ میلی‌متر", "قطر ۳۲ میلی‌متر", "مدل فلزی", "مدل پلیمری"]),
        ("ابزار عمومی و ملزومات تعمیرات", "عدد",
         ["متر اندازه‌گیری", "تراز دستی", "پیچ‌گوشتی دوسو", "پیچ‌گوشتی چهارسو",
          "آچار فرانسه", "آچار آلن", "انبردست", "دم‌باریک", "چکش معمولی",
          "گیره رومیزی", "جعبه ابزار", "نردبان اداری", "چراغ قوه", "چراغ پیشانی"],
         ["سایز کوچک", "سایز متوسط", "سایز بزرگ", "طول ۳ متر",
          "طول ۵ متر", "طول ۷٫۵ متر", "مدل فلزی", "مدل عایق‌دار"]),
        ("نظافت و بهداشت محیط", "عدد",
         ["دستمال کاغذی", "دستمال حوله‌ای", "دستمال میکروفایبر", "دستمال نظافت",
          "کیسه زباله", "سطل زباله", "جارو", "خاک‌انداز", "تی زمین‌شوی",
          "یدک تی", "زمین‌شوی نخی", "اسکاچ ظرف‌شویی", "ابر نظافت",
          "مایع دست‌شویی", "جا‌مایع دست‌شویی"],
         ["سایز کوچک", "سایز متوسط", "سایز بزرگ", "بسته ۲ عددی",
          "بسته ۵ عددی", "بسته ۱۰ عددی", "رنگ آبی", "رنگ سبز"]),
        ("بسته‌بندی و ارسال", "بسته",
         ["کارتن بسته‌بندی", "پاکت اداری", "پاکت حباب‌دار", "پاکت A4",
          "پاکت A5", "پاکت نامه", "لیبل کاغذی", "برچسب اموال", "نایلون بسته‌بندی",
          "سلفون بسته‌بندی", "طلق محافظ", "نخ بسته‌بندی"],
         ["سایز کوچک", "سایز متوسط", "سایز بزرگ", "بسته ۱۰ عددی",
          "بسته ۲۵ عددی", "بسته ۵۰ عددی", "رنگ سفید", "رنگ شفاف"]),
        ("مبلمان و تجهیزات اداری", "عدد",
         ["صندلی اداری", "صندلی کارمندی", "صندلی انتظار", "میز اداری",
          "میز کارشناسی", "میز جلسات", "فایل کشویی", "کمد بایگانی",
          "قفسه فلزی", "کتابخانه اداری"],
         ["رنگ سفید", "رنگ مشکی", "رنگ طوسی", "رنگ قهوه‌ای",
          "سایز کوچک", "سایز متوسط", "سایز بزرگ", "مدل چرخ‌دار"])
    ]
    result, seen = [], set()
    for category, unit, products, variants in groups:
        for product in products:
            for name in [product] + [product + " " + variant for variant in variants]:
                key = name.replace("ي", "ی").replace("ك", "ک").casefold()
                if key not in seen:
                    seen.add(key)
                    result.append({"name": name, "unit": unit, "note": category})
    return result


class Store:
    """ذخیره امن اطلاعات برنامه با اعتبارسنجی ساختار و نسخه پشتیبان."""
    def __init__(self):
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        os.makedirs(base, exist_ok=True)
        self.path = os.path.join(base, "data.json")
        self.data = {"requests": [], "goods": build_default_goods(),
                     "signers": [{"first": "", "last": "", "role": ""} for _ in range(SIGNER_COUNT)],
                     "learned_words": {}, "excluded_words": {},
                     "settings": {"font": "", "size": 10, "animations": True,
                                  "template_elements": [], "template_path": "", "logo_path": ""}}
        self.load_error = ""
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as handle:
                    loaded = json.load(handle)
                if not isinstance(loaded, dict):
                    raise ValueError("ساختار فایل اطلاعات معتبر نیست.")
                self._merge_and_validate(loaded)
            except Exception as error:
                backup = self.path + ".damaged-" + uuid.uuid4().hex[:6]
                try:
                    os.replace(self.path, backup)
                except OSError:
                    backup = self.path
                self.load_error = f"فایل اطلاعات معتبر نبود و نگه داشته شد:\n{backup}\n{error}"
        self._seed_default_goods()

    def _seed_default_goods(self):
        """بانک پایه را به داده‌های قبلی اضافه می‌کند و اطلاعات اختصاصی کاربر را نگه می‌دارد."""
        current = self.data.get("goods", [])
        known = {
            str(item.get("name", "")).strip().replace("ي", "ی").replace("ك", "ک").casefold()
            for item in current if isinstance(item, dict)
        }
        added = 0
        for item in build_default_goods():
            key = item["name"].replace("ي", "ی").replace("ك", "ک").casefold()
            if key not in known:
                current.append(item)
                known.add(key)
                added += 1
        self.data["goods"] = current
        if added or not os.path.exists(self.path):
            self.save()

    @staticmethod
    def _text(value):
        return str(value) if value is not None else ""

    def _merge_and_validate(self, loaded):
        requests, goods = loaded.get("requests", []), loaded.get("goods", self.data["goods"])
        signers, settings = loaded.get("signers", self.data["signers"]), loaded.get("settings", {})
        learned_words = loaded.get("learned_words", {})
        if not isinstance(learned_words, dict):
            # واژگان نسخه‌های قدیمی مشترک بودند و برای جلوگیری از آلودگی
            # پیشنهادها بین فیلدها، در دسته‌بندی جدید وارد نمی‌شوند.
            learned_words = {}
        if not all(isinstance(x, list) for x in (requests, goods, signers)):
            raise ValueError("ساختار فهرست‌ها معتبر نیست.")
        clean_requests = []
        for raw in requests:
            if not isinstance(raw, dict): continue
            items = raw.get("items", [])
            if not isinstance(items, list): items = []
            clean = {k: self._text(raw.get(k, "")) for k in
                     ("id", "number", "date", "unit", "person", "subject", "created")}
            clean["id"] = clean["id"] or uuid.uuid4().hex
            clean["items"] = [{k: self._text(i.get(k, "")) for k in RequestPage.KEYS}
                              for i in items if isinstance(i, dict)]
            snap = raw.get("signers_snapshot")
            if isinstance(snap, list):
                clean["signers_snapshot"] = [{k: self._text(x.get(k, "")) for k in ("first","last","role")}
                                             for x in snap[:SIGNER_COUNT] if isinstance(x, dict)]
            clean_requests.append(clean)
        clean_goods, seen_goods = [], set()
        for raw_good in goods:
            if not isinstance(raw_good, dict):
                continue
            item = {"name": self._text(raw_good.get("name", "")).strip(),
                    "unit": self._text(raw_good.get("unit", "")).strip(),
                    "note": self._text(raw_good.get("note", "")).strip()}
            key = item["name"].replace("ي", "ی").replace("ك", "ک").casefold()
            if item["name"] and key not in seen_goods:
                seen_goods.add(key)
                clean_goods.append(item)
        clean_signers = [{k: self._text(x.get(k, "")) for k in ("first","last","role")}
                         for x in signers[:SIGNER_COUNT] if isinstance(x, dict)]
        clean_signers += [{"first":"","last":"","role":""} for _ in range(SIGNER_COUNT-len(clean_signers))]
        if not isinstance(settings, dict): settings = {}
        try: size = max(8, min(16, int(settings.get("size", 10))))
        except (TypeError, ValueError): size = 10
        excluded_words = loaded.get("excluded_words", {})
        if not isinstance(excluded_words, dict):
            excluded_words = {}
        clean_excluded = {}
        for field, field_words in excluded_words.items():
            if isinstance(field_words, list):
                clean_excluded[str(field)] = list(dict.fromkeys(
                    self._text(word).strip() for word in field_words if self._text(word).strip()))
        clean_words = {}
        for field, field_words in learned_words.items():
            if not isinstance(field_words, list):
                continue
            clean_list, seen_words = [], set()
            for word in field_words:
                word = self._text(word).strip()
                key = word.casefold()
                if word and key not in seen_words:
                    seen_words.add(key)
                    clean_list.append(word)
            clean_words[str(field)] = clean_list
        template_elements = settings.get("template_elements", [])
        if not isinstance(template_elements, list):
            template_elements = []
        self.data = {"requests": clean_requests, "goods": clean_goods, "signers": clean_signers,
                     "learned_words": clean_words, "excluded_words": clean_excluded,
                     "settings": {"font": self._text(settings.get("font","")), "size": size,
                                  "animations": bool(settings.get("animations", True)),
                                  "template_elements": [e for e in template_elements if isinstance(e, dict)][:100],
                                  "template_path": self._text(settings.get("template_path", "")),
                                  "logo_path": self._text(settings.get("logo_path", ""))}}

    def save(self):
        temp = self.path + ".tmp"
        try:
            with open(temp, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, ensure_ascii=False, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, self.path)
            return True
        except Exception as error:
            try:
                if os.path.exists(temp): os.remove(temp)
            except OSError: pass
            show_error(None, "خطای ذخیره", "اطلاعات برنامه ذخیره نشد.", error)
            return False

    def create_backup(self, destination):
        if not self.save(): return False
        try:
            shutil.copy2(self.path, destination)
            return True
        except OSError as error:
            show_error(None, "پشتیبان‌گیری", "ساخت نسخه پشتیبان انجام نشد.", error)
            return False

    def restore_backup(self, source):
        try:
            with open(source, encoding="utf-8") as handle: loaded = json.load(handle)
            if not isinstance(loaded, dict): raise ValueError("ساختار فایل پشتیبان معتبر نیست.")
            old = copy.deepcopy(self.data)
            self._merge_and_validate(loaded)
            if not self.save():
                self.data = old
                return False
            return True
        except Exception as error:
            show_error(None, "بازیابی پشتیبان", "فایل پشتیبان قابل خواندن یا بازیابی نیست.", error)
            return False

    def goods_names(self):
        return self.suggestions("name")

    def remember_word(self, field, word):
        """ذخیره واژه در فهرست مستقل همان فیلد."""
        word = str(word or "").strip(" \t\r\n،؛,.!?؟:()[]{}\"'")
        if not word or len(word) < 2:
            return
        learned = self.data.setdefault("learned_words", {})
        words = learned.setdefault(str(field), [])
        if any(str(old).casefold() == word.casefold() for old in words):
            return
        words.append(word)
        if not self.save():
            words.remove(word)

    def forget_suggestion(self, field, word):
        """واژه را از حافظه آموخته‌شده حذف و در همان فیلد مسدود می‌کند."""
        field = str(field)
        word = str(word or "").strip()
        if not word:
            return
        learned = self.data.setdefault("learned_words", {})
        excluded = self.data.setdefault("excluded_words", {})
        old_learned = list(learned.get(field, []))
        old_blocked = list(excluded.get(field, []))
        learned[field] = [old for old in old_learned
                          if str(old).strip().casefold() != word.casefold()]
        if not any(str(old).strip().casefold() == word.casefold() for old in old_blocked):
            excluded[field] = old_blocked + [word]
        if not self.save():
            learned[field] = old_learned
            excluded[field] = old_blocked

    def suggestions(self, field):
        """پیشنهادها فقط از واژگان و سوابق مرتبط با همان فیلد ساخته می‌شوند."""
        learned = self.data.get("learned_words", {})
        values = list(learned.get(field, [])) if isinstance(learned, dict) else []
        if field == "name":
            values.extend(g.get("name", "") for g in self.data["goods"])
        for request in self.data["requests"]:
            if field in ("number", "date", "unit", "person", "subject"):
                values.append(request.get(field, ""))
            if field in RequestPage.KEYS:
                values.extend(item.get(field, "") for item in request.get("items", []))
        blocked = {str(word).casefold() for word in
                   self.data.get("excluded_words", {}).get(field, [])}
        result, seen = [], set()
        for value in values:
            value = str(value or "").strip()
            key = value.casefold()
            if value and key not in seen and key not in blocked:
                seen.add(key)
                result.append(value)
        return result


# ───────────────────────── اجزای مشترک ─────────────────────────
def add_shadow(widget, blur=32, alpha=38):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, 8)
    effect.setColor(QColor(70, 100, 150, alpha))
    widget.setGraphicsEffect(effect)


def button(text, slot, kind="", icon=None):
    btn = QPushButton(text)
    btn.setCursor(Qt.PointingHandCursor)
    if kind:
        btn.setProperty("kind", kind)
    if icon is not None:
        btn.setIcon(QApplication.style().standardIcon(icon))
    btn.clicked.connect(lambda _=False: slot())
    return btn


def card(title=""):
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    if title:
        label = QLabel(title)
        label.setObjectName("cardTitle")
        layout.addWidget(label)
    return frame, layout


def row(*widgets, stretch=True):
    layout = QHBoxLayout()
    layout.setSpacing(8)
    for widget in widgets:
        layout.addWidget(widget)
    if stretch:
        layout.addStretch()
    return layout


def make_table(headers, editable=False, stretch_column=1):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(42)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setAlternatingRowColors(True)
    table.setMinimumHeight(260)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.Stretch)
    header.setMinimumSectionSize(60)
    header.setSectionResizeMode(stretch_column, QHeaderView.Stretch)
    if not editable:
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    return table


def set_row(table, index, values):
    for column, value in enumerate(values):
        item = QTableWidgetItem(str(value))
        item.setTextAlignment(Qt.AlignCenter)
        table.setItem(index, column, item)


def confirm(parent, message):
    box = QMessageBox(QMessageBox.Question, "تأیید", message, parent=parent)
    yes = box.addButton("بله", QMessageBox.YesRole)
    box.addButton("خیر", QMessageBox.NoRole)
    box.exec()
    return box.clickedButton() is yes


class SuggestEdit(QLineEdit):
    """پیشنهاد واژه از حافظه شخصی؛ درج فقط با انتخاب صریح کاربر."""

    def __init__(self, words_provider, remember_word=None, remove_word=None, parent=None):
        super().__init__(parent)
        self.words_provider = words_provider
        self.remember_word = remember_word
        self.remove_word = remove_word
        self.model = QStringListModel(self)
        self.completer_ = QCompleter(self.model, self)
        self.completer_.setWidget(self)
        self.completer_.setCompletionMode(QCompleter.PopupCompletion)
        self.completer_.setCaseSensitivity(Qt.CaseInsensitive)
        popup = self.completer_.popup()
        popup.setContextMenuPolicy(Qt.CustomContextMenu)
        popup.customContextMenuRequested.connect(self.show_suggestion_menu)
        self.completer_.activated[str].connect(self.setText)
        self.textEdited.connect(self.show_suggestions)
        self.textEdited.connect(self.remember_completed_words)
        self.editingFinished.connect(self.remember_final_word)

    def remember_completed_words(self, text):
        if not self.remember_word:
            return
        # فقط واژه‌ای ذخیره می‌شود که کاربر با فاصله یا نشانه‌گذاری کامل کرده باشد.
        if text and re.search(r"[\s،؛,.!?؟:]", text[-1]):
            parts = re.split(r"[\s،؛,.!?؟:]+", text[:-1])
            if parts and parts[-1]:
                self.remember_word(parts[-1])

    def remember_final_word(self):
        if self.remember_word:
            parts = re.split(r"[\s،؛,.!?؟:]+", self.text().strip())
            if parts and parts[-1]:
                self.remember_word(parts[-1])

    def show_suggestion_menu(self, position):
        popup = self.completer_.popup()
        index = popup.indexAt(position)
        if not index.isValid() or not self.remove_word:
            return
        word = str(index.data() or "").strip()
        if not word:
            return
        menu = QMenu(popup)
        action = menu.addAction("حذف این واژه از حافظه پیشنهادها")
        if menu.exec(popup.mapToGlobal(position)) is action:
            self.remove_word(word)
            self.show_suggestions(self.text())

    def show_suggestions(self, text):
        key = re.split(r"[\s،؛,.!?؟:]+", text)[-1]
        matches = [w for w in self.words_provider() if key and w.casefold().startswith(key.casefold()) and w.casefold() != key.casefold()]
        self.model.setStringList(matches[:8])
        self.completer_.setCompletionPrefix(key)
        if matches:
            self.completer_.complete()
        else:
            self.completer_.popup().hide()


class SuggestDelegate(QStyledItemDelegate):
    def __init__(self, words_provider, remember_word, remove_word, parent=None):
        super().__init__(parent)
        self.words_provider = words_provider
        self.remember_word = remember_word
        self.remove_word = remove_word

    def createEditor(self, parent, option, index):
        return SuggestEdit(self.words_provider, self.remember_word, self.remove_word, parent)


class Page(QScrollArea):
    def __init__(self, app, title, subtitle):
        super().__init__()
        self.app, self.store = app, app.store
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setObjectName("pageBody")
        self.layout_ = QVBoxLayout(body)
        self.layout_.setContentsMargins(28, 24, 28, 24)
        self.layout_.setSpacing(18)
        for text, name in ((title, "title"), (subtitle, "subtitle")):
            label = QLabel(text)
            label.setObjectName(name)
            self.layout_.addWidget(label)
        self.setWidget(body)

    def refresh(self):
        pass


# ───────────────────────── صفحات ─────────────────────────
class DashboardPage(Page):
    def __init__(self, app):
        super().__init__(app, "داشبورد", "نمای کلی درخواست‌های خرید")
        self.grid = QGridLayout()
        self.grid.setSpacing(16)
        self.cards, self.values = [], []
        for name, caption in (("stat1", "کل درخواست‌ها"), ("stat2", "درخواست‌های امروز"),
                              ("stat3", "کالاهای بانک"), ("stat4", "جمع برآورد")):
            frame = QFrame()
            frame.setObjectName(name)
            frame.setMinimumHeight(112)
            box = QVBoxLayout(frame)
            label, value = QLabel(caption), QLabel()
            value.setObjectName("statValue")
            box.addWidget(label)
            box.addWidget(value)
            add_shadow(frame)
            self.cards.append(frame)
            self.values.append(value)
        self.layout_.addLayout(self.grid)
        frame, box = card("آخرین درخواست‌ها")
        self.table = make_table(["شماره", "موضوع", "واحد", "تاریخ"])
        box.addWidget(self.table)
        box.addLayout(row(button("درخواست جدید", app.new_request, "primary"),
                          button("مشاهده همه سوابق", lambda: app.go(2))))
        self.layout_.addWidget(frame)
        self.layout_.addStretch()
        self.arrange()

    def arrange(self):
        columns = 4 if self.width() > 900 else 2
        for index, frame in enumerate(self.cards):
            self.grid.addWidget(frame, index // columns, index % columns)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange()

    def refresh(self):
        requests = self.store.data["requests"]
        today = datetime.date.today().isoformat()
        total = sum(to_number(i["price"]) or 0 for r in requests for i in r["items"])
        stats = [fa(len(requests)), fa(sum(r.get("created") == today for r in requests)),
                 fa(len(self.store.data["goods"])), money(total)]
        for label, text in zip(self.values, stats):
            label.setText(text)
        recent = requests[::-1][:6]
        self.table.setRowCount(len(recent))
        for index, r in enumerate(recent):
            set_row(self.table, index, [r["number"] or "—", r["subject"], r["unit"], r["date"] or "—"])


class RequestPage(Page):
    FIELDS = [("number", "شماره درخواست", False), ("date", "تاریخ", False),
              ("unit", "نام واحد درخواست‌کننده *", True),
              ("person", "نام و نام خانوادگی درخواست‌کننده *", True), ("subject", "موضوع *", True)]
    KEYS = ["name", "qty", "approved", "price", "note"]

    def __init__(self, app):
        super().__init__(app, "ثبت درخواست خرید", "فیلدهای ستاره‌دار ضروری هستند")
        self.current_id, self.dirty, self.loading = None, False, False
        frame, box = card("مشخصات درخواست")
        grid = QGridLayout()
        grid.setSpacing(10)
        self.inputs = {}
        for index, (key, caption, _) in enumerate(self.FIELDS):
            edit = SuggestEdit(lambda field=key: self.store.suggestions(field),
                                lambda word, field=key: self.store.remember_word(field, word),
                                lambda word, field=key: self.store.forget_suggestion(field, word))
            edit.setPlaceholderText("اختیاری" if key in ("number", "date") else "")
            edit.textChanged.connect(self.mark_dirty)
            self.inputs[key] = edit
            r, c = (index // 2) * 2, index % 2
            span = 2 if key == "subject" else 1
            grid.addWidget(QLabel(caption), r, c, 1, span)
            grid.addWidget(edit, r + 1, c, 1, span)
        box.addLayout(grid)
        box.addLayout(row(button("تاریخ امروز", lambda: self.inputs["date"].setText(jalali_today())),
                          button("شماره خودکار", self.auto_number)))
        self.layout_.addWidget(frame)

        frame, box = card()
        section_header = QHBoxLayout()
        section_header.setDirection(QHBoxLayout.RightToLeft)
        section_title = QLabel("اقلام درخواستی")
        section_title.setObjectName("cardTitle")
        section_header.addWidget(section_title)
        section_header.addStretch()
        section_header.addWidget(button("پرینت درخواست", self.print_request, "primary"))
        box.addLayout(section_header)
        self.table = make_table(["ردیف", "شرح کالا", "مقدار درخواستی", "مقدار تصویبی",
                                 "برآورد قیمت", "ملاحظات"], editable=True)
        header = self.table.horizontalHeader()
        # اندازه ستون‌ها و ارتفاع ردیف‌ها فقط برای راحتی ورود اطلاعات در این صفحه است.
        # چاپ از قالب مستقل Excel / FormRenderer استفاده می‌کند و این اندازه‌ها را نمی‌خواند.
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setStretchLastSection(False)
        for column, width in enumerate((60, 300, 130, 130, 140, 180)):
            self.table.setColumnWidth(column, width)
        self.table.verticalHeader().setVisible(True)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.verticalHeader().setDefaultSectionSize(72)
        self.table.setWordWrap(True)
        self.table.setTextElideMode(Qt.ElideNone)
        self.table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table.setMinimumHeight(360)
        self.table.setItemDelegateForColumn(1, SuggestDelegate(
            lambda: self.store.suggestions("name"),
            lambda word: self.store.remember_word("name", word),
            lambda word: self.store.forget_suggestion("name", word), self.table))
        self.table.setItemDelegateForColumn(2, SuggestDelegate(
            lambda: self.store.suggestions("qty"),
            lambda word: self.store.remember_word("qty", word),
            lambda word: self.store.forget_suggestion("qty", word), self.table))
        self.table.setItemDelegateForColumn(5, SuggestDelegate(
            lambda: self.store.suggestions("note"),
            lambda word: self.store.remember_word("note", word),
            lambda word: self.store.forget_suggestion("note", word), self.table))
        self.table.itemChanged.connect(self.item_changed)
        box.addWidget(self.table)
        self.total = QLabel()
        self.total.setObjectName("cardTitle")
        actions = row(button("افزودن ردیف", self.add_row, "primary"),
                      button("ویرایش خانه", self.edit_cell),
                      button("حذف ردیف", self.remove_row, "danger"))
        actions.addWidget(self.total)
        box.addLayout(actions)
        self.layout_.addWidget(frame)
        self.layout_.addLayout(row(button("ذخیره درخواست", self.save, "primary"),
                                   button("ذخیره و پیش‌نمایش چاپ", self.save_and_print),
                                   button("فرم جدید", app.new_request)))
        self.load(None)

    def mark_dirty(self, *_):
        if not self.loading:
            self.dirty = True

    def load(self, request):
        self.loading = True
        request = request or {"date": jalali_today(), "items": []}
        self.current_id = request.get("id")
        for key, edit in self.inputs.items():
            edit.setText(request.get(key, ""))
        self.table.setRowCount(0)
        for item in request["items"] or [{}]:
            self.add_row(item)
        self.loading = self.dirty = False
        self.update_total()

    def add_row(self, item=None):
        item = item or {}
        index = self.table.rowCount()
        previous, self.loading = self.loading, True
        self.table.insertRow(index)
        set_row(self.table, index, [fa(index + 1)] + [item.get(k, "") for k in self.KEYS])
        self.table.item(index, 0).setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        self.loading = previous
        self.mark_dirty()

    def edit_cell(self):
        index = max(self.table.currentRow(), 0)
        column = max(self.table.currentColumn(), 1)
        if self.table.rowCount():
            self.table.setCurrentCell(index, column)
            self.table.editItem(self.table.item(index, column))

    def remove_row(self):
        index = self.table.currentRow()
        if index < 0:
            QMessageBox.information(self, "حذف ردیف", "ابتدا یک ردیف را انتخاب کنید.")
            return
        if self.table.item(index, 1).text() and not confirm(self, "ردیف انتخاب‌شده حذف شود؟"):
            return
        self.table.removeRow(index)
        for i in range(self.table.rowCount()):
            self.table.item(i, 0).setText(fa(i + 1))
        self.mark_dirty()
        self.update_total()

    def item_changed(self, item):
        if self.loading or item.column() == 0:
            return
        self.mark_dirty()
        self.update_total()

    def items(self):
        result = []
        for r in range(self.table.rowCount()):
            values = [self.table.item(r, c).text().strip() if self.table.item(r, c) else ""
                      for c in range(1, 6)]
            if any(values):
                result.append(dict(zip(self.KEYS, values)))
        return result

    def update_total(self):
        self.total.setText("جمع برآورد: " + money(sum(to_number(i["price"]) or 0 for i in self.items())))

    def auto_number(self):
        numbers = [to_number(r["number"]) for r in self.store.data["requests"]]
        self.inputs["number"].setText(fa(int(max([n for n in numbers if n is not None], default=0)) + 1))

    def save(self):
        self.table.setCurrentItem(None)  # ثبت ویرایشگر باز
        values = {k: e.text().strip() for k, e in self.inputs.items()}
        for key, caption, required in self.FIELDS:
            if required and not values[key]:
                QMessageBox.warning(self, "فیلد ضروری", f"«{caption.rstrip(' *')}» را وارد کنید.")
                self.inputs[key].setFocus()
                return False
        items = self.items()
        if not items or any(not i["name"] for i in items):
            QMessageBox.warning(self, "اقلام", "حداقل یک کالا لازم است و هر ردیف باید شرح داشته باشد.")
            return False
        for item in items:
            # مقدار درخواستی متن آزاد است؛ مانند «1 عدد»، «2 بسته» یا «نیم کیلو».
            # مقدار تصویبی و برآورد قیمت همچنان باید عددی باشند.
            for key in ("approved", "price"):
                if item[key] and to_number(item[key]) is None:
                    QMessageBox.warning(self, "مقدار نامعتبر", f"مقدار «{item[key]}» عدد نیست.")
                    return False
        requests = self.store.data["requests"]
        old_requests = copy.deepcopy(requests)
        old = next((r for r in requests if r.get("id") == self.current_id), None)
        number_key = values["number"].strip().translate(EN_DIGITS)
        duplicate = next((r for r in requests if r.get("id") != self.current_id
                          and r.get("number", "").strip().translate(EN_DIGITS) == number_key and number_key), None)
        if duplicate:
            QMessageBox.warning(self, "شماره تکراری", "این شماره درخواست قبلاً ثبت شده است.")
            self.inputs["number"].setFocus()
            return False
        record = dict(values, items=items, id=self.current_id or uuid.uuid4().hex,
                      created=old.get("created", datetime.date.today().isoformat()) if old else datetime.date.today().isoformat(),
                      signers_snapshot=copy.deepcopy(old.get("signers_snapshot", self.store.data["signers"])
                                                     if old else self.store.data["signers"]))
        if old:
            requests[requests.index(old)] = record
        else:
            requests.append(record)
        if not self.store.save():
            self.store.data["requests"] = old_requests
            return False
        self.current_id, self.dirty = record["id"], False
        self.app.toast("درخواست ذخیره شد")
        return True

    def save_and_print(self):
        if self.save():
            self.app.show_print(self.current_id)

    def print_request(self):
        # ابتدا اطلاعات و ویرایشگر فعال ذخیره می‌شوند؛ سپس چاپ مستقیم اجرا می‌شود.
        if self.save():
            self.app.printing.print_request(self.current_id, self)


class HistoryPage(Page):
    def __init__(self, app):
        super().__init__(app, "سوابق درخواست‌ها", "جستجو، ویرایش، چاپ و حذف")
        frame, box = card()
        self.search = QLineEdit()
        self.search.setPlaceholderText("جستجو در شماره، موضوع، واحد، نام یا کالا…")
        self.search.textChanged.connect(lambda _: self.refresh())
        box.addWidget(self.search)
        self.table = make_table(["شماره", "موضوع", "واحد", "درخواست‌کننده", "تاریخ", "اقلام"])
        self.table.doubleClicked.connect(lambda _: self.open())
        box.addWidget(self.table)
        box.addLayout(row(button("باز کردن و ویرایش", self.open, "primary"),
                          button("پیش‌نمایش چاپ", self.preview), button("حذف", self.delete, "danger")))
        self.layout_.addWidget(frame)
        self.shown = []

    def refresh(self):
        key = self.search.text().strip().translate(EN_DIGITS)

        def text_of(r):
            parts = [r["number"], r["subject"], r["unit"], r["person"]] + [i["name"] for i in r["items"]]
            return " ".join(parts).translate(EN_DIGITS)

        self.shown = [r for r in self.store.data["requests"][::-1] if key in text_of(r)]
        self.table.setRowCount(len(self.shown))
        for index, r in enumerate(self.shown):
            set_row(self.table, index, [r["number"] or "—", r["subject"], r["unit"], r["person"],
                                        r["date"] or "—", fa(len(r["items"]))])

    def selected(self):
        index = self.table.currentRow()
        if 0 <= index < len(self.shown):
            return self.shown[index]
        QMessageBox.information(self, "انتخاب", "ابتدا یک درخواست را انتخاب کنید.")
        return None

    def open(self):
        record = self.selected()
        if record and self.app.discard_ok():
            self.app.request.load(copy.deepcopy(record))
            self.app.go(1)

    def preview(self):
        record = self.selected()
        if record:
            self.app.show_print(record["id"])

    def delete(self):
        record = self.selected()
        if record and confirm(self, f"درخواست «{record['subject']}» حذف شود؟"):
            old_requests = copy.deepcopy(self.store.data["requests"])
            self.store.data["requests"].remove(record)
            if not self.store.save():
                self.store.data["requests"] = old_requests
                return
            if self.app.request.current_id == record["id"]:
                self.app.request.load(None)
            self.refresh()
            self.app.dashboard.refresh()


class GridEditorPage(Page):
    """پایه صفحات دارای جدول ویرایشی."""
    KEYS, HEADERS = [], []

    def __init__(self, app, title, subtitle):
        super().__init__(app, title, subtitle)
        frame, self.box = card()
        self.table = make_table(self.HEADERS, editable=True, stretch_column=0)
        self.table.setMinimumHeight(380)
        self.table.itemChanged.connect(lambda _: self.mark())
        self.box.addWidget(self.table)
        self.layout_.addWidget(frame)
        self.dirty = self.loading = False

    def mark(self):
        if not self.loading:
            self.dirty = True

    def fill(self, records):
        self.loading = True
        self.table.setRowCount(len(records))
        for index, record in enumerate(records):
            set_row(self.table, index, [record.get(k, "") for k in self.KEYS])
        self.loading = False

    def read(self):
        self.table.setCurrentItem(None)
        return [{k: (self.table.item(r, c).text().strip() if self.table.item(r, c) else "")
                 for c, k in enumerate(self.KEYS)} for r in range(self.table.rowCount())]


class CatalogPage(GridEditorPage):
    KEYS, HEADERS = ["name", "unit", "note"], ["نام کالا", "واحد سنجش", "توضیحات"]

    def __init__(self, app):
        super().__init__(app, "بانک اطلاعات کالاها", "نام کالاها در پیشنهاد هوشمند استفاده می‌شود")
        self.search = QLineEdit()
        self.search.setPlaceholderText("جستجوی کالا…")
        self.search.textChanged.connect(lambda _: self.filter())
        self.box.insertWidget(0, self.search)
        self.box.addLayout(row(button("افزودن کالا", self.add, "primary"),
                               button("ذخیره تغییرات", self.save),
                               button("حذف کالا", self.delete, "danger")))

    def refresh(self):
        if not self.dirty:
            self.fill(self.store.data["goods"])
            self.filter()

    def filter(self):
        key = self.search.text().strip()
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 0)
            self.table.setRowHidden(r, key not in (item.text() if item else ""))

    def add(self):
        self.search.clear()
        index = self.table.rowCount()
        self.table.insertRow(index)
        set_row(self.table, index, ["", "عدد", ""])
        self.mark()
        self.table.setCurrentCell(index, 0)
        self.table.editItem(self.table.item(index, 0))

    def delete(self):
        index = self.table.currentRow()
        if index < 0 or self.table.isRowHidden(index):
            QMessageBox.information(self, "حذف", "ابتدا یک کالا را انتخاب کنید.")
        elif confirm(self, "کالای انتخاب‌شده حذف شود؟"):
            self.table.removeRow(index)
            self.save()

    def save(self):
        old_goods = copy.deepcopy(self.store.data["goods"])
        cleaned, seen = [], set()
        for item in self.read():
            name = item["name"].strip()
            key = name.replace("ي", "ی").replace("ك", "ک").casefold()
            if name and key not in seen:
                item["name"] = name
                seen.add(key)
                cleaned.append(item)
        self.store.data["goods"] = cleaned
        if self.store.save():
            self.dirty = False
            self.refresh()
            self.app.dashboard.refresh()
            self.app.toast("بانک کالا ذخیره شد")
        else:
            self.store.data["goods"] = old_goods






class ExcelTemplateEngine:
    """قالب Excel منبع اصلی چیدمان چاپ است."""
    @staticmethod
    def require_openpyxl():
        try:
            import openpyxl
            return openpyxl
        except ImportError as error:
            raise RuntimeError("کتابخانه openpyxl نصب نیست. در CMD اجرا کنید: pip install openpyxl") from error

    @classmethod
    def create_default(cls, path):
        openpyxl = cls.require_openpyxl()
        from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
        from openpyxl.utils import get_column_letter
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "قالب چاپ"
        ws.sheet_view.rightToLeft = True
        for col, width in enumerate([12, 34, 16, 16, 20, 28], 1):
            ws.column_dimensions[get_column_letter(col)].width = width
        ws.merge_cells("A1:F1")
        ws["A1"] = "فرم درخواست خرید"
        ws["A1"].font = Font(name="Tahoma", size=18, bold=True)
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 34
        ws["A2"], ws["D2"] = "نسخه <نسخه>", "صفحه <صفحه> از <تعدادصفحه>"
        ws.merge_cells("A3:C3"); ws.merge_cells("D3:F3")
        ws["A3"], ws["D3"] = "شماره: <شماره>", "تاریخ: <تاریخ>"
        ws.merge_cells("A4:C4"); ws.merge_cells("D4:F4")
        ws["A4"], ws["D4"] = "واحد: <واحد>", "درخواست‌کننده: <درخواست‌کننده>"
        ws.merge_cells("A5:F5"); ws["A5"] = "موضوع: <موضوع>"
        for col, value in enumerate(["ردیف", "شرح کالا", "مقدار درخواستی", "مقدار تصویبی", "برآورد قیمت", "ملاحظات"], 1):
            ws.cell(7, col, value)
        keys = ["ردیف", "شرح", "مقدار", "تصویبی", "قیمت", "ملاحظات"]
        for row in range(8, 18):
            for col, key in enumerate(keys, 1):
                ws.cell(row, col, f"<{key}{row-7}>")
            ws.row_dimensions[row].height = 28
        ws.merge_cells("A18:F18"); ws["A18"] = "جمع برآورد: <جمع>"
        thin = Side(style="thin", color="333333")
        for row in ws.iter_rows(min_row=2, max_row=22, min_col=1, max_col=6):
            for cell in row:
                cell.font = Font(name="Tahoma", size=10, bold=cell.row == 7)
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                if 7 <= cell.row <= 17:
                    cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
                if cell.row == 7:
                    cell.fill = PatternFill("solid", fgColor="DCEAF5")
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 1
        ws.page_setup.orientation = "portrait"; ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.print_area = "A1:F18"
        wb.save(path)

    @classmethod
    def validate_template(cls, template_path):
        """بررسی ساختار فایل قالب بدون تغییر دادن آن."""
        openpyxl = cls.require_openpyxl()
        if not os.path.isfile(template_path):
            raise FileNotFoundError(template_path)
        if not str(template_path).lower().endswith(".xlsx"):
            raise ValueError("قالب چاپ باید با فرمت XLSX باشد.")
        wb = openpyxl.load_workbook(template_path, read_only=False, data_only=False)
        try:
            if not wb.worksheets:
                raise ValueError("فایل Excel هیچ برگه‌ای برای چاپ ندارد.")
            ws = wb.active
            if ws.max_row < 1 or ws.max_column < 1:
                raise ValueError("برگه فعال قالب چاپ خالی است.")
            return True
        finally:
            wb.close()

    @classmethod
    def build(cls, template_path, record, copy_names, output_path, paper_size="A4"):
        openpyxl = cls.require_openpyxl()
        cls.validate_template(template_path)
        wb = openpyxl.load_workbook(template_path)
        base = wb.active
        source = wb.copy_worksheet(base)
        for sheet in list(wb.worksheets):
            if sheet is not base and sheet is not source:
                sheet.sheet_state = "hidden"
        first = True
        items = record.get("items", [])
        pages = max(1, (len(items) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
        for copy_name in copy_names:
            for page in range(pages):
                ws = base if first else wb.copy_worksheet(source)
                if not first:
                    for image in getattr(base, "_images", []):
                        ws.add_image(copy.deepcopy(image))
                first = False
                ws.title = (("حسابداری" if copy_name == "حسابداری" else "انبار") + f"-{page+1}")[:31]
                values = {
                    "<شماره>": fa(record.get("number", "")), "<تاریخ>": fa(record.get("date", "")),
                    "<واحد>": record.get("unit", ""), "<درخواست‌کننده>": record.get("person", ""),
                    "<موضوع>": record.get("subject", ""), "<نسخه>": copy_name,
                    "<صفحه>": fa(page + 1), "<تعدادصفحه>": fa(pages),
                    "<جمع>": money(sum(to_number(i.get("price", "")) or 0 for i in items))
                }
                page_items = items[page * ITEMS_PER_PAGE:(page + 1) * ITEMS_PER_PAGE]
                keys = ("ردیف", "شرح", "مقدار", "تصویبی", "قیمت", "ملاحظات")
                for idx in range(1, ITEMS_PER_PAGE + 1):
                    item = page_items[idx - 1] if idx <= len(page_items) else {}
                    price = to_number(item.get("price", ""))
                    vals = [fa(page * ITEMS_PER_PAGE + idx), item.get("name", ""), fa(item.get("qty", "")),
                            fa(item.get("approved", "")), money(price) if price is not None else "", item.get("note", "")]
                    for key, value in zip(keys, vals):
                        values[f"<{key}{idx}>"] = value
                for row in ws.iter_rows():
                    for cell in row:
                        if isinstance(cell.value, str):
                            for token, value in values.items():
                                cell.value = cell.value.replace(token, str(value))
                ws.sheet_view.rightToLeft = True
                ws.sheet_properties.pageSetUpPr.fitToPage = True
                ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 1
                ws.page_setup.paperSize = ws.PAPERSIZE_A5 if paper_size == "A5" else ws.PAPERSIZE_A4
                # محدوده چاپ قدیمی قالب ممکن است ردیف‌های تازه را بیرون بگذارد؛
                # محدوده فعلی را با تمام سلول‌های استفاده‌شده ادغام می‌کنیم.
                from openpyxl.utils import range_boundaries, get_column_letter
                used_area = ws.calculate_dimension()
                if ws.print_area:
                    try:
                        old_area = str(ws.print_area).replace("$", "").split("!")[-1]
                        min_col, min_row, max_col, max_row = range_boundaries(old_area)
                        used_min_col, used_min_row, used_max_col, used_max_row = range_boundaries(used_area)
                        min_col = min(min_col, used_min_col)
                        min_row = min(min_row, used_min_row)
                        max_col = max(max_col, used_max_col)
                        max_row = max(max_row, used_max_row)
                        used_area = (f"{get_column_letter(min_col)}{min_row}:"
                                     f"{get_column_letter(max_col)}{max_row}")
                    except (TypeError, ValueError):
                        pass
                ws.print_area = used_area
        wb.remove(source)
        wb.save(output_path)

    @staticmethod
    def excel_preview(workbook_path):
        script = r"""
$ErrorActionPreference = 'Stop'
$excel = $null
$book = $null
try {
  $excel = New-Object -ComObject Excel.Application
  $excel.Visible = $true
  $excel.DisplayAlerts = $false
  $book = $excel.Workbooks.Open($env:PRINTER_XLSX)
  # پنجره پیش‌نمایش واقعی Excel باز می‌ماند تا کاربر آن را ببندد.
  $book.PrintPreview()
} finally {
  if ($book -ne $null) { $book.Close($false) }
  if ($excel -ne $null) { $excel.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel) }
}
"""
        encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        env = os.environ.copy()
        env["PRINTER_XLSX"] = workbook_path
        result = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                 "-EncodedCommand", encoded], env=env, capture_output=True,
                                text=True, timeout=600)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout or "نمایش پیش‌نمایش Excel ناموفق بود.").strip())

    @staticmethod
    def excel_action(workbook_path, output_pdf=None, printer_name=None):
        script = r"""
$ErrorActionPreference = 'Stop'
$excel = $null
$book = $null
try {
  $excel = New-Object -ComObject Excel.Application
  $excel.Visible = $false
  $excel.DisplayAlerts = $false
  if ($env:PRINTER_NAME) {
    $target = Get-CimInstance Win32_Printer | Where-Object { $_.Name -eq $env:PRINTER_NAME } | Select-Object -First 1
    if ($target -eq $null) { throw "چاپگر انتخاب‌شده در ویندوز پیدا نشد: $env:PRINTER_NAME" }
    $activePrinter = "$($target.Name) on $($target.PortName)"
    try { $excel.ActivePrinter = $activePrinter }
    catch { $excel.ActivePrinter = $target.Name }
  }
  $book = $excel.Workbooks.Open($env:PRINTER_XLSX)
  if ($env:PRINTER_MODE -eq 'pdf') { $book.ExportAsFixedFormat(0, $env:PRINTER_PDF) }
  else { $book.PrintOut() }
} finally {
  if ($book -ne $null) { $book.Close($false) }
  if ($excel -ne $null) { $excel.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel) }
}
"""
        encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        env = os.environ.copy()
        env["PRINTER_XLSX"] = workbook_path
        env["PRINTER_NAME"] = printer_name or ""
        env["PRINTER_MODE"] = "pdf" if output_pdf else "print"
        if output_pdf: env["PRINTER_PDF"] = output_pdf
        result = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                 "-EncodedCommand", encoded], env=env, capture_output=True,
                                text=True, timeout=180)
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout or "اجرای Excel ناموفق بود.").strip())
        if output_pdf and (not os.path.isfile(output_pdf) or os.path.getsize(output_pdf) == 0):
            raise RuntimeError("Excel فایل PDF را ایجاد نکرد.")


class FormRenderer:
    """ترسیم فرم در مختصات منطقی ۱۰۰۰×۱۴۱۴ (نسبت A4 و A5 یکسان است)."""
    W, H = 1000, 1414

    def __init__(self, request, signers, family, template_elements=None):
        self.request, self.signers, self.family = request, request.get('signers_snapshot', signers), family
        self.template_elements = template_elements or []

    def page_count(self):
        return max(1, -(-len(self.request["items"]) // ITEMS_PER_PAGE))

    def text(self, painter, rect, value, size=18, bold=False, align=Qt.AlignCenter):
        option = QTextOption(align | Qt.AlignVCenter | Qt.AlignAbsolute)
        option.setTextDirection(Qt.RightToLeft)
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        inner = rect.adjusted(6, 2, -6, -2)
        font = QFont(self.family)
        font.setBold(bold)
        while True:  # کوچک‌کردن قلم تا متن کامل جا شود
            font.setPixelSize(size)
            painter.setFont(font)
            flags = int(Qt.TextWordWrap | Qt.TextWrapAnywhere)
            needed = painter.fontMetrics().boundingRect(inner.toRect(), flags, value)
            if size <= 7 or needed.height() <= inner.height():
                break
            size -= 1
        painter.drawText(inner, value, option)

    def paint(self, painter, page, copy_name):
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setLayoutDirection(Qt.RightToLeft)
        painter.setPen(QPen(QColor("#2d3440"), 1.4))
        r = self.request
        self.text(painter, QRectF(200, 40, 600, 60), "فرم درخواست خرید", 34, True)
        self.text(painter, QRectF(40, 40, 160, 30), "نسخه " + copy_name, 18, True)
        self.text(painter, QRectF(40, 75, 160, 30), f"صفحه {fa(page + 1)} از {fa(self.page_count())}", 17)
        info = [(QRectF(500, 130, 460, 46), "شماره: " + fa(r["number"])),
                (QRectF(40, 130, 460, 46), "تاریخ: " + fa(r["date"])),
                (QRectF(500, 176, 460, 56), "واحد: " + r["unit"]),
                (QRectF(40, 176, 460, 56), "درخواست‌کننده: " + r["person"]),
                (QRectF(40, 232, 920, 70), "موضوع: " + r["subject"])]
        for rect, value in info:
            painter.drawRect(rect)
            self.text(painter, rect, value, 19, align=Qt.AlignRight)
        columns = [("ردیف", 60), ("شرح کالا", 330), ("مقدار درخواستی", 120),
                   ("مقدار تصویبی", 120), ("برآورد قیمت", 140), ("ملاحظات", 150)]
        items = r["items"][page * ITEMS_PER_PAGE:(page + 1) * ITEMS_PER_PAGE]
        y = 320
        for line in range(-1, ITEMS_PER_PAGE):
            height = 50 if line < 0 else 66
            if line < 0:
                values = [c[0] for c in columns]
                painter.fillRect(QRectF(40, y, 920, height), QColor("#e8f1f8"))
            elif line < len(items):
                i = items[line]
                price = to_number(i.get("price", ""))
                values = [fa(page * ITEMS_PER_PAGE + line + 1), i.get("name", ""), fa(i.get("qty", "")),
                          fa(i.get("approved", "")), money(price) if price is not None else "", i.get("note", "")]
            else:
                values = [""] * 6
            x = 960
            for (_, width), value in zip(columns, values):
                x -= width
                rect = QRectF(x, y, width, height)
                painter.drawRect(rect)
                self.text(painter, rect, value, 17, line < 0)
            y += height
        if page == self.page_count() - 1:
            total = sum(to_number(i["price"]) or 0 for i in r["items"])
            self.text(painter, QRectF(40, y + 4, 920, 36), "جمع برآورد: " + money(total),
                      19, True, Qt.AlignRight)
        for element in self.template_elements:
            if element.get("page", "all") not in ("all", str(page)):
                continue
            rect = QRectF(float(element.get("x", 80)), float(element.get("y", 500)),
                          max(10, float(element.get("w", 220))), max(10, float(element.get("h", 60))))
            painter.save()
            painter.translate(rect.center())
            painter.rotate(float(element.get("rotation", 0)))
            rect.moveCenter(QPoint(0, 0))
            color = QColor(element.get("color", "#222222"))
            painter.setPen(QPen(color, max(1, float(element.get("line", 1)))))
            if element.get("kind") == "box":
                painter.drawRect(rect)
            elif element.get("kind") == "line":
                painter.drawLine(rect.topLeft(), rect.bottomRight())
            else:
                font = QFont(self.family)
                font.setPixelSize(max(7, int(element.get("size", 20))))
                font.setBold(bool(element.get("bold", False)))
                painter.setFont(font)
                painter.drawText(rect.adjusted(4, 2, -4, -2), int(Qt.AlignCenter | Qt.TextWordWrap), str(element.get("text", "متن جدید")))
            painter.restore()


class TemplateItem(QGraphicsRectItem):
    def __init__(self, data):
        self.data = copy.deepcopy(data)
        super().__init__(0, 0, max(10, float(data.get("w", 220))), max(10, float(data.get("h", 60))))
        self.setPos(float(data.get("x", 80)), float(data.get("y", 500)))
        self.setRotation(float(data.get("rotation", 0)))
        self.setFlags(QGraphicsRectItem.ItemIsMovable | QGraphicsRectItem.ItemIsSelectable |
                      QGraphicsRectItem.ItemSendsGeometryChanges)
        self.setPen(QPen(QColor("#1687d9"), 2, Qt.DashLine))
        self.setBrush(QColor(40, 130, 210, 24))
        self.label = QGraphicsTextItem(self)
        self.label.setDefaultTextColor(QColor("#202a36"))
        self.label.setPlainText(str(data.get("text", "متن جدید")) if data.get("kind") == "text" else ("کادر" if data.get("kind") == "box" else "خط"))
        self.label.setPos(5, 4)
        self.label.setTextWidth(max(20, self.rect().width()-10))
    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.data["x"], self.data["y"] = self.pos().x(), self.pos().y()


class PrintPage(Page):
    def __init__(self, app):
        super().__init__(app, "مرکز چاپ و PDF", "پیش‌نمایش دو نسخه حسابداری و انبار")
        # قاب یکپارچه و شکیل برای تمام بخش‌های صفحه چاپ
        workspace = QFrame()
        workspace.setObjectName("printWorkspace")
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(16, 16, 16, 16)
        workspace_layout.setSpacing(16)
        add_shadow(workspace)

        frame, box = card()
        frame.setObjectName("printControlCard")
        self.requests, self.copies, self.paper = QComboBox(), QComboBox(), QComboBox()
        self.requests.setMinimumWidth(220)
        self.copies.addItems(["هر دو نسخه", "حسابداری", "انبار"])
        self.paper.addItems(["A4", "A5"])
        for combo in (self.requests, self.copies, self.paper):
            combo.currentIndexChanged.connect(lambda _: self.render_preview())
        self.requests.currentIndexChanged.connect(lambda _: self.rebuild_editor())
        box.addLayout(row(QLabel("درخواست:"), self.requests))
        box.addLayout(row(QLabel("نسخه:"), self.copies, QLabel("کاغذ:"), self.paper))
        self.separate_pdf = QCheckBox("ذخیره نسخه حسابداری و انبار در دو فایل جدا")
        box.addWidget(self.separate_pdf)
        box.addLayout(row(button("ذخیره PDF", self.export_pdf, "primary", QStyle.SP_DialogSaveButton),
                          button("چاپ", self.print_form)))
        workspace_layout.addWidget(frame)

        office_frame, office_box = card("قالب اصلی چاپ Excel")
        self.template_info = QLabel()
        self.template_info.setWordWrap(True)
        office_box.addWidget(self.template_info)
        office_box.addLayout(row(
            button("ویرایش قالب چاپ در Excel", self.open_office_template, "primary"),
            button("انتخاب فایل Excel", self.choose_office_template)
        ))
        office_box.addLayout(row(
            button("افزودن نشان سازمانی (عکس)", self.copy_logo_to_clipboard),
            button("حذف انتخاب قالب", self.clear_office_template, "danger")
        ))
        office_box.addWidget(button("راهنمای ویرایش قالب چاپ", self.show_template_help))
        workspace_layout.addWidget(office_frame)
        self.refresh_template_info()

        preview_frame = QFrame()
        preview_frame.setObjectName("printPreviewFrame")
        preview_layout = QVBoxLayout(preview_frame)
        preview_layout.setContentsMargins(12, 12, 12, 12)
        preview_layout.setSpacing(12)
        preview_title = QLabel("پیش‌نمایش و خروجی چاپ")
        preview_title.setObjectName("printPreviewTitle")
        preview_layout.addWidget(preview_title)
        self.preview = QVBoxLayout()
        self.preview.setSpacing(16)
        preview_layout.addLayout(self.preview)
        workspace_layout.addWidget(preview_frame)
        self.layout_.addWidget(workspace)
        tools_frame, tools = card("ویرایشگر قالب چاپ — عناصر سفارشی")
        self.scene = QGraphicsScene(0, 0, 1000, 1414, self)
        self.editor_view = QGraphicsView(self.scene)
        self.editor_view.setMinimumHeight(420)
        self.editor_view.setSceneRect(0, 0, 1000, 1414)
        self.editor_view.setDragMode(QGraphicsView.RubberBandDrag)
        self.editor_view.setStyleSheet("QGraphicsView {background:#eef2f6;border:1px solid #b8c5d3;}")
        tools.addWidget(self.editor_view)
        tools.addLayout(row(button("افزودن متن", lambda: self.add_element("text"), "primary"),
                            button("افزودن کادر", lambda: self.add_element("box")),
                            button("افزودن خط", lambda: self.add_element("line")),
                            button("حذف انتخاب", self.delete_element, "danger")))
        self.x_spin, self.y_spin = QSpinBox(), QSpinBox()
        self.w_spin, self.h_spin = QSpinBox(), QSpinBox()
        self.rot_spin, self.size_spin = QSpinBox(), QSpinBox()
        for spin, maximum in ((self.x_spin,1000),(self.y_spin,1414),(self.w_spin,1000),(self.h_spin,1414)):
            spin.setRange(0, maximum)
        self.w_spin.setMinimum(10); self.h_spin.setMinimum(10)
        self.rot_spin.setRange(-360,360); self.size_spin.setRange(7,100); self.size_spin.setValue(20)
        self.text_edit = QLineEdit(); self.text_edit.setPlaceholderText("متن عنصر انتخاب‌شده")
        tools.addLayout(row(QLabel("X"),self.x_spin,QLabel("Y"),self.y_spin,QLabel("عرض"),self.w_spin,QLabel("ارتفاع"),self.h_spin,stretch=False))
        tools.addLayout(row(QLabel("چرخش"),self.rot_spin,QLabel("اندازه قلم"),self.size_spin,self.text_edit,stretch=False))
        tools.addLayout(row(button("اعمال تغییرات", self.apply_element, "primary"),
                            button("ذخیره قالب", self.save_template, "primary"),
                            button("بازگردانی قالب اولیه", self.reset_template, "danger")))
        workspace_layout.addWidget(tools_frame)
        tools_frame.setVisible(False)
        self.editor_frame = tools_frame
        self.scene.selectionChanged.connect(self.load_selected)
        for spin in (self.x_spin,self.y_spin,self.w_spin,self.h_spin,self.rot_spin):
            spin.valueChanged.connect(self.apply_element)
        self.layout_.addStretch()

    def template_folder(self):
        folder = os.path.join(os.path.dirname(self.store.path), "templates")
        os.makedirs(folder, exist_ok=True)
        return folder

    def refresh_template_info(self):
        path = self.store.data["settings"].get("template_path", "")
        if path and os.path.isfile(path):
            self.template_info.setText("قالب فعال: " + os.path.basename(path))
        else:
            self.template_info.setText("قالبی انتخاب نشده است.")

    def choose_office_template(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب قالب Excel", "", "قالب Excel (*.xlsx)")
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        if ext != ".xlsx":
            QMessageBox.warning(self, "قالب", "فقط فایل XLSX پشتیبانی می‌شود.")
            return
        try:
            ExcelTemplateEngine.validate_template(path)
            target = os.path.join(self.template_folder(), "purchase_template.xlsx")
            if os.path.abspath(path) != os.path.abspath(target):
                shutil.copy2(path, target)
            old_path = self.store.data["settings"].get("template_path", "")
            self.store.data["settings"]["template_path"] = target
            if self.store.save():
                self.refresh_template_info()
                self.app.toast("قالب ذخیره شد")
            else:
                self.store.data["settings"]["template_path"] = old_path
        except Exception as error:
            show_error(self, "قالب Excel", "کپی فایل قالب انجام نشد.", error)

    def open_office_template(self):
        path = self.store.data["settings"].get("template_path", "")
        try:
            if not path or not os.path.isfile(path) or not path.lower().endswith(".xlsx"):
                old_path = self.store.data["settings"].get("template_path", "")
                path = os.path.join(self.template_folder(), "purchase_template.xlsx")
                ExcelTemplateEngine.create_default(path)
                self.store.data["settings"]["template_path"] = path
                if not self.store.save():
                    self.store.data["settings"]["template_path"] = old_path
                    return
                self.refresh_template_info()
            ExcelTemplateEngine.validate_template(path)
            os.startfile(path)
        except Exception as error:
            show_error(self, "قالب Excel", "باز کردن یا ساخت قالب چاپ انجام نشد.", error)

    def copy_logo_to_clipboard(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "انتخاب تصویر نشان سازمانی", "",
            "تصاویر (*.png *.jpg *.jpeg *.bmp *.gif)")
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            QMessageBox.warning(self, "تصویر", "فایل تصویر قابل خواندن نیست.")
            return
        try:
            folder = self.template_folder()
            ext = os.path.splitext(path)[1].lower() or ".png"
            target = os.path.join(folder, "organization_logo" + ext)
            if os.path.abspath(path) != os.path.abspath(target):
                shutil.copy2(path, target)
            QApplication.clipboard().setImage(image)
            old_logo_path = self.store.data["settings"].get("logo_path", "")
            self.store.data["settings"]["logo_path"] = target
            if not self.store.save():
                self.store.data["settings"]["logo_path"] = old_logo_path
                return
            self.open_office_template()
            QMessageBox.information(
                self, "نشان سازمانی",
                "تصویر نشان در حافظه موقت کپی شد. در Word یا Excel روی محل موردنظر کلیک کنید و Ctrl+V بزنید؛ سپس اندازه و جای آن را تنظیم و فایل قالب را ذخیره کنید.")
        except Exception as error:
            show_error(self, "نشان سازمانی", "ذخیره یا آماده‌سازی تصویر نشان سازمانی انجام نشد.", error)

    def clear_office_template(self):
        old_path = self.store.data["settings"].get("template_path", "")
        self.store.data["settings"]["template_path"] = ""
        if self.store.save():
            self.refresh_template_info()
            self.app.toast("قالب فعال حذف شد")
        else:
            self.store.data["settings"]["template_path"] = old_path

    def template_data(self):
        result = []
        for item in self.scene.items():
            if isinstance(item, TemplateItem):
                d = copy.deepcopy(item.data)
                d.update(x=item.pos().x(), y=item.pos().y(), w=item.rect().width(), h=item.rect().height(), rotation=item.rotation())
                if item.data.get("kind") == "text":
                    d["text"] = item.label.toPlainText()
                result.append(d)
        return result

    def rebuild_editor(self):
        """نمایش فرم واقعی چاپ به‌عنوان زمینه و عناصر سفارشی روی همان صفحه."""
        self.scene.clear()
        record = next((r for r in self.store.data["requests"]
                       if r["id"] == self.requests.currentData()), None)
        if record is None and self.store.data["requests"]:
            record = self.store.data["requests"][-1]
        if record is not None:
            renderer = FormRenderer(record, [], QApplication.font().family(), [])
            image = QImage(renderer.W, renderer.H, QImage.Format_ARGB32)
            image.fill(Qt.white)
            painter = QPainter(image)
            renderer.paint(painter, 0, "حسابداری")
            painter.end()
            background = self.scene.addPixmap(QPixmap.fromImage(image))
            background.setZValue(-10000)
            background.setAcceptedMouseButtons(Qt.NoButton)
        for data in self.store.data["settings"].get("template_elements", []):
            item = TemplateItem(data)
            item.setZValue(10)
            self.scene.addItem(item)

    def add_element(self, kind):
        data = {"kind":kind,"x":100,"y":450,"w":220,"h":60,"rotation":0,"text":"متن جدید","size":20,"color":"#222222","line":1,"page":"all"}
        item = TemplateItem(data); self.scene.addItem(item); item.setSelected(True); self.load_selected()

    def selected_item(self):
        return next((i for i in self.scene.selectedItems() if isinstance(i, TemplateItem)), None)

    def load_selected(self):
        item = self.selected_item()
        if not item: return
        for spin in (self.x_spin,self.y_spin,self.w_spin,self.h_spin,self.rot_spin): spin.blockSignals(True)
        self.x_spin.setValue(int(item.pos().x())); self.y_spin.setValue(int(item.pos().y()))
        self.w_spin.setValue(int(item.rect().width())); self.h_spin.setValue(int(item.rect().height()))
        self.rot_spin.setValue(int(item.rotation()))
        self.text_edit.setText(item.data.get("text","")); self.size_spin.setValue(int(item.data.get("size",20)))
        for spin in (self.x_spin,self.y_spin,self.w_spin,self.h_spin,self.rot_spin): spin.blockSignals(False)

    def apply_element(self, *_):
        item = self.selected_item()
        if not item: return
        item.setPos(self.x_spin.value(),self.y_spin.value()); item.setRect(0,0,self.w_spin.value(),self.h_spin.value())
        item.setRotation(self.rot_spin.value()); item.label.setTextWidth(max(20,item.rect().width()-10))
        if item.data.get("kind") == "text": item.label.setPlainText(self.text_edit.text())
        item.data.update(text=self.text_edit.text(),size=self.size_spin.value(),x=item.pos().x(),y=item.pos().y(),w=item.rect().width(),h=item.rect().height(),rotation=item.rotation())
        self.render_preview()

    def delete_element(self):
        item=self.selected_item()
        if item: self.scene.removeItem(item); self.render_preview()

    def save_template(self):
        old_elements = copy.deepcopy(self.store.data["settings"].get("template_elements", []))
        self.store.data["settings"]["template_elements"] = self.template_data()
        if self.store.save():
            self.render_preview()
            self.app.toast("قالب سفارشی ذخیره شد")
        else:
            self.store.data["settings"]["template_elements"] = old_elements

    def reset_template(self):
        if not confirm(self, "تمام عناصر سفارشی حذف و قالب پایه بازیابی شود؟"):
            return
        old_elements = copy.deepcopy(self.store.data["settings"].get("template_elements", []))
        self.store.data["settings"]["template_elements"] = []
        if self.store.save():
            self.rebuild_editor()
            self.render_preview()
        else:
            self.store.data["settings"]["template_elements"] = old_elements
            self.rebuild_editor()

    def refresh(self, select=None):
        select = select or self.requests.currentData()
        self.requests.blockSignals(True)
        self.requests.clear()
        for r in self.store.data["requests"][::-1]:
            self.requests.addItem(f"{r['number'] or '—'} | {r['subject']}", r["id"])
        index = self.requests.findData(select)
        if index >= 0:
            self.requests.setCurrentIndex(index)
        self.requests.blockSignals(False)
        self.rebuild_editor()
        self.render_preview()

    def job(self):
        record = next((r for r in self.store.data["requests"]
                       if r["id"] == self.requests.currentData()), None)
        if not record:
            return None, []
        renderer = FormRenderer(record, [], QApplication.font().family(), self.store.data["settings"].get("template_elements", []))
        choice = self.copies.currentText()
        names = ["حسابداری", "انبار"] if self.copies.currentIndex() == 0 else [choice]
        return renderer, [(n, p) for n in names for p in range(renderer.page_count())]

    def show_template_help(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("راهنمای قالب چاپ")
        dialog.setTextFormat(Qt.PlainText)
        dialog.setIcon(QMessageBox.Information)
        dialog.setText("راهنمای کوتاه ویرایش قالب در Excel")
        dialog.setInformativeText(
            "برای تغییر ظاهر برگه، فایل قالب را در Excel باز کنید. "
            "می‌توانید اندازه سلول‌ها و ستون‌ها، ادغام خانه‌ها، رنگ و قلم، "
            "کادرها و محل قرارگیری فیلدها را تغییر دهید. "
            "برای افزودن لوگو، از دکمه «افزودن نشان سازمانی (عکس)» استفاده کنید؛ "
            "سپس تصویر کپی‌شده را در Excel با Ctrl+V درج و فایل قالب را ذخیره کنید. "
            "خروجی چاپ و PDF از همین قالب ذخیره‌شده ساخته می‌شود."
        )
        dialog.setDetailedText(
            "مهم: نشانه‌های داخل قالب را دقیقاً حفظ کنید؛ نام و املای آن‌ها را تغییر ندهید.\n\n"
            "<تاریخ>، <شماره>، <واحد>، <درخواست‌کننده>، <موضوع>، <جمع>، "
            "<نسخه>، <صفحه>، <تعدادصفحه>\n"
            "<ردیف1> تا <ردیف10>\n"
            "<شرح1> تا <شرح10>\n"
            "<مقدار1> تا <مقدار10>\n"
            "<تصویبی1> تا <تصویبی10>\n"
            "<قیمت1> تا <قیمت10>\n"
            "<ملاحظات1> تا <ملاحظات10>"
        )
        dialog.setStandardButtons(QMessageBox.Ok)
        dialog.setDefaultButton(QMessageBox.Ok)
        dialog.setMinimumWidth(520)
        dialog.exec()

    def render_preview(self):
        while self.preview.count():
            widget = self.preview.takeAt(0).widget()
            if widget:
                widget.deleteLater()
        label = QLabel(
            "چیدمان نهایی چاپ و PDF مستقیماً از قالب Excel ذخیره‌شده ساخته می‌شود. "
            "برای مشاهده پیش‌نمایش واقعی، دکمه «چاپ» را بزنید؛ پیش‌نمایش خود Microsoft Excel باز می‌شود "
            "و پیش از ارسال کار به چاپگر، تأیید جداگانه از شما گرفته خواهد شد. "
            "تغییر اندازه جدول ورود اطلاعات، ظاهر قالب چاپ را تغییر نمی‌دهد."
        )
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignCenter)
        label.setMinimumHeight(110)
        self.preview.addWidget(label)

    def page_size(self):
        return QPageSize(QPageSize.A4 if self.paper.currentText() == "A4" else QPageSize.A5)

    def draw_job(self, device, renderer, pages):
        painter = QPainter()
        if not painter.begin(device):
            return False
        for index, (name, page) in enumerate(pages):
            if index:
                device.newPage()
            area = painter.viewport()
            scale = min(area.width() / renderer.W, area.height() / renderer.H)
            painter.save()
            painter.translate((area.width() - renderer.W * scale) / 2, 0)
            painter.scale(scale, scale)
            renderer.paint(painter, page, name)
            painter.restore()
        return painter.end()

    def _make_excel_output(self, names):
        record = next((r for r in self.store.data["requests"]
                       if r["id"] == self.requests.currentData()), None)
        if not record:
            raise RuntimeError("ابتدا یک درخواست ذخیره‌شده انتخاب کنید.")
        template = self.store.data["settings"].get("template_path", "")
        if not template or not os.path.isfile(template) or not template.lower().endswith(".xlsx"):
            old_path = self.store.data["settings"].get("template_path", "")
            template = os.path.join(self.template_folder(), "purchase_template.xlsx")
            ExcelTemplateEngine.create_default(template)
            self.store.data["settings"]["template_path"] = template
            if not self.store.save():
                self.store.data["settings"]["template_path"] = old_path
                raise RuntimeError("مسیر قالب ذخیره نشد.")
            self.refresh_template_info()
        output = os.path.join(tempfile.gettempdir(), "purchase-print-" + uuid.uuid4().hex + ".xlsx")
        ExcelTemplateEngine.build(template, record, names, output, self.paper.currentText())
        return output

    def export_pdf(self):
        if not self.requests.currentData():
            QMessageBox.information(self, "PDF", "ابتدا یک درخواست ذخیره‌شده انتخاب کنید.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "ذخیره PDF", "purchase-request.pdf", "PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        names = ["حسابداری", "انبار"] if self.copies.currentIndex() == 0 else [self.copies.currentText()]
        try:
            if self.separate_pdf.isChecked() and len(names) == 2:
                base, _ = os.path.splitext(path)
                for name, suffix in (("حسابداری", "-hesabdari.pdf"), ("انبار", "-anbar.pdf")):
                    book = self._make_excel_output([name])
                    try:
                        ExcelTemplateEngine.excel_action(book, base + suffix)
                    finally:
                        if os.path.exists(book): os.remove(book)
                self.app.toast("دو فایل PDF از قالب Excel ساخته شد")
            else:
                book = self._make_excel_output(names)
                try:
                    ExcelTemplateEngine.excel_action(book, path)
                finally:
                    if os.path.exists(book): os.remove(book)
                self.app.toast("PDF از قالب Excel ذخیره شد")
        except Exception as error:
            show_error(self, "خروجی PDF", "ساخت فایل PDF انجام نشد. برای این عملیات باید Microsoft Excel روی ویندوز نصب باشد.", error)

    def print_request(self, request_id, parent=None):
        # انتخاب درخواست در مرکز چاپ بدون جابه‌جایی کاربر به سربرگ چاپ
        self.refresh(request_id)
        self.print_form(parent)

    def print_form(self, parent=None):
        host = parent or self
        if not self.requests.currentData():
            QMessageBox.information(host, "چاپ", "ابتدا یک درخواست ذخیره‌شده انتخاب کنید.")
            return
        names = ["حسابداری", "انبار"] if self.copies.currentIndex() == 0 else [self.copies.currentText()]
        book = None
        try:
            # پیش‌نمایش واقعی خود Excel، بر اساس همان قالب و تنظیمات چاپ.
            book = self._make_excel_output(names)
            ExcelTemplateEngine.excel_preview(book)
            answer = QMessageBox.question(
                host, "تأیید چاپ",
                "پیش‌نمایش Excel بسته شد. آیا می‌خواهید چاپ را ادامه دهید؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes
            )
            if answer != QMessageBox.Yes:
                return
            printer = QPrinter(QPrinter.HighResolution)
            dialog = QPrintDialog(printer, host)
            dialog.setWindowTitle("انتخاب چاپگر ویندوز")
            if dialog.exec() != QDialog.Accepted:
                return
            printer_name = printer.printerName().strip()
            if not printer_name:
                QMessageBox.warning(host, "چاپ", "چاپگری انتخاب نشده است.")
                return
            ExcelTemplateEngine.excel_action(book, printer_name=printer_name)
            self.app.toast(f"درخواست برای چاپگر «{printer_name}» ارسال شد")
        except Exception as error:
            show_error(host, "پیش‌نمایش و چاپ", "پیش‌نمایش یا چاپ انجام نشد. برای این عملیات باید Microsoft Excel روی ویندوز نصب باشد.", error)
        finally:
            if book and os.path.exists(book):
                try: os.remove(book)
                except OSError: pass


class SettingsPage(Page):
    def __init__(self, app):
        super().__init__(app, "تنظیمات", "ظاهر برنامه")
        settings = self.store.data["settings"]
        frame, box = card("قلم و جلوه‌ها")
        self.font_box = QFontComboBox()
        saved_font = settings.get("font") or QApplication.font().family()
        self.font_box.setCurrentFont(QFont(saved_font))
        self.size = QSpinBox()
        self.size.setRange(8, 16)
        self.size.setValue(settings["size"])
        self.animations = QCheckBox("انیمیشن جابه‌جایی صفحات")
        self.animations.setChecked(settings["animations"])
        box.addLayout(row(QLabel("قلم:"), self.font_box))
        box.addLayout(row(QLabel("اندازه:"), self.size))
        box.addWidget(self.animations)
        box.addLayout(row(button("اعمال و ذخیره", self.apply, "primary")))
        box.addLayout(row(button("تهیه نسخه پشتیبان", self.backup, "primary"),
                          button("بازیابی نسخه پشتیبان", self.restore, "danger")))
        info = QLabel("محل ذخیره اطلاعات:\n" + self.store.path)
        info.setWordWrap(True)
        info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.addWidget(info)
        self.layout_.addWidget(frame)
        self.layout_.addStretch()

    def apply(self):
        settings = self.store.data["settings"]
        old_settings = copy.deepcopy(settings)
        settings.update({"font": self.font_box.currentFont().family(),
                         "size": self.size.value(),
                         "animations": self.animations.isChecked()})
        if self.store.save():
            self.app.apply_style()
            self.app.toast("تنظیمات ذخیره شد")
        else:
            self.store.data["settings"] = old_settings

    def backup(self):
        path, _ = QFileDialog.getSaveFileName(self, "ذخیره نسخه پشتیبان", "purchase-backup.json", "JSON (*.json)")
        if not path: return
        if not path.lower().endswith(".json"): path += ".json"
        if self.store.create_backup(path): self.app.toast("نسخه پشتیبان ساخته شد")

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, "انتخاب نسخه پشتیبان", "", "JSON (*.json)")
        if not path or not confirm(self, "اطلاعات فعلی با محتوای نسخه پشتیبان جایگزین شود؟"): return
        if self.store.restore_backup(path):
            self.app.request.load(None)
            self.app.dashboard.refresh()
            self.app.history.refresh()
            self.app.catalog.dirty = False
            self.app.catalog.refresh()
            self.app.printing.refresh()
            self.app.apply_style()
            self.app.toast("نسخه پشتیبان بازیابی شد")


# ───────────────────────── پنجره اصلی ─────────────────────────
QSS = """
* { color: #353b48; }
QMainWindow, QDialog, QMessageBox { background: #f5f7fb; }
#root { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 #fbf9f5, stop:0.35 #e3f2fc, stop:0.7 #dff6f3, stop:1 #eee8fa); }
QScrollArea, #pageBody, QStackedWidget { background: transparent; }
#sidebar, #card { background: rgba(255,255,255,165); border: 1px solid rgba(255,255,255,235);
    border-radius: 20px; }
#printWorkspace {
    background: rgba(255,255,255,105);
    border: 1px solid #cbd9e8;
    border-radius: 24px;
}
#printControlCard {
    background: rgba(255,255,255,205);
    border: 1px solid rgba(255,255,255,245);
    border-radius: 20px;
}
#printPreviewFrame {
    background: rgba(239,246,252,190);
    border: 1px solid #d5e1ee;
    border-radius: 18px;
}
#printPreviewTitle {
    color: #45627e;
    font-size: 12pt;
    font-weight: bold;
    padding: 2px 6px 6px 6px;
}
#brand { font-size: 17pt; font-weight: bold; color: #3f6f9f; padding: 12px; }
#title { font-size: 20pt; font-weight: bold; }
#subtitle { color: #7b8494; }
#cardTitle { font-size: 12pt; font-weight: bold; }
#statValue { font-size: 21pt; font-weight: bold; }
#stat1, #stat2, #stat3, #stat4 { border: 1px solid white; border-radius: 20px; }
#stat1 { background: rgba(196,226,250,190); } #stat2 { background: rgba(192,240,232,190); }
#stat3 { background: rgba(224,214,248,190); } #stat4 { background: rgba(255,255,255,200); }
#hint { background: #f0ecfd; border: 1px solid #d8cff5; border-radius: 12px; }
#toast { background: #d9f5ee; border: 1px solid #8fd8c8; border-radius: 14px; padding: 12px 24px; }
QPushButton { background: rgba(255,255,255,215); border: 1px solid #d8e0ea; border-radius: 11px;
    padding: 9px 16px; }
QPushButton:hover { background: #eef7ff; border-color: #9fc9ee; }
QPushButton:pressed { background: #dcecfa; }
QPushButton[kind="primary"] { font-weight: bold; border: none; color: #173c4a;
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #9fe3da, stop:1 #acd2f7); }
QPushButton[kind="primary"]:hover { background: #a9dcea; }
QPushButton[kind="danger"] { color: #b0455a; }
QPushButton[kind="nav"] { text-align: right; background: transparent; border: none; padding: 12px 16px; }
QPushButton[kind="nav"]:hover { background: rgba(255,255,255,200); }
QPushButton[kind="nav"]:checked { font-weight: bold;
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #d5ccf5, stop:1 #c5e8f6); }
QLineEdit, QComboBox, QSpinBox { background: rgba(255,255,255,230); border: 1px solid #d6deea;
    border-radius: 10px; padding: 7px 10px; selection-background-color: #b9dcf5; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #6fc3c0; }
QTableWidget QLineEdit { border-radius: 0; padding: 2px 6px; }
QTableWidget { background: rgba(255,255,255,190); alternate-background-color: #f4f8fc;
    border: 1px solid #dde5ef; border-radius: 12px; gridline-color: #e3e9f2;
    selection-background-color: #d5ecf8; selection-color: #222a36; }
QHeaderView::section { background: #e8f0f9; border: none; border-bottom: 1px solid #d3deeb;
    padding: 9px; font-weight: bold; }
QAbstractItemView { background: white; }
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.store = Store()
        self.setWindowTitle("مدیریت درخواست خرید")
        self.resize(1200, 780)
        self.setMinimumSize(820, 560)
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(16, 16, 16, 16)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(220)
        add_shadow(self.sidebar)
        menu = QVBoxLayout(self.sidebar)
        menu.setContentsMargins(8, 10, 8, 10)
        header = QHBoxLayout()
        brand = QLabel("◈ سامانه خرید")
        brand.setObjectName("brand")
        header.addWidget(brand, 1)
        self.sidebar_toggle = button("◀", self.toggle_sidebar)
        self.sidebar_toggle.setToolTip("جمع کردن منوی کناری")
        self.sidebar_toggle.setFixedWidth(36)
        header.addWidget(self.sidebar_toggle)
        menu.addLayout(header)
        self.stack = QStackedWidget()
        layout.addWidget(self.sidebar)  # در حالت راست‌چین، سمت راست
        layout.addWidget(self.stack, 1)
        self.sidebar_brand = brand
        self.sidebar_menu_buttons = []
        self.sidebar_collapsed = False

        self.apply_style()
        self.dashboard = DashboardPage(self)
        self.request = RequestPage(self)
        self.history = HistoryPage(self)
        self.catalog = CatalogPage(self)
        self.printing = PrintPage(self)
        self.settings = SettingsPage(self)
        # صفحات داشبورد و بانک کالا فعلاً در رابط کاربری پنهان هستند؛
        # داده‌های قبلی آن‌ها برای پیشنهادهای هوشمند داخلی حفظ می‌شوند.
        for page in (self.dashboard, self.request, self.history, self.catalog,
                     self.printing, self.settings):
            self.stack.addWidget(page)
        entries = [
            (1, "ثبت درخواست", QStyle.SP_FileIcon),
            (2, "سوابق درخواست‌ها", QStyle.SP_FileDialogDetailedView),
            (4, "چاپ و PDF", QStyle.SP_DialogSaveButton),
            (5, "تنظیمات", QStyle.SP_FileDialogContentsView),
        ]
        self.nav = QButtonGroup(self)
        for page_index, caption, icon in entries:
            btn = button(caption, lambda i=page_index: self.go(i), "nav", icon)
            btn.setCheckable(True)
            self.nav.addButton(btn, page_index)
            menu.addWidget(btn)
            self.sidebar_menu_buttons.append((btn, caption))
        menu.addStretch()

        self.toast_label = QLabel(root)
        self.toast_label.setObjectName("toast")
        self.toast_label.hide()
        self.toast_timer = QTimer(self)
        self.toast_timer.setSingleShot(True)
        self.toast_timer.timeout.connect(self.toast_label.hide)
        self.animation = None
        self.go(1)

    def toggle_sidebar(self):
        self.sidebar_collapsed = not self.sidebar_collapsed
        if self.sidebar_collapsed:
            self.sidebar.setFixedWidth(68)
            self.sidebar_brand.hide()
            self.sidebar_toggle.setText("▶")
            self.sidebar_toggle.setToolTip("باز کردن منوی کناری")
            for btn, caption in self.sidebar_menu_buttons:
                btn.setText("")
                btn.setToolTip(caption)
                btn.setFixedHeight(48)
        else:
            self.sidebar.setFixedWidth(220)
            self.sidebar_brand.show()
            self.sidebar_toggle.setText("◀")
            self.sidebar_toggle.setToolTip("جمع کردن منوی کناری")
            for btn, caption in self.sidebar_menu_buttons:
                btn.setText(caption)
                btn.setToolTip(caption)
                btn.setFixedHeight(44)

    def apply_style(self):
        settings = self.store.data["settings"]
        families = QFontDatabase.families()
        wanted = [settings["font"], "Vazirmatn", "Segoe UI", "Tahoma"]
        family = next((f for f in wanted if f in families), QApplication.font().family())
        app = QApplication.instance()
        app.setFont(QFont(family, settings["size"]))
        app.setStyleSheet(QSS + f'* {{ font-family: "{family}"; }} QWidget {{ font-size: {settings["size"]}pt; }}'
                          "#title {font-size:20pt;} #brand {font-size:17pt;} #statValue {font-size:21pt;}")

    def go(self, index):
        page = self.stack.widget(index)
        if page is None:
            return
        if self.animation:
            self.animation.stop()
        page.refresh()
        self.stack.setCurrentIndex(index)
        nav_button = self.nav.button(index) if hasattr(self, "nav") else None
        if nav_button is not None:
            nav_button.setChecked(True)

    def toast(self, message):
        self.toast_label.setText(str(message))
        self.toast_label.adjustSize()
        self.toast_label.move(max(16, (self.width() - self.toast_label.width()) // 2), 24)
        self.toast_label.raise_()
        self.toast_label.show()
        self.toast_timer.start(2400)

    def discard_ok(self):
        if not self.request.dirty:
            return True
        return confirm(self, "تغییرات ذخیره‌نشده هستند. بدون ذخیره خارج شوید؟")

    def new_request(self):
        if not self.discard_ok():
            return
        self.request.load(None)
        self.go(1)

    def show_print(self, request_id):
        self.printing.refresh(request_id)
        self.stack.setCurrentIndex(4)
        self.nav.button(4).setChecked(True)
        


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("مدیریت درخواست خرید")
    app.setLayoutDirection(Qt.RightToLeft)

    def handle_unhandled_error(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            return
        error = exc_value if isinstance(exc_value, BaseException) else RuntimeError(str(exc_value))
        show_error(None, "خطای پیش‌بینی‌نشده", "برنامه با خطای پیش‌بینی‌نشده روبه‌رو شد. اطلاعات ذخیره‌شده عمداً حذف نمی‌شوند.", error)

    sys.excepthook = handle_unhandled_error
    try:
        window = MainWindow()
        if window.store.load_error:
            notice = QMessageBox(QMessageBox.Warning, "بازیابی اطلاعات",
                                 "فایل اطلاعات قبلی قابل خواندن نبود. نسخه آسیب‌دیده نگه داشته شده و بانک اولیه ساخته شده است.",
                                 parent=window)
            notice.setDetailedText(window.store.load_error)
            notice.exec()
        window.show()
        return app.exec()
    except Exception as error:
        show_error(None, "اجرای برنامه", "برنامه نتوانست به‌درستی راه‌اندازی شود.", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())