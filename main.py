# LeadFinder Android — мобильная версия настольного LeadFinder.
# Поиск: OpenStreetMap / Google Places. WhatsApp: открытие чата с готовым текстом;
# отправка подтверждается пользователем непосредственно в WhatsApp.
import csv
import json
import os
import random
import re
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.metrics import dp
from kivy.properties import StringProperty, BooleanProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.dropdown import DropDown
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

BG = (0.043, 0.063, 0.125, 1)
PANEL = (0.078, 0.105, 0.192, 1)
FIELD = (0.125, 0.165, 0.278, 1)
TEXT = (0.95, 0.96, 1, 1)
MUTED = (0.56, 0.60, 0.75, 1)
GREEN = (0.306, 0.902, 0.690, 1)
UA = {"User-Agent": "SiteLeadFinder/2.0 (Android app)"}
SERVERS = [
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]
CITIES = {
    "Москва": (55.7558, 37.6173), "Санкт-Петербург": (59.9386, 30.3141),
    "Новосибирск": (55.0302, 82.9204), "Екатеринбург": (56.8380, 60.5975),
    "Казань": (55.7961, 49.1064), "Нижний Новгород": (56.3269, 44.0054),
    "Челябинск": (55.1599, 61.4026), "Самара": (53.1955, 50.1018),
    "Омск": (54.9893, 73.3682), "Ростов-на-Дону": (47.2225, 39.7188),
    "Уфа": (54.7351, 55.9587), "Красноярск": (56.0105, 92.8526),
    "Воронеж": (51.6606, 39.2003), "Пермь": (58.0105, 56.2502),
    "Волгоград": (48.7071, 44.5170), "Краснодар": (45.0355, 38.9753),
    "Сочи": (43.5855, 39.7231), "Тюмень": (57.1530, 65.5343),
    "Алматы": (43.2380, 76.9450), "Астана": (51.1283, 71.4303),
    "Минск": (53.9023, 27.5619),
}
SOURCES = ["OpenStreetMap (без ключа)", "Google Карты (нужен API-ключ)"]
CATEGORIES = {
    "Салоны красоты": ("shop", "beauty", "клиенты смогут смотреть цены и работы и записываться онлайн"),
    "Парикмахерские": ("shop", "hairdresser", "клиенты смогут видеть прайс и записываться онлайн"),
    "Автосервисы": ("shop", "car_repair", "водители будут находить вас в поиске и оставлять заявки"),
    "Стоматологии": ("amenity", "dentist", "пациенты смогут узнать об услугах и врачах и записаться"),
    "Кафе": ("amenity", "cafe", "гости смогут посмотреть меню и забронировать стол"),
    "Рестораны": ("amenity", "restaurant", "гости смогут посмотреть меню и забронировать стол"),
    "Цветочные": ("shop", "florist", "можно принимать заказы на букеты онлайн"),
    "Мебель": ("shop", "furniture", "покупатели увидят каталог и смогут оставить заявку"),
    "Фитнес-клубы": ("leisure", "fitness_centre", "люди увидят расписание и цены и запишутся на пробное"),
    "Гостиницы": ("tourism", "hotel", "гости смогут бронировать напрямую, без комиссии агрегаторов"),
}
STYLES = {
    "Дружелюбный": [
        "Здравствуйте! Я {me}, делаю сайты. Увидел {name} на карте, а ссылки на сайт не нашёл. С сайтом {gain}. Хотите, бесплатно покажу набросок?",
        "Добрый день! Меня зовут {me}. Заметил, что у {name} на карте не указан сайт. Могу его сделать: {gain}. Прислать пример?"],
    "Деловой": [
        "Здравствуйте! {me}, разработка сайтов. В карточке {name} не указан сайт. С ним {gain}. Готов бесплатно подготовить макет главной страницы. Кому его отправить?",
        "Добрый день! Предлагаю сайт для {name}: {gain}. Сначала согласуем макет и стоимость. Удобно обсудить на этой неделе? {me}"],
    "Короткий": [
        "Здравствуйте! Нужен ли {name} сайт? С ним {gain}. {me}",
        "Добрый день! Я {me}. Могу показать, каким был бы сайт для {name}. Интересно?"]
}
FREE_MAIL = {"mail.ru", "yandex.ru", "ya.ru", "gmail.com", "bk.ru", "list.ru", "inbox.ru", "rambler.ru", "internet.ru", "outlook.com", "icloud.com"}
LETTERS = dict(zip("абвгдежзийклмнопрстуфхцчшщъыьэюя", "a b v g d e zh z i y k l m n o p r s t u f h ts ch sh sch _ y _ e yu ya".split()))


def fetch(url, data=None, timeout=60, headers=None):
    h = dict(UA)
    if headers:
        h.update(headers)
    with urlopen(Request(url, data=data, headers=h), timeout=timeout) as response:
        return json.load(response)


def wa_number(raw):
    digits = re.sub(r"\D", "", re.split(r"[;,]", raw or "")[0])
    if len(digits) == 11 and digits[0] == "8" and not (raw or "").strip().startswith("+"):
        digits = "7" + digits[1:]
    return digits if 11 <= len(digits) <= 15 else ""


def overpass(city, category, cache_dir):
    lat, lon = CITIES[city]
    key, value, _ = CATEGORIES[category]
    cache = Path(cache_dir) / f"{city}_{key}_{value}.json"
    for radius in (15000, 6000):
        query = (f'[out:json][timeout:40];nwr["{key}"="{value}"]["name"]'
                 f'(around:{radius},{lat},{lon});out tags 1500;')
        for server in SERVERS:
            try:
                data = fetch(server, urlencode({"data": query}).encode(), timeout=50)
                if "runtime error" in data.get("remark", ""):
                    continue
                elements = data["elements"]
            except Exception:
                continue
            if not elements:
                continue
            try:
                Path(cache_dir).mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(elements, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass
            return elements
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    raise RuntimeError("серверы карт сейчас не отдали результатов")


def google(city, category, key):
    items, token = [], None
    for _ in range(3):
        body = {"textQuery": f"{category} {city}", "languageCode": "ru", "pageSize": 20}
        if token:
            body["pageToken"] = token
        headers = {"Content-Type": "application/json", "X-Goog-Api-Key": key,
                   "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,places.internationalPhoneNumber,places.websiteUri,nextPageToken"}
        req = Request("https://places.googleapis.com/v1/places:searchText", json.dumps(body).encode(), headers)
        with urlopen(req, timeout=60) as response:
            data = json.load(response)
        for place in data.get("places", []):
            items.append({"type": "google", "id": place["id"], "tags": {
                "name": place["displayName"]["text"], "website": place.get("websiteUri"),
                "phone": place.get("internationalPhoneNumber"), "addr:street": place.get("formattedAddress")}})
        token = data.get("nextPageToken")
        if not token:
            break
    return items


def page(domain):
    for scheme in ("https", "http"):
        try:
            host = domain.encode("idna").decode()
            with urlopen(Request(f"{scheme}://{host}", headers={"User-Agent": "Mozilla/5.0 " + UA["User-Agent"]}), timeout=6) as response:
                raw = response.read(300000)
                charset = response.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, "ignore").lower()
        except Exception:
            continue
    return ""


def find_site(lead):
    domain = lead["email"].split(";")[0].rpartition("@")[2].strip().lower()
    if domain and domain not in FREE_MAIL and page(domain):
        return domain
    tail = lead["wa"][-10:]
    if not tail:
        return ""
    words = re.findall(r"[a-zа-я0-9]+", lead["name"].lower().replace("ё", "е"))
    latin = ["".join(LETTERS.get(c, c) for c in word).replace("_", "") for word in words]
    guesses = {"".join(latin) + ".ru", "-".join(latin) + ".ru", "".join(latin) + ".com"}
    if words:
        guesses.add("".join(words) + ".рф")
    for guess in guesses:
        if len(guess) > 6 and tail in re.sub(r"[\s()\-+]|&nbsp;", "", page(guess)):
            return guess
    return ""


def search_leads(city, category, source, key, verify, cache_dir):
    elements = google(city, category, key) if source == SOURCES[1] else overpass(city, category, cache_dir)
    if source == SOURCES[1] and not key:
        raise ValueError("вставьте API-ключ Google")
    leads, hidden = [], 0
    has_site = ("website", "contact:website", "url")
    chains = {x["tags"]["name"].lower() for x in elements if any(x["tags"].get(k) for k in has_site)}
    for item in elements:
        tags = item["tags"]
        if not tags.get("name"):
            continue
        if tags["name"].lower() in chains:
            hidden += 1
            continue
        phone = next((tags[k] for k in ("contact:whatsapp", "contact:mobile", "mobile", "phone", "contact:phone") if tags.get(k)), "")
        address = " ".join(filter(None, [tags.get("addr:street"), tags.get("addr:housenumber")]))
        leads.append({"id": f'{item["type"]}{item["id"]}', "name": tags["name"], "phone": phone,
                      "wa": wa_number(phone), "address": address, "category": category, "city": city,
                      "email": tags.get("email") or tags.get("contact:email") or ""})
    if verify:
        with ThreadPoolExecutor(max_workers=12) as pool:
            sites = list(pool.map(find_site, leads))
        hidden += sum(map(bool, sites))
        leads = [lead for lead, site in zip(leads, sites) if not site]
    return sorted(leads, key=lambda x: (not x["wa"], x["name"])), hidden


class LeadFinderAndroid(App):
    status_text = StringProperty("Выберите город и нажмите «Найти клиентов»")
    busy = BooleanProperty(False)

    def build(self):
        self.title = "LeadFinder"
        self.leads = []
        self.selected_index = None
        self.done = set()
        self.variant = 0
        self.queue = []
        self.queue_index = 0
        self.batch_active = False
        self._load_done()
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        root.canvas.before.clear()
        from kivy.graphics import Color, Rectangle
        with root.canvas.before:
            Color(*BG)
            self.bg_rect = Rectangle(pos=root.pos, size=root.size)
        root.bind(pos=self._update_bg, size=self._update_bg)
        scroll = ScrollView(do_scroll_x=False)
        content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(9), padding=(0, 0, 0, dp(12)))
        content.bind(minimum_height=content.setter("height"))
        scroll.add_widget(content)
        root.add_widget(scroll)

        content.add_widget(self.label("КОМПАНИИ, КОТОРЫМ НУЖЕН САЙТ", 20, TEXT, 54))
        stats = BoxLayout(size_hint_y=None, height=dp(65), spacing=dp(6))
        self.stat_all = self.stat_card("Найдено", "0")
        self.stat_phone = self.stat_card("С номером", "0")
        self.stat_hidden = self.stat_card("Отсеяно", "0")
        stats.add_widget(self.stat_all[0]); stats.add_widget(self.stat_phone[0]); stats.add_widget(self.stat_hidden[0])
        content.add_widget(stats)

        content.add_widget(self.label("Город", 13, MUTED, 22))
        self.city = Spinner(text="Санкт-Петербург", values=list(CITIES), size_hint_y=None, height=dp(48), background_color=FIELD, color=TEXT)
        content.add_widget(self.city)
        content.add_widget(self.label("Категория", 13, MUTED, 22))
        self.category = Spinner(text=list(CATEGORIES)[0], values=list(CATEGORIES), size_hint_y=None, height=dp(48), background_color=FIELD, color=TEXT)
        self.category.bind(text=lambda *_: self.refresh_message())
        content.add_widget(self.category)
        content.add_widget(self.label("Источник поиска", 13, MUTED, 22))
        self.source = Spinner(text=SOURCES[0], values=SOURCES, size_hint_y=None, height=dp(48), background_color=FIELD, color=TEXT)
        content.add_widget(self.source)
        content.add_widget(self.label("Google API-ключ (если выбран Google)", 13, MUTED, 22))
        self.api_key = self.field("", password=True, height=46)
        content.add_widget(self.api_key)
        self.verify_box = self.check_row("Проверять сайты", True)
        content.add_widget(self.verify_box[0])
        self.find_btn = self.btn("НАЙТИ КЛИЕНТОВ", self.start_search, primary=True)
        content.add_widget(self.find_btn)
        self.status_label = self.label(self.status_text, 12, GREEN, 52)
        content.add_widget(self.status_label)

        content.add_widget(self.label("РЕЗУЛЬТАТЫ", 16, TEXT, 32))
        self.results_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        self.results_box.bind(minimum_height=self.results_box.setter("height"))
        content.add_widget(self.results_box)

        content.add_widget(self.label("СООБЩЕНИЕ", 16, TEXT, 32))
        self.name_input = self.field("Алексей", height=46)
        self.name_input.bind(text=lambda *_: self.refresh_message())
        content.add_widget(self.label("Ваше имя", 12, MUTED, 22)); content.add_widget(self.name_input)
        self.tone = Spinner(text="Дружелюбный", values=list(STYLES), size_hint_y=None, height=dp(46), background_color=FIELD, color=TEXT)
        self.tone.bind(text=lambda *_: self.refresh_message())
        content.add_widget(self.tone)
        self.message = self.field("", multiline=True, height=142)
        content.add_widget(self.message)
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        row.add_widget(self.btn("Другой вариант", self.next_variant))
        row.add_widget(self.btn("Копировать", self.copy_message))
        content.add_widget(row)
        row2 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        row2.add_widget(self.btn("Открыть WhatsApp", self.open_selected_whatsapp, primary=True))
        row2.add_widget(self.btn("Google поиск", self.google_search))
        content.add_widget(row2)
        row3 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        row3.add_widget(self.btn("Открыть в 2ГИС", self.open_2gis))
        row3.add_widget(self.btn("Отметить написанным", self.mark_selected))
        content.add_widget(row3)

        content.add_widget(self.label("ПОДГОТОВКА СООБЩЕНИЙ", 16, TEXT, 32))
        self.limit_input = self.field("10", height=44, input_filter="int")
        self.pause_input = self.field("12", height=44, input_filter="int")
        content.add_widget(self.label("Количество контактов (1–200)", 12, MUTED, 22)); content.add_widget(self.limit_input)
        content.add_widget(self.label("Пауза между чатами, секунд (3–120)", 12, MUTED, 22)); content.add_widget(self.pause_input)
        self.skip_done = self.check_row("Не включать уже отмеченные контакты", True)
        content.add_widget(self.skip_done[0])
        content.add_widget(self.btn("НАЧАТЬ ПОШАГОВО ОТКРЫВАТЬ WHATSAPP", self.start_batch, primary=True))
        self.batch_status = self.label("Отправка не запущена. Каждый чат открывается отдельно; отправку подтверждаете в WhatsApp.", 11, MUTED, 48)
        content.add_widget(self.batch_status)
        row4 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        row4.add_widget(self.btn("Следующий / отправлено", self.batch_next, primary=True))
        row4.add_widget(self.btn("Стоп", self.stop_batch))
        content.add_widget(row4)
        content.add_widget(self.btn("СОХРАНИТЬ РЕЗУЛЬТАТЫ В CSV", self.export_csv))
        content.add_widget(self.label("LeadFinder Android · данные поиска поступают из выбранного картографического источника", 10, MUTED, 30))
        self.refresh_message()
        return root

    def _update_bg(self, *_):
        self.bg_rect.pos = self.root.pos if self.root else (0, 0)
        self.bg_rect.size = self.root.size if self.root else (0, 0)

    def label(self, text, size=13, color=TEXT, height=32):
        w = Label(text=text, size_hint_y=None, height=dp(height), color=color, font_size=sp(size), halign="left", valign="middle")
        w.bind(size=lambda inst, val: setattr(inst, "text_size", (val[0], None)))
        return w

    def btn(self, text, callback, primary=False):
        b = Button(text=text, size_hint_y=None, height=dp(48), background_normal="", background_color=GREEN if primary else FIELD,
                   color=BG if primary else TEXT, font_size=sp(13), bold=primary)
        b.bind(on_release=lambda *_: callback())
        return b

    def field(self, text="", password=False, multiline=False, height=46, input_filter=None):
        return TextInput(text=text, password=password, multiline=multiline, input_filter=input_filter,
                         size_hint_y=None, height=dp(height), background_normal="", background_active="",
                         background_color=FIELD, foreground_color=TEXT, cursor_color=GREEN,
                         hint_text_color=MUTED, padding=(dp(10), dp(10)), font_size=sp(14))

    def check_row(self, text, default):
        row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        cb = CheckBox(active=default, size_hint_x=None, width=dp(42), color=GREEN)
        row.add_widget(cb); row.add_widget(self.label(text, 12, TEXT, 40))
        return row, cb

    def stat_card(self, title, value):
        card = BoxLayout(orientation="vertical", padding=dp(5), spacing=dp(2))
        from kivy.graphics import Color, RoundedRectangle
        with card.canvas.before:
            Color(*PANEL); rect = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(8)])
        card.bind(pos=lambda w, p: setattr(rect, "pos", p), size=lambda w, s: setattr(rect, "size", s))
        num = self.label(value, 19, GREEN, 30); cap = self.label(title, 10, MUTED, 20)
        card.add_widget(num); card.add_widget(cap)
        return card, num

    def _load_done(self):
        try:
            path = Path(self.user_data_dir) / "lead_finder_done.json"
            self.done = set(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else set()
        except Exception:
            self.done = set()

    def _save_done(self):
        path = Path(self.user_data_dir) / "lead_finder_done.json"
        path.write_text(json.dumps(sorted(self.done), ensure_ascii=False), encoding="utf-8")

    def set_status(self, text):
        self.status_label.text = text

    def start_search(self):
        if self.busy:
            return
        if self.source.text == SOURCES[1] and not self.api_key.text.strip():
            self.popup("Нужен API-ключ", "Для Google Places вставьте API-ключ Google.")
            return
        self.busy = True; self.find_btn.disabled = True
        self.set_status("Ищу компании. Это может занять несколько минут…")
        args = (self.city.text, self.category.text, self.source.text, self.api_key.text.strip(), self.verify_box[1].active, self.user_data_dir)
        def worker():
            try:
                result = search_leads(*args)
                Clock.schedule_once(lambda dt: self.search_done(result), 0)
            except Exception as exc:
                Clock.schedule_once(lambda dt: self.search_error(str(exc)), 0)
        threading.Thread(target=worker, daemon=True).start()

    def search_error(self, message):
        self.busy = False; self.find_btn.disabled = False
        self.set_status("Не получилось: " + message)

    def search_done(self, result):
        self.busy = False; self.find_btn.disabled = False
        self.leads, hidden = result
        self.stat_all[1].text = str(len(self.leads))
        self.stat_phone[1].text = str(sum(bool(x["wa"]) for x in self.leads))
        self.stat_hidden[1].text = str(hidden)
        self.results_box.clear_widgets()
        self.result_widgets = []
        for i, lead in enumerate(self.leads):
            status = "✓ написали" if lead["id"] in self.done else "не писали"
            text = f"{lead['name']}\n{lead['phone'] or 'Телефон не указан'} · {lead['address'] or 'Адрес не указан'}\n{status}"
            b = Button(text=text, size_hint_y=None, height=dp(76), halign="left", valign="middle",
                       text_size=(None, None), background_normal="", background_color=PANEL,
                       color=GREEN if lead["id"] in self.done else TEXT, font_size=sp(12))
            b.bind(on_release=lambda _b, index=i: self.select_lead(index))
            self.result_widgets.append(b)
            self.results_box.add_widget(b)
        self.selected_index = 0 if self.leads else None
        self.refresh_message()
        self.set_status(f"Готово. Найдено: {len(self.leads)}. Выберите компанию в списке.")

    def select_lead(self, index):
        self.selected_index = index
        self.variant = 0
        self.refresh_message()
        self.set_status("Выбрана компания: " + self.leads[index]["name"])

    def selected(self):
        if self.selected_index is None or not (0 <= self.selected_index < len(self.leads)):
            return None
        return self.leads[self.selected_index]

    def render_message(self, lead=None):
        name = f"«{lead['name']}»" if lead else "вашей компании"
        category = lead["category"] if lead else self.category.text
        options = STYLES[self.tone.text]
        message = options[self.variant % len(options)].format(me=self.name_input.text.strip(), name=name, gain=CATEGORIES[category][2])
        message = message.replace("Увидел вашей компании", "Увидел вашу компанию")
        return message + "\n\nЕсли неактуально, напишите, и я больше не побеспокою."

    def refresh_message(self):
        self.message.text = self.render_message(self.selected())

    def next_variant(self):
        self.variant += 1; self.refresh_message()

    def copy_message(self):
        Clipboard.copy(self.message.text.strip()); self.popup("Скопировано", "Текст сообщения скопирован.")

    def open_whatsapp(self, lead, message):
        if not lead or not lead.get("wa"):
            self.popup("WhatsApp", "У выбранной компании нет корректного номера телефона.")
            return False
        url = f"https://wa.me/{lead['wa']}?text={quote(message)}"
        try:
            if platform == "android":
                from jnius import autoclass
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Intent = autoclass("android.content.Intent")
                Uri = autoclass("android.net.Uri")
                intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
                PythonActivity.mActivity.startActivity(intent)
            else:
                webbrowser.open(url)
            return True
        except Exception as exc:
            self.popup("Не удалось открыть WhatsApp", str(exc))
            return False

    def open_selected_whatsapp(self):
        self.open_whatsapp(self.selected(), self.message.text.strip())

    def google_search(self):
        lead = self.selected()
        if lead:
            self.open_url("https://www.google.com/search?q=" + quote(f"{lead['name']} {lead['city']}"))

    def open_2gis(self):
        lead = self.selected()
        if lead:
            self.open_url("https://2gis.ru/search/" + quote(f"{lead['city']} {lead['name']}"))

    def open_url(self, url):
        try:
            if platform == "android":
                from jnius import autoclass
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                Intent = autoclass("android.content.Intent")
                Uri = autoclass("android.net.Uri")
                PythonActivity.mActivity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
            else:
                webbrowser.open(url)
        except Exception as exc:
            self.popup("Ошибка", str(exc))

    def mark_selected(self):
        lead = self.selected()
        if not lead:
            self.popup("Выберите компанию", "Сначала выберите компанию из результатов.")
            return
        self.mark_done(lead)

    def mark_done(self, lead):
        self.done.add(lead["id"]); self._save_done()
        index = next((i for i, item in enumerate(self.leads) if item["id"] == lead["id"]), None)
        if index is not None and index < len(getattr(self, "result_widgets", [])):
            widget = self.result_widgets[index]
            widget.text = f"{lead['name']}\n{lead['phone'] or 'Телефон не указан'} · {lead['address'] or 'Адрес не указан'}\n✓ написали"
            widget.color = GREEN

    def start_batch(self):
        if not self.leads:
            self.popup("Нет результатов", "Сначала найдите компании.")
            return
        try:
            limit = max(1, min(200, int(self.limit_input.text or "10")))
            pause = max(3, min(120, int(self.pause_input.text or "12")))
        except ValueError:
            self.popup("Проверьте значения", "Количество и пауза должны быть числами.")
            return
        targets = [x for x in self.leads if x["wa"] and (not self.skip_done[1].active or x["id"] not in self.done)]
        self.queue = targets[:limit]
        self.queue_index = 0
        self.batch_pause = pause
        if not self.queue:
            self.popup("Нет контактов", "Нет подходящих компаний с номером WhatsApp.")
            return
        self.batch_active = True
        self.open_batch_current()

    def open_batch_current(self):
        if not self.batch_active or self.queue_index >= len(self.queue):
            self.batch_status.text = f"Очередь завершена. Обработано {self.queue_index} из {len(self.queue)}."
            self.batch_active = False
            return
        lead = self.queue[self.queue_index]
        msg = self.render_message(lead)
        self.batch_status.text = f"Контакт {self.queue_index + 1}/{len(self.queue)}: {lead['name']}. Отправьте сообщение в WhatsApp, затем вернитесь сюда и нажмите «Следующий / отправлено»."
        self.open_whatsapp(lead, msg)

    def batch_next(self):
        if not self.batch_active:
            self.popup("Очередь не запущена", "Нажмите «Начать пошагово открывать WhatsApp».")
            return
        if self.queue_index < len(self.queue):
            lead = self.queue[self.queue_index]
            # Отметка делается только после явного нажатия пользователя.
            self.mark_done(lead)
            self.queue_index += 1
        if self.queue_index >= len(self.queue):
            self.batch_active = False
            self.batch_status.text = f"Готово. Отмечено обработанными: {self.queue_index}."
            return
        self.batch_status.text = f"Пауза {self.batch_pause} сек. Следующий чат откроется после паузы."
        Clock.schedule_once(lambda dt: self.open_batch_current() if self.batch_active else None, self.batch_pause)

    def stop_batch(self):
        self.batch_active = False
        self.batch_status.text = f"Остановлено. Пройдено контактов: {self.queue_index} из {len(self.queue)}."

    def export_csv(self):
        if not self.leads:
            self.popup("CSV", "Сначала найдите компании.")
            return
        path = Path(self.user_data_dir) / "lead_finder_results.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow(["Компания", "Телефон", "WhatsApp", "Адрес"])
            for lead in self.leads:
                name = "'" + lead["name"] if lead["name"][:1] in "=+-@" else lead["name"]
                link = f"https://wa.me/{lead['wa']}" if lead["wa"] else ""
                writer.writerow([name, lead["phone"], link, lead["address"]])
        self.popup("CSV сохранён", f"Файл сохранён во внутреннюю папку приложения:\n{path}\n\nЕго можно найти в разделе файлов приложения.")

    def popup(self, title, message):
        box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        label = Label(text=message, color=TEXT, halign="left", valign="middle")
        label.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))
        box.add_widget(label); box.add_widget(self.btn("Понятно", lambda: pop.dismiss()))
        pop = Popup(title=title, content=box, size_hint=(0.88, 0.42), auto_dismiss=True)
        pop.open()


def sp(value):
    return dp(value)


if __name__ == "__main__":
    LeadFinderAndroid().run()
