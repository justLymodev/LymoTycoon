import array
import json
import math
import os
import random
import sys
import threading
import pygame

pygame.init()
pygame.font.init()

GAME_VERSION = "1.0"

# ---------------------------------------------------------------- платформа и пути
IS_ANDROID = ("ANDROID_ARGUMENT" in os.environ) or hasattr(sys, "getandroidapilevel")
IS_FROZEN = bool(getattr(sys, "frozen", False))          # собрано PyInstaller'ом
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def resource_path(rel):
    """Путь к ресурсу (assets/...) — работает из исходников, из .exe и на Android."""
    base = getattr(sys, "_MEIPASS", BASE_DIR)
    return os.path.join(base, rel)


def get_user_data_dir():
    """Куда писать сохранения. Из исходников — рядом с игрой, иначе — в папку пользователя."""
    if IS_ANDROID:
        path = os.environ.get("ANDROID_PRIVATE") or os.environ.get("ANDROID_ARGUMENT") or BASE_DIR
    elif IS_FROZEN:
        if sys.platform.startswith("win"):
            root = os.environ.get("APPDATA") or os.path.expanduser("~")
        elif sys.platform == "darwin":
            root = os.path.expanduser("~/Library/Application Support")
        else:
            root = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        path = os.path.join(root, "LymoTycoon")
    else:
        path = BASE_DIR
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        path = BASE_DIR
    return path



def init_audio_mixer():
    if pygame.mixer.get_init() is not None:
        return True
    attempts = [
        {"pre": (22050, -16, 1, 512), "init": (22050, -16, 1, 512)},
        {"pre": (22050, -16, 1, 1024), "init": (22050, -16, 1, 1024)},
        {"pre": (44100, -16, 2, 1024), "init": (44100, -16, 2, 1024)},
        {"pre": None, "init": ()},
    ]
    for cfg in attempts:
        try:
            pygame.mixer.quit()
        except pygame.error:
            pass
        try:
            if cfg["pre"] is not None:
                pygame.mixer.pre_init(*cfg["pre"])
            pygame.mixer.init(*cfg["init"])
            if pygame.mixer.get_init() is not None:
                return True
        except pygame.error:
            continue
    return False


MIXER_READY = init_audio_mixer()
SOUND_ENABLED = MIXER_READY
if MIXER_READY:
    try:
        pygame.mixer.set_num_channels(24)
        pygame.mixer.set_reserved(1)  # канал 0 — только для музыки
    except pygame.error:
        pass


# ---------------------------------------------------------------- логотип Lymo
def render_lymo_logo(size):
    """Пиксельный логотип Lymo: буква L и маленькая «луна»."""
    size = max(16, int(size))
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    u = size / 16.0

    def R(x, y, w, h, col):
        x0 = int(round(x * u))
        y0 = int(round(y * u))
        x1 = int(round((x + w) * u))
        y1 = int(round((y + h) * u))
        pygame.draw.rect(s, col, (x0, y0, max(1, x1 - x0), max(1, y1 - y0)))

    cyan = (45, 235, 255)
    pink = (255, 75, 185)
    dark = (20, 24, 38)
    gold = (255, 195, 65)
    R(2, 0, 12, 16, cyan)
    R(0, 2, 16, 12, cyan)
    R(2, 1, 12, 14, dark)
    R(1, 2, 14, 12, dark)
    R(4, 3, 3, 10, pink)
    R(4, 10, 9, 3, pink)
    R(10, 3, 3, 3, gold)
    R(9, 4, 1, 1, (255, 232, 160))
    return s


def initial_window_size():
    try:
        info = pygame.display.Info()
        dw, dh = int(info.current_w), int(info.current_h)
    except pygame.error:
        dw, dh = 0, 0
    if dw >= 1000 and dh >= 700:
        return min(1180, int(dw * 0.80)), min(780, int(dh * 0.82))
    if dh > 0:
        return 540, max(600, min(960, dh - 80))
    return 540, 960


def load_brand_image(rel):
    """Загружает картинку бренда Lymo (без display). None, если файла нет."""
    try:
        p = resource_path(rel)
        if os.path.exists(p):
            return pygame.image.load(p)
    except (pygame.error, OSError):
        pass
    return None


BRAND_CARD = load_brand_image("assets/brand/lymo_company_card_512.png")   # логотип КОМПАНИИ на сером градиенте
BRAND_LOGO = load_brand_image("assets/brand/lymo_logo.png")               # исходный прозрачный логотип компании
GAME_ICON_IMG = load_brand_image("assets/icon/game_icon_256.png")          # иконка ИГРЫ (ракета над Луной)
try:
    pygame.display.set_icon(GAME_ICON_IMG if GAME_ICON_IMG is not None else render_lymo_logo(32))
except pygame.error:
    pass

INIT_W, INIT_H = initial_window_size()
if IS_ANDROID:
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
else:
    screen = pygame.display.set_mode((INIT_W, INIT_H), pygame.RESIZABLE)
pygame.display.set_caption("LYMO: From Room to Moon")
clock = pygame.time.Clock()

DATA_DIR = get_user_data_dir()
SAVE_PATH = os.path.join(DATA_DIR, "lymo_save.json")
META_PATH = os.path.join(DATA_DIR, "lymo_meta.json")  # рекорд и настройки (не стираются при «Новой игре»)

C_BG_DARK = (14, 16, 22)
C_PANEL = (26, 30, 42)
C_PANEL_HI = (42, 48, 66)
C_BORDER = (75, 85, 115)
C_TEXT = (238, 242, 250)
C_MUTED = (145, 155, 180)
C_MONEY = (95, 235, 130)
C_NEON_CYAN = (45, 235, 255)
C_NEON_PINK = (255, 75, 185)
C_WARN = (255, 195, 65)
C_OK = (80, 220, 125)
C_RED = (235, 60, 75)

SPRITE_CACHE = {}
FONT_CACHE = {}
SOUND_CACHE = {}

FPS = 30 if IS_ANDROID else 60
GUEST_COOLDOWN_SEC = 60.0
FEMALE_PLAYER_NAMES = {"наташа", "катя", "natasha", "katya"}
UTILITY_INTERVAL_SEC = 30.0
UTILITY_COSTS = {
    "room": 6.0,
    "basement": 30.0,
    "moon": 140.0,
}

# --- больница
HOSPITAL_STARVE_SEC = 30.0   # столько секунд при голоде 0% -> скорая
HOSPITAL_FEE = 50            # штраф за больницу

# --- команда разработчиков
MAX_DEVS = 5
DEV_SPEED_BONUS = 0.20       # +20% к скорости сборки за каждого
DEV_PAY_INTERVAL = 60.0      # зарплата раз в минуту
DEV_BASE_SALARY = 14.0       # за одного, за интервал (умножается на «тир» локации)
DEV_BASE_HIRE = 120.0        # найм (умножается на тир и растёт на 1.5x за каждого)
SELL_MULT = 1.5              # продажа устройства: +50% к цене создания
EGG_TOTAL = 2                # количество пасхалок
BLADE_EGG_DURATION = 4.4
LOC_TIER = {"room": 1.0, "basement": 4.0, "moon": 22.0}

LANGUAGE_OPTIONS = [
    {"code": "ru", "label": "Русский"},
    {"code": "en", "label": "English"},
    {"code": "uk", "label": "Українська"},
]

TRANSLATIONS = {
    "ru": {
        "guest_empty_msg": "ой тут ничего нету приду позже",
        "loc_room": "Дом",
        "loc_basement": "Подвал",
        "loc_moon": "Луна",
        "guest_maks": "Макс",
        "guest_anton": "Антон",
        "guest_vasya": "Вася",
        "btn_restart": "Сначала",
        "btn_guests": "Гости",
        "btn_settings": "Настройки",
        "btn_close": "Закрыть",
        "btn_remove_guest": "Убрать гостя",
        "btn_start_game": "НАЧАТЬ ИГРУ",
        "btn_restart_full": "НАЧАТЬ СНАЧАЛА",
        "btn_erase": "<- Стереть",
        "btn_clear": "Очистить",
        "name_title": "ВЫБОР ИМЕНИ",
        "name_prompt": "Напиши имя или выбери:",
        "name_placeholder": "Имя...",
        "name_choose_toast": "Выбери имя, чтобы начать с начала.",
        "name_greet": "Привет, {name}! Баланс настроен.",
        "settings_title": "НАСТРОЙКИ",
        "lang_title": "ЯЗЫК",
        "sound_on": "ЗВУК: ВКЛ",
        "sound_off": "ЗВУК: ВЫКЛ",
        "audio_ready": "Драйвер звука активен",
        "audio_missing": "Аудио не найдено на устройстве",
        "audio_unavail": "Аудиоустройство недоступно в системе.",
        "sound_enabled_toast": "Звуки включены.",
        "sound_disabled_toast": "Звуки вымкнены.",
        "lang_changed_toast": "Язык: {lang}",
        "start_toast": "Старт: 100$. Еда $18, коммуналка каждые 30с.",
        "save_loaded_toast": "Автосейв загружен! Продолжаем без сброса.",
        "need_proto_guest": "Сначала собери хотя бы один прототип, чтобы звать гостей!",
        "guest_cd_toast": "Новый гость будет доступен через {sec} сек!",
        "guest_empty_notify": "{guest}: «{msg}»",
        "guest_entered_toast": "Зашёл {guest}! Награда за прототип: +{reward:.0f}$/мин.",
        "guest_left_toast": "Гость ушёл.",
        "guest_earned_toast": "Гость {guest} принёс +{bonus:.0f}$!",
        "guests_header": "ГОСТИ (+{reward:.0f}$/МИН)",
        "guests_need_proto": "Нужен хотя бы 1 прототип!",
        "guests_limit_cd": "Лимит: 1 гость в 1 мин (ждём {sec}с)",
        "guests_rewards_hint": "25-40-70-130-260-600$ по цене гаджета",
        "guests_r1": "Phone 25$  Tab 40$  Cons 70$",
        "guests_r2": "Lap 130$  PC 260$  TV 600$",
        "guests_next_pay": "До +{reward:.0f}$: {sec}с",
        "guests_inspecting": "Гость осматривает прототипы",
        "guest_tag_short": "Гости: {guest}",
        "guest_tag_cd": "Гости ({sec}с)",
        "work_busy_toast": "Сначала забери готовый прототип!",
        "craft_wrong_loc": "{gadget} собирается только в локации: {loc}!",
        "craft_need_money": "Нужно {cost}$ на {part}!",
        "craft_started": "Куплен {part}. Кодим {gadget}...",
        "print_started": "3D-принтер печатает корпус {gadget}...",
        "craft_ready_toast": "Готово! Забери {gadget} в инвентарь.",
        "collected_toast": "{gadget} в инвентаре! Тапни по подставке.",
        "stand_occupied": "Подставка уже занята. Нажми красный X чтобы снять.",
        "inv_empty": "Инвентарь пуст! Купи деталь и собери гаджет.",
        "placed_toast": "Поставил {gadget} (+{inc:.1f}$/сек)!",
        "removed_toast": "Снял {gadget} со стойки в инвентарь.",
        "loc_switched": "Переход: {loc}",
        "loc_unlocked": "Открыто: {loc}!",
        "loc_need_money": "Нужно {cost}$ для перехода в {loc}!",
        "rebirth_toast": "ПЕРЕРОЖДЕНИЕ #{num}! Множитель x{mult:.1f}! Открыта Миниигра!",
        "rebirth_need_moon": "Поставь Lymo PC или Lymo TV на Луне для перерождения!",
        "minigame_wave_start": "Волна {wave}/100! Никаких ударов — один касание и GAME OVER!",
        "minigame_exit": "Прогресс волны сохранён. Вышел из миниигры.",
        "minigame_gameover": "GAME OVER! Столкновение на волне {wave}!",
        "minigame_retry": "Запуск с волны 1/100!",
        "minigame_to_room": "Вернулся в квартиру (Дом).",
        "btn_mg_retry": "ЗАНОВО",
        "btn_mg_room": "В КВАРТИРУ",
        "minigame_won_all": "100 волн пройдены и все типы устройств собраны! Игра пройдена!",
        "minigame_won_partial": "100 волн пройдены! Собери все 6 типов устройств Lymo для финала.",
        "npc_hint": "NPC: Еда в холодильнике $18, коммуналка раз в 30с, поломки чинятся по кнопке справа.",
        "select_wrong_loc": "{gadget} собирается в локации: {loc}",
        "cutscene_line1": "Садится за ПК... Запуск космического полёта",
        "minigame_tip": "1 удар = GAME OVER! Уворачивайся от мусора и комет",
        "on_stand_suffix": "on stand",
        "only_in_loc": "Только в: {loc}",
        "minigame_btn": "МИНИИГРА",
        "rebirth_ready_btn": "ПЕРЕРОЖДЕНИЕ (x{mult:.1f})",
        "rebirth_locked_btn": "Перерождение (PC/TV Луна)",
        "win_title": "ИГРА ПРОЙДЕНА!",
        "win_subtitle": "100 волн + все гаджеты!",
        "need_room_fridge": "Холодильник только в однушке (Дом)!",
        "need_room_toilet": "Туалет только в однушке (Дом)!",
        "need_room_printer": "Принтер-кликалка только в однушке (Дом)!",
        "fridge_need_money": "Нужно {cost}$, чтобы перекусить из холодильника!",
        "ate_food_toast": "Перекусил (-{cost}$)! Сытость восстановлена.",
        "used_toilet_toast": "Сходил в туалет! Стало легче.",
        "need_food_warn": "Хочется есть! Загляни в холодильник слева в однушке (${cost}).",
        "need_toilet_warn": "Приспичило в туалет! Беги в туалет слева в однушке.",
        "starving_slow_toast": "Голод 0%! Сборка медленнее — поешь в однушке!",
        "discomfort_rest_toast": "Туалет 100% — загляни в туалет в однушке!",
        "discomfort_tag": "ТУАЛЕТ!",
        "rest_tag": "",
        "lbl_food": "Еда",
        "lbl_toilet": "Туалет",
        "lbl_printer": "Принтер",
        "printer_title": "ПРИНТЕР ДЕНЕГ",
        "printer_click_btn": "ПЕЧАТАТЬ",
        "printer_rate_hint": "0.1$ за клик",
        "utility_paid_toast": "Коммуналка ({loc}): -{cost:.0f}$",
        "utility_short_toast": "Не хватило на коммуналку ({loc})! Взято {paid:.0f}$, сборка -10% на 6с.",
        "broken_stand_toast": "Поломка! {gadget} на стойке сбоит — ремонт {cost}$.",
        "broken_equip_toast": "Сбой оборудования в локации {loc}! Ремонт {cost}$.",
        "repaired_toast": "Починено за {cost}$! Всё снова работает.",
        "repair_need_money": "Нужно {cost}$ на ремонт!",
        "broken_tag": "СЛОМАНО ${cost}",
        "btn_repair": "Починить (${cost})",
        "btn_no_repair": "Поломок нет",
    },
    "en": {
        "guest_empty_msg": "oh nothing here i'll come back later",
        "loc_room": "Room",
        "loc_basement": "Basement",
        "loc_moon": "Moon",
        "guest_maks": "Maks",
        "guest_anton": "Anton",
        "guest_vasya": "Vasya",
        "btn_restart": "Restart",
        "btn_guests": "Guests",
        "btn_settings": "Settings",
        "btn_close": "Close",
        "btn_remove_guest": "Remove guest",
        "btn_start_game": "START GAME",
        "btn_restart_full": "START OVER",
        "btn_erase": "<- Erase",
        "btn_clear": "Clear",
        "name_title": "CHOOSE NAME",
        "name_prompt": "Type a name or pick one:",
        "name_placeholder": "Name...",
        "name_choose_toast": "Pick a name to start over.",
        "name_greet": "Hi, {name}! Economy balanced.",
        "settings_title": "SETTINGS",
        "lang_title": "LANGUAGE",
        "sound_on": "SOUND: ON",
        "sound_off": "SOUND: OFF",
        "audio_ready": "Audio driver active",
        "audio_missing": "No audio device found",
        "audio_unavail": "Audio device unavailable on system.",
        "sound_enabled_toast": "Sound enabled.",
        "sound_disabled_toast": "Sound muted.",
        "lang_changed_toast": "Language: {lang}",
        "start_toast": "Start: $100. $18 food, 30s bills.",
        "save_loaded_toast": "Autosave loaded! Continuing without reset.",
        "need_proto_guest": "Craft at least one prototype first to invite guests!",
        "guest_cd_toast": "Next guest available in {sec} sec!",
        "guest_empty_notify": "{guest}: «{msg}»",
        "guest_entered_toast": "{guest} visited! Prototype reward: +{reward:.0f}$/min.",
        "guest_left_toast": "Guest left.",
        "guest_earned_toast": "Guest {guest} gave +{bonus:.0f}$!",
        "guests_header": "GUESTS (+{reward:.0f}$/MIN)",
        "guests_need_proto": "Need at least 1 prototype!",
        "guests_limit_cd": "Limit: 1 guest/min ({sec}s left)",
        "guests_rewards_hint": "25-40-70-130-260-600$ by gadget tier",
        "guests_r1": "Phone 25$  Tab 40$  Cons 70$",
        "guests_r2": "Lap 130$  PC 260$  TV 600$",
        "guests_next_pay": "Next +{reward:.0f}$: {sec}s",
        "guests_inspecting": "Guest is checking prototypes",
        "guest_tag_short": "Guest: {guest}",
        "guest_tag_cd": "Guests ({sec}s)",
        "work_busy_toast": "Collect the finished prototype first!",
        "craft_wrong_loc": "{gadget} can only be built in: {loc}!",
        "craft_need_money": "Need {cost}$ for {part}!",
        "craft_started": "Bought {part}. Coding {gadget}...",
        "print_started": "3D printer making {gadget} shell...",
        "craft_ready_toast": "Done! Collect {gadget} to inventory.",
        "collected_toast": "{gadget} in inventory! Tap a stand.",
        "stand_occupied": "Stand is busy. Tap red X to remove.",
        "inv_empty": "Inventory empty! Buy a part and build a gadget.",
        "placed_toast": "Placed {gadget} (+{inc:.1f}$/sec)!",
        "removed_toast": "Moved {gadget} back to inventory.",
        "loc_switched": "Travel: {loc}",
        "loc_unlocked": "Unlocked: {loc}!",
        "loc_need_money": "Need {cost}$ to travel to {loc}!",
        "rebirth_toast": "REBIRTH #{num}! Multiplier x{mult:.1f}! Minigame unlocked!",
        "rebirth_need_moon": "Place Lymo PC or Lymo TV on the Moon to rebirth!",
        "minigame_wave_start": "Wave {wave}/100! Zero hits allowed — 1 hit = GAME OVER!",
        "minigame_exit": "Wave progress saved. Exited minigame.",
        "minigame_gameover": "GAME OVER! Hit on wave {wave}!",
        "minigame_retry": "Starting from wave 1/100!",
        "minigame_to_room": "Returned to apartment (Room).",
        "btn_mg_retry": "RETRY",
        "btn_mg_room": "TO ROOM",
        "minigame_won_all": "100 waves cleared and all gadget types collected! Game won!",
        "minigame_won_partial": "100 waves cleared! Collect all 6 Lymo gadget types for ending.",
        "npc_hint": "NPC: Food is $18, bills hit every 30s, repair faults on the right.",
        "select_wrong_loc": "{gadget} is built in location: {loc}",
        "cutscene_line1": "Sitting at PC... Launching space flight",
        "minigame_tip": "1 hit = GAME OVER! Dodge junk, meteors & comets",
        "on_stand_suffix": "on stand",
        "only_in_loc": "Only in: {loc}",
        "minigame_btn": "MINIGAME",
        "rebirth_ready_btn": "REBIRTH (x{mult:.1f})",
        "rebirth_locked_btn": "Rebirth (PC/TV Moon)",
        "win_title": "GAME COMPLETED!",
        "win_subtitle": "100 waves + all gadgets!",
        "need_room_fridge": "Fridge is only in the Room!",
        "need_room_toilet": "Toilet is only in the Room!",
        "need_room_printer": "Money printer is only in the Room!",
        "fridge_need_money": "Need {cost}$ to eat from the fridge!",
        "ate_food_toast": "Ate food (-{cost}$)! Hunger restored.",
        "used_toilet_toast": "Used the toilet! Feeling relieved.",
        "need_food_warn": "Getting hungry! Fridge is on the left in the Room (${cost}).",
        "need_toilet_warn": "Need the toilet! Head to the toilet on the left in the Room.",
        "starving_slow_toast": "0% Hunger! Crafting is slower — eat in the Room!",
        "discomfort_rest_toast": "Toilet 100% — visit the toilet in the Room!",
        "discomfort_tag": "TOILET!",
        "rest_tag": "",
        "lbl_food": "Food",
        "lbl_toilet": "Toilet",
        "lbl_printer": "Printer",
        "printer_title": "MONEY PRINTER",
        "printer_click_btn": "PRINT",
        "printer_rate_hint": "0.1$ per click",
        "utility_paid_toast": "Utilities ({loc}): -{cost:.0f}$",
        "utility_short_toast": "Short on utilities ({loc})! Paid {paid:.0f}$, craft -10% for 6s.",
        "broken_stand_toast": "Breakdown! {gadget} on stand broke — repair {cost}$.",
        "broken_equip_toast": "Equipment fault in {loc}! Repair {cost}$.",
        "repaired_toast": "Repaired for {cost}$! Back online.",
        "repair_need_money": "Need {cost}$ for repair!",
        "broken_tag": "BROKEN ${cost}",
        "btn_repair": "Repair (${cost})",
        "btn_no_repair": "No faults",
    },
    "uk": {
        "guest_empty_msg": "ой тут нічого немає прийду пізніше",
        "loc_room": "Дім",
        "loc_basement": "Підвал",
        "loc_moon": "Місяць",
        "guest_maks": "Макс",
        "guest_anton": "Антон",
        "guest_vasya": "Вася",
        "btn_restart": "Спочатку",
        "btn_guests": "Гості",
        "btn_settings": "Налаштування",
        "btn_close": "Закрити",
        "btn_remove_guest": "Прибрати гостя",
        "btn_start_game": "ПОЧАТИ ГРУ",
        "btn_restart_full": "ПОЧАТИ СПОЧАТКУ",
        "btn_erase": "<- Стерти",
        "btn_clear": "Очистити",
        "name_title": "ВИБІР ІМЕНІ",
        "name_prompt": "Напиши ім'я або вибери:",
        "name_placeholder": "Ім'я...",
        "name_choose_toast": "Обери ім'я, щоб почати спочатку.",
        "name_greet": "Привіт, {name}! Баланс налаштовано.",
        "settings_title": "НАЛАШТУВАННЯ",
        "lang_title": "МОВА",
        "sound_on": "ЗВУК: УВІМК",
        "sound_off": "ЗВУК: ВИМК",
        "audio_ready": "Аудіодрайвер активний",
        "audio_missing": "Аудіопристрій не знайдено",
        "audio_unavail": "Аудіопристрій недоступний у системі.",
        "sound_enabled_toast": "Звуки увімкнено.",
        "sound_disabled_toast": "Звуки вимкнено.",
        "lang_changed_toast": "Мова: {lang}",
        "start_toast": "Старт: 100$. Їжа $18, комуналка кожні 30с.",
        "save_loaded_toast": "Автозбереження завантажено! Продовжуємо без скидання.",
        "need_proto_guest": "Спочатку збери хоча б один прототип, щоб кликати гостей!",
        "guest_cd_toast": "Новий гість буде доступний через {sec} сек!",
        "guest_empty_notify": "{guest}: «{msg}»",
        "guest_entered_toast": "Зайшов {guest}! Нагорода за прототип: +{reward:.0f}$/хв.",
        "guest_left_toast": "Гість пішов.",
        "guest_earned_toast": "Гість {guest} приніс +{bonus:.0f}$!",
        "guests_header": "ГОСТІ (+{reward:.0f}$/ХВ)",
        "guests_need_proto": "Потрібен хоча б 1 прототип!",
        "guests_limit_cd": "Ліміт: 1 гість за 1 хв (чекаємо {sec}с)",
        "guests_rewards_hint": "25-40-70-130-260-600$ за ціною гаджета",
        "guests_r1": "Phone 25$  Tab 40$  Cons 70$",
        "guests_r2": "Lap 130$  PC 260$  TV 600$",
        "guests_next_pay": "До +{reward:.0f}$: {sec}с",
        "guests_inspecting": "Гість оглядає прототипи",
        "guest_tag_short": "Гості: {guest}",
        "guest_tag_cd": "Гості ({sec}с)",
        "work_busy_toast": "Спочатку забери готовий прототип!",
        "craft_wrong_loc": "{gadget} збирається лише в локації: {loc}!",
        "craft_need_money": "Потрібно {cost}$ на {part}!",
        "craft_started": "Куплено {part}. Кодимо {gadget}...",
        "print_started": "3D-принтер друкує корпус {gadget}...",
        "craft_ready_toast": "Готово! Забери {gadget} в інвентар.",
        "collected_toast": "{gadget} в інвентарі! Тапни по підставці.",
        "stand_occupied": "Підставка вже зайнята. Натисни червоний X щоб зняти.",
        "inv_empty": "Інвентар порожній! Купи деталь і збери гаджет.",
        "placed_toast": "Поставив {gadget} (+{inc:.1f}$/сек)!",
        "removed_toast": "Зняв {gadget} зі стійки в інвентар.",
        "loc_switched": "Перехід: {loc}",
        "loc_unlocked": "Відкрито: {loc}!",
        "loc_need_money": "Потрібно {cost}$ для переходу в {loc}!",
        "rebirth_toast": "ПЕРЕРОДЖЕННЯ #{num}! Множник x{mult:.1f}! Відкрито Мінігру!",
        "rebirth_need_moon": "Постав Lymo PC або Lymo TV на Місяці для переродження!",
        "minigame_wave_start": "Хвиля {wave}/100! Жодних ударів — 1 дотик і GAME OVER!",
        "minigame_exit": "Прогрес хвилі збережено. Вийшов з мінігри.",
        "minigame_gameover": "GAME OVER! Зіткнення на хвилі {wave}!",
        "minigame_retry": "Старт з хвилі 1/100!",
        "minigame_to_room": "Повернувся у квартиру (Дім).",
        "btn_mg_retry": "ЗАНОВО",
        "btn_mg_room": "У КВАРТИРУ",
        "minigame_won_all": "100 хвиль пройдено та всі типи пристроїв зібрано! Гру пройдено!",
        "minigame_won_partial": "100 хвиль пройдено! Збери всі 6 типів пристроїв Lymo для фіналу.",
        "npc_hint": "NPC: Їжа $18, комуналка раз на 30с, поломки лагодяться кнопкою праворуч.",
        "select_wrong_loc": "{gadget} збирається в локації: {loc}",
        "cutscene_line1": "Сідає за ПК... Запуск космічного польоту",
        "minigame_tip": "1 удар = GAME OVER! Ухиляйся від сміття й комет",
        "on_stand_suffix": "on stand",
        "only_in_loc": "Тільки в: {loc}",
        "minigame_btn": "МІНІГРА",
        "rebirth_ready_btn": "ПЕРЕРОДЖЕННЯ (x{mult:.1f})",
        "rebirth_locked_btn": "Переродження (PC/TV Місяць)",
        "win_title": "ГРУ ПРОЙДЕНО!",
        "win_subtitle": "100 хвиль + усі гаджети!",
        "need_room_fridge": "Холодильник лише в однушці (Дім)!",
        "need_room_toilet": "Туалет лише в однушці (Дім)!",
        "need_room_printer": "Принтер-клікалка лише в однушці (Дім)!",
        "fridge_need_money": "Потрібно {cost}$, щоб перекусити з холодильника!",
        "ate_food_toast": "Перекусив (-{cost}$)! Ситість відновлено.",
        "used_toilet_toast": "Сходив у туалет! Стало легше.",
        "need_food_warn": "Хочеться їсти! Зазирни в холодильник зліва в однушці (${cost}).",
        "need_toilet_warn": "Припекло до туалету! Біжи в туалет зліва в однушці.",
        "starving_slow_toast": "Голод 0%! Збірка повільніша — поїж в однушці!",
        "discomfort_rest_toast": "Туалет 100% — загляни в туалет в однушці!",
        "discomfort_tag": "ТУАЛЕТ!",
        "rest_tag": "",
        "lbl_food": "Їжа",
        "lbl_toilet": "Туалет",
        "lbl_printer": "Принтер",
        "printer_title": "ПРИНТЕР ГРОШЕЙ",
        "printer_click_btn": "ДРУКУВАТИ",
        "printer_rate_hint": "0.1$ за клік",
        "utility_paid_toast": "Комуналка ({loc}): -{cost:.0f}$",
        "utility_short_toast": "Не вистачило на комуналку ({loc})! Взято {paid:.0f}$, збірка -10% на 6с.",
        "broken_stand_toast": "Поломка! {gadget} на стійці збоїть — ремонт {cost}$.",
        "broken_equip_toast": "Збій обладнання в локації {loc}! Ремонт {cost}$.",
        "repaired_toast": "Полагоджено за {cost}$! Знову працює.",
        "repair_need_money": "Потрібно {cost}$ на ремонт!",
        "broken_tag": "ЗЛАМАНО ${cost}",
        "btn_repair": "Лагодити (${cost})",
        "btn_no_repair": "Справно",
    },
}

# ------------------------------------------------------------------ новые строки
NEW_TRANSLATIONS = {
    "ru": {
        "sound_disabled_toast": "Звуки выключены.",
        "on_stand_suffix": "на подставке",
        "per_sec": "/с",
        "guests_r1": "Телефон 25$  Планшет 40$  Консоль 70$",
        "guests_r2": "Ноутбук 130$  ПК 260$  ТВ 600$",
        "short_phone": "Телефон", "short_tablet": "Планшет", "short_console": "Консоль",
        "short_laptop": "Ноутбук", "short_pc": "ПК", "short_tv": "ТВ",
        # кнопки и рабочая панель
        "btn_code": "Код (${cost})",
        "btn_to_inv": "В инвентарь",
        "btn_to_inv_ready": "В инвентарь!",
        "btn_pause": "Пауза",
        "btn_team": "Команда {n}/{max}",
        "btn_boost": "Ускорить (${cost})",
        "btn_boost_none": "Ускорить",
        "inv_short": "Инв", "inv_all": "всего",
        "stage_code": "КОД", "stage_print": "3D-ПЕЧАТЬ", "stage_ready": "ГОТОВО",
        "tag_slow": "[МЕДЛЕННО]",
        "info_line": "{part} ${cost} | Код:{code}с | Печать:{print}с",
        "mg_exit": "ВЫХОД", "mg_wave": "ВОЛНА {w}/{m}", "mg_1hit": "1 УДАР = KO",
        "game_over_title": "ИГРА ОКОНЧЕНА",
        "orbit_launch": "ЗАПУСК НА ОРБИТУ",
        "rebirth_label": "ПЕРЕРОЖДЕНИЕ x{mult:.1f}",
        "npc_tag": "NPC",
        # пауза / меню
        "pause_title": "ПАУЗА",
        "btn_resume": "ПРОДОЛЖИТЬ",
        "btn_to_menu": "В ГЛАВНОЕ МЕНЮ",
        "hotkeys_hint": "ESC/P пауза • F11 окно • 1-6 гаджет • C код • E в инвентарь • B ускорить • G гости • T команда",
        "menu_continue": "ПРОДОЛЖИТЬ",
        "menu_new": "НОВАЯ ИГРА",
        "menu_settings": "НАСТРОЙКИ",
        "menu_about": "ОБ ИГРЕ",
        "menu_quit": "ВЫХОД",
        "menu_record": "Рекорд денег: ${val}",
        "menu_save_info": "Сохранение: {name} • ${money} • Перерождений: {reb}",
        "menu_no_save": "Сохранений пока нет",
        "confirm_new_title": "НОВАЯ ИГРА?",
        "confirm_new_text": "Текущее сохранение будет удалено. Рекорд денег останется.",
        "confirm_restart_title": "НАЧАТЬ СНАЧАЛА?",
        "confirm_restart_text": "Весь прогресс будет потерян. Рекорд денег останется.",
        "btn_yes": "ДА", "btn_no": "НЕТ",
        "loading": "Загрузка...",
        "loading_tip_1": "Совет: гости приносят деньги, пока смотрят на твои прототипы.",
        "loading_tip_2": "Совет: не забывай есть — голод замедляет сборку.",
        "loading_tip_3": "Совет: нанимай разработчиков, чтобы собирать быстрее.",
        "loading_tip_4": "Совет: подставки приносят доход каждую секунду.",
        # настройки / об игре
        "music_vol": "Музыка", "sfx_vol": "Эффекты", "btn_about": "Об игре",
        "about_title": "ОБ ИГРЕ",
        "about_made": "Made by Lymo",
        "about_inspired": "Сделано по мотивам сериала: борьба за звание быть компанией",
        "about_version": "Версия {v}",
        # заставка
        "splash_chapter": "ГЛАВА 1",
        "splash_title": "Начало...",
        "splash_sub": "Одна комната. Сто долларов. Мечта о Луне.",
        "splash_skip": "Нажми, чтобы пропустить",
        # обучение
        "tut_title": "ОБУЧЕНИЕ {n}/{total}",
        "btn_next": "Далее", "btn_skip_tut": "Пропустить",
        "tut_1": "Привет, {name}! Это твоя комната. Ходи по полу кликом мыши или клавишами WASD / стрелки.",
        "tut_2": "Выбери гаджет внизу и нажми «Код» — купишь деталь и начнёшь собирать Lymo Phone.",
        "tut_3": "Идёт кодинг, потом печать корпуса. Следи за полосой. Пока ждёшь — загляни в холодильник слева.",
        "tut_4": "Готово! Нажми «В инвентарь», чтобы забрать гаджет.",
        "tut_5": "Теперь кликни по пустой подставке — гаджет встанет на неё и начнёт приносить деньги.",
        "tut_6": "Деньги капают каждую секунду! Копи на подвал, нанимай разработчиков («Команда»), зови гостей и не забывай про еду, туалет и ремонт. Удачи!",
        # подсказки
        "tip_stand_empty": "Пустая подставка. Выбери гаджет и кликни сюда — он начнёт приносить деньги.",
        "tip_stand_gadget": "{gadget}\n+{inc:.1f}$/с. Красный X над подставкой — снять гаджет.",
        "tip_stand_broken": "{gadget} сломан! Ремонт ${cost}: кликни по подставке или нажми «Починить».",
        "tip_fridge": "Холодильник: еда за ${cost}, сытость до 100%.",
        "tip_toilet": "Туалет: сбрасывает шкалу туалета.",
        "tip_printer": "Принтер денег: кликай и печатай копейки.",
        "tip_npc": "NPC. Кликни — он даст совет.",
        # больница
        "starving_hospital_warn": "Голод 0%! Скорая заберёт через {sec}с — срочно поешь!",
        "hosp_banner": "СКОРАЯ ЧЕРЕЗ {sec}с!",
        "hosp_arrive": "{name} слишком долго не ел. Скорая мчится на вызов!",
        "hosp_ward": "Палата. Капельница, покой и лёгкий стыд.",
        "hosp_doc": "Врач: Кушайте вовремя!",
        "hosp_bill": "Счёт за лечение: -${fee}",
        "hosp_discharged": "Выписали! Со счёта снято ${paid}. Не забывай есть.",
        # команда и ускорение
        "team_title": "КОМАНДА",
        "team_count": "Разработчиков: {n}/{max}",
        "team_bonus": "Скорость сборки: +{pct}%",
        "team_salary": "Зарплата: ${total} / мин",
        "team_next_pay": "Выплата через {sec}с",
        "team_hire": "НАНЯТЬ (${cost})",
        "team_fire": "УВОЛИТЬ",
        "team_max": "Команда уже полная!",
        "team_need_money": "Нужно ${cost}, чтобы нанять разработчика!",
        "team_hired": "Нанят разработчик #{n}! Сборка быстрее: +{pct}%.",
        "team_fired": "Разработчик уволен.",
        "team_none": "Некого увольнять.",
        "team_salary_paid": "Зарплата разработчикам: -${total}",
        "team_quit": "Не хватило на зарплату! Разработчик ушёл.",
        "team_hint": "Каждый разработчик ускоряет код и печать на 20%, но получает зарплату раз в минуту.",
        "team_boost_hint": "Кнопка «Ускорить» за деньги сразу завершает текущий этап сборки.",
        "boost_need_money": "Нужно ${cost}, чтобы ускорить!",
        "boost_done": "Ускорено за ${cost}!",
        "boost_nothing": "Нечего ускорять — сначала начни сборку.",
    },
    "en": {
        "on_stand_suffix": "on stand",
        "per_sec": "/s",
        "guests_r1": "Phone 25$  Tab 40$  Console 70$",
        "guests_r2": "Laptop 130$  PC 260$  TV 600$",
        "short_phone": "Phone", "short_tablet": "Tab", "short_console": "Console",
        "short_laptop": "Laptop", "short_pc": "PC", "short_tv": "TV",
        "btn_code": "Code (${cost})",
        "btn_to_inv": "To Inv",
        "btn_to_inv_ready": "To Inv!",
        "btn_pause": "Pause",
        "btn_team": "Team {n}/{max}",
        "btn_boost": "Boost (${cost})",
        "btn_boost_none": "Boost",
        "inv_short": "Inv", "inv_all": "all",
        "stage_code": "CODE", "stage_print": "3D-PRINT", "stage_ready": "READY",
        "tag_slow": "[SLOW]",
        "info_line": "{part} ${cost} | C:{code}s | P:{print}s",
        "mg_exit": "EXIT", "mg_wave": "WAVE {w}/{m}", "mg_1hit": "1HIT=KO",
        "game_over_title": "GAME OVER",
        "orbit_launch": "ORBIT LAUNCH",
        "rebirth_label": "REBIRTH x{mult:.1f}",
        "npc_tag": "NPC",
        "pause_title": "PAUSED",
        "btn_resume": "RESUME",
        "btn_to_menu": "MAIN MENU",
        "hotkeys_hint": "ESC/P pause • F11 window • 1-6 gadget • C code • E to inv • B boost • G guests • T team",
        "menu_continue": "CONTINUE",
        "menu_new": "NEW GAME",
        "menu_settings": "SETTINGS",
        "menu_about": "ABOUT",
        "menu_quit": "QUIT",
        "menu_record": "Money record: ${val}",
        "menu_save_info": "Save: {name} • ${money} • Rebirths: {reb}",
        "menu_no_save": "No saves yet",
        "confirm_new_title": "NEW GAME?",
        "confirm_new_text": "Your current save will be deleted. The money record stays.",
        "confirm_restart_title": "START OVER?",
        "confirm_restart_text": "All progress will be lost. The money record stays.",
        "btn_yes": "YES", "btn_no": "NO",
        "loading": "Loading...",
        "loading_tip_1": "Tip: guests pay you while they look at your prototypes.",
        "loading_tip_2": "Tip: don't forget to eat — hunger slows down building.",
        "loading_tip_3": "Tip: hire developers to build faster.",
        "loading_tip_4": "Tip: stands earn money every second.",
        "music_vol": "Music", "sfx_vol": "Effects", "btn_about": "About",
        "about_title": "ABOUT",
        "about_made": "Made by Lymo",
        "about_inspired": "Inspired by the series: the fight to be the company",
        "about_version": "Version {v}",
        "splash_chapter": "CHAPTER 1",
        "splash_title": "The Beginning...",
        "splash_sub": "One room. One hundred dollars. A dream of the Moon.",
        "splash_skip": "Tap to skip",
        "tut_title": "TUTORIAL {n}/{total}",
        "btn_next": "Next", "btn_skip_tut": "Skip",
        "tut_1": "Hi, {name}! This is your room. Walk by clicking the floor or with WASD / arrow keys.",
        "tut_2": "Pick a gadget below and press «Code» — you'll buy the part and start building the Lymo Phone.",
        "tut_3": "Coding runs first, then the shell gets printed. Watch the bar. While you wait, check the fridge on the left.",
        "tut_4": "Done! Press «To Inv» to collect the gadget.",
        "tut_5": "Now click an empty stand — the gadget goes on it and starts earning money.",
        "tut_6": "Money flows every second! Save for the basement, hire developers («Team»), invite guests and keep an eye on food, toilet and repairs. Good luck!",
        "tip_stand_empty": "Empty stand. Pick a gadget and click here — it will start earning money.",
        "tip_stand_gadget": "{gadget}\n+{inc:.1f}$/s. Red X above the stand removes the gadget.",
        "tip_stand_broken": "{gadget} is broken! Repair ${cost}: click the stand or press Repair.",
        "tip_fridge": "Fridge: food for ${cost}, hunger back to 100%.",
        "tip_toilet": "Toilet: resets the toilet meter.",
        "tip_printer": "Money printer: click to print pocket change.",
        "tip_npc": "NPC. Click for advice.",
        "starving_hospital_warn": "Hunger 0%! The ambulance comes in {sec}s — eat now!",
        "hosp_banner": "AMBULANCE IN {sec}s!",
        "hosp_arrive": "{name} hasn't eaten for too long. The ambulance is on its way!",
        "hosp_ward": "Hospital ward. A drip, some rest and mild shame.",
        "hosp_doc": "Doctor: Eat on time!",
        "hosp_bill": "Treatment bill: -${fee}",
        "hosp_discharged": "Discharged! ${paid} was taken from your account. Remember to eat.",
        "team_title": "TEAM",
        "team_count": "Developers: {n}/{max}",
        "team_bonus": "Build speed: +{pct}%",
        "team_salary": "Salary: ${total} / min",
        "team_next_pay": "Payday in {sec}s",
        "team_hire": "HIRE (${cost})",
        "team_fire": "FIRE",
        "team_max": "The team is already full!",
        "team_need_money": "You need ${cost} to hire a developer!",
        "team_hired": "Developer #{n} hired! Building is faster: +{pct}%.",
        "team_fired": "Developer fired.",
        "team_none": "Nobody to fire.",
        "team_salary_paid": "Developer salaries: -${total}",
        "team_quit": "Not enough money for salaries! A developer quit.",
        "team_hint": "Each developer speeds up coding and printing by 20% but is paid once a minute.",
        "team_boost_hint": "The Boost button finishes the current build stage instantly for money.",
        "boost_need_money": "You need ${cost} to boost!",
        "boost_done": "Boosted for ${cost}!",
        "boost_nothing": "Nothing to boost — start building first.",
    },
    "uk": {
        "sound_disabled_toast": "Звуки вимкнено.",
        "on_stand_suffix": "на підставці",
        "per_sec": "/с",
        "guests_r1": "Телефон 25$  Планшет 40$  Консоль 70$",
        "guests_r2": "Ноутбук 130$  ПК 260$  ТВ 600$",
        "short_phone": "Телефон", "short_tablet": "Планшет", "short_console": "Консоль",
        "short_laptop": "Ноутбук", "short_pc": "ПК", "short_tv": "ТВ",
        "btn_code": "Код (${cost})",
        "btn_to_inv": "В інвентар",
        "btn_to_inv_ready": "В інвентар!",
        "btn_pause": "Пауза",
        "btn_team": "Команда {n}/{max}",
        "btn_boost": "Прискорити (${cost})",
        "btn_boost_none": "Прискорити",
        "inv_short": "Інв", "inv_all": "всього",
        "stage_code": "КОД", "stage_print": "3D-ДРУК", "stage_ready": "ГОТОВО",
        "tag_slow": "[ПОВІЛЬНО]",
        "info_line": "{part} ${cost} | Код:{code}с | Друк:{print}с",
        "mg_exit": "ВИХІД", "mg_wave": "ХВИЛЯ {w}/{m}", "mg_1hit": "1 УДАР = KO",
        "game_over_title": "ГРУ ЗАКІНЧЕНО",
        "orbit_launch": "ЗАПУСК НА ОРБІТУ",
        "rebirth_label": "ПЕРЕРОДЖЕННЯ x{mult:.1f}",
        "npc_tag": "NPC",
        "pause_title": "ПАУЗА",
        "btn_resume": "ПРОДОВЖИТИ",
        "btn_to_menu": "У ГОЛОВНЕ МЕНЮ",
        "hotkeys_hint": "ESC/P пауза • F11 вікно • 1-6 гаджет • C код • E в інвентар • B прискорити • G гості • T команда",
        "menu_continue": "ПРОДОВЖИТИ",
        "menu_new": "НОВА ГРА",
        "menu_settings": "НАЛАШТУВАННЯ",
        "menu_about": "ПРО ГРУ",
        "menu_quit": "ВИХІД",
        "menu_record": "Рекорд грошей: ${val}",
        "menu_save_info": "Збереження: {name} • ${money} • Переродження: {reb}",
        "menu_no_save": "Збережень поки немає",
        "confirm_new_title": "НОВА ГРА?",
        "confirm_new_text": "Поточне збереження буде видалено. Рекорд грошей залишиться.",
        "confirm_restart_title": "ПОЧАТИ СПОЧАТКУ?",
        "confirm_restart_text": "Увесь прогрес буде втрачено. Рекорд грошей залишиться.",
        "btn_yes": "ТАК", "btn_no": "НІ",
        "loading": "Завантаження...",
        "loading_tip_1": "Порада: гості приносять гроші, поки дивляться на твої прототипи.",
        "loading_tip_2": "Порада: не забувай їсти — голод уповільнює збирання.",
        "loading_tip_3": "Порада: наймай розробників, щоб збирати швидше.",
        "loading_tip_4": "Порада: підставки приносять дохід щосекунди.",
        "music_vol": "Музика", "sfx_vol": "Ефекти", "btn_about": "Про гру",
        "about_title": "ПРО ГРУ",
        "about_made": "Made by Lymo",
        "about_inspired": "Створено за мотивами серіалу: боротьба за звання бути компанією",
        "about_version": "Версія {v}",
        "splash_chapter": "РОЗДІЛ 1",
        "splash_title": "Початок...",
        "splash_sub": "Одна кімната. Сто доларів. Мрія про Місяць.",
        "splash_skip": "Натисни, щоб пропустити",
        "tut_title": "НАВЧАННЯ {n}/{total}",
        "btn_next": "Далі", "btn_skip_tut": "Пропустити",
        "tut_1": "Привіт, {name}! Це твоя кімната. Ходи по підлозі кліком миші або клавішами WASD / стрілки.",
        "tut_2": "Обери гаджет внизу й натисни «Код» — купиш деталь і почнеш збирати Lymo Phone.",
        "tut_3": "Іде кодинг, потім друк корпусу. Стеж за смугою. Поки чекаєш — зазирни в холодильник ліворуч.",
        "tut_4": "Готово! Натисни «В інвентар», щоб забрати гаджет.",
        "tut_5": "Тепер клікни по порожній підставці — гаджет стане на неї й почне приносити гроші.",
        "tut_6": "Гроші капають щосекунди! Збирай на підвал, наймай розробників («Команда»), клич гостей і не забувай про їжу, туалет і ремонт. Успіху!",
        "tip_stand_empty": "Порожня підставка. Обери гаджет і клікни сюди — він почне приносити гроші.",
        "tip_stand_gadget": "{gadget}\n+{inc:.1f}$/с. Червоний X над підставкою — зняти гаджет.",
        "tip_stand_broken": "{gadget} зламано! Ремонт ${cost}: клікни по підставці або «Лагодити».",
        "tip_fridge": "Холодильник: їжа за ${cost}, ситість до 100%.",
        "tip_toilet": "Туалет: скидає шкалу туалету.",
        "tip_printer": "Принтер грошей: клікай і друкуй копійки.",
        "tip_npc": "NPC. Клікни — він дасть пораду.",
        "starving_hospital_warn": "Голод 0%! Швидка забере через {sec}с — терміново поїж!",
        "hosp_banner": "ШВИДКА ЧЕРЕЗ {sec}с!",
        "hosp_arrive": "{name} занадто довго не їв. Швидка мчить на виклик!",
        "hosp_ward": "Палата. Крапельниця, спокій і легкий сором.",
        "hosp_doc": "Лікар: Їжте вчасно!",
        "hosp_bill": "Рахунок за лікування: -${fee}",
        "hosp_discharged": "Виписали! З рахунку знято ${paid}. Не забувай їсти.",
        "team_title": "КОМАНДА",
        "team_count": "Розробників: {n}/{max}",
        "team_bonus": "Швидкість збирання: +{pct}%",
        "team_salary": "Зарплата: ${total} / хв",
        "team_next_pay": "Виплата через {sec}с",
        "team_hire": "НАЙНЯТИ (${cost})",
        "team_fire": "ЗВІЛЬНИТИ",
        "team_max": "Команда вже повна!",
        "team_need_money": "Потрібно ${cost}, щоб найняти розробника!",
        "team_hired": "Найнято розробника #{n}! Збирання швидше: +{pct}%.",
        "team_fired": "Розробника звільнено.",
        "team_none": "Нікого звільняти.",
        "team_salary_paid": "Зарплата розробникам: -${total}",
        "team_quit": "Не вистачило на зарплату! Розробник пішов.",
        "team_hint": "Кожен розробник прискорює код і друк на 20%, але отримує зарплату раз на хвилину.",
        "team_boost_hint": "Кнопка «Прискорити» за гроші одразу завершує поточний етап збирання.",
        "boost_need_money": "Потрібно ${cost}, щоб прискорити!",
        "boost_done": "Прискорено за ${cost}!",
        "boost_nothing": "Нічого прискорювати — спершу почни збирання.",
    },
}
for _lang_code, _extra in NEW_TRANSLATIONS.items():
    TRANSLATIONS[_lang_code].update(_extra)

# Комментарии NPC (по категориям). Подбираются по ситуации в игре.
NPC_LINES = {
    "ru": {
        "hungry0": ["Ты же голодный! Скорая уже ищет твой адрес...", "Живот сводит? Холодильник слева, не тяни!"],
        "hungry": ["Слышу, как у тебя урчит. Сходи поешь!", "На голодный желудок код не пишется."],
        "toilet": ["Ты как-то странно переминаешься... Туалет слева!", "Терпеть вредно. Туалет там."],
        "broken": ["Что-то дымится. Нажми «Починить».", "Кажется, у тебя поломка. Не игнорируй."],
        "first": ["Купи ESP32 и собери первый Lymo Phone!", "Начни с кнопки «Код» — всё с телефона начинается."],
        "move": ["У тебя хватит на подвал. Там гаджеты дороже!", "Тесновато в комнате? Пора переезжать."],
        "hire": ["Может, наймёшь разработчика? Сам всё не успеешь.", "Команда ускорит сборку. Зарплата того стоит."],
        "guest": ["Гость пришёл! Покажи ему лучшие прототипы.", "Гости платят раз в минуту — не прогоняй."],
        "base": ["Подвал — это уже серьёзно. Пахнет паяльником.", "Консоли и ноутбуки — наше всё."],
        "moon": ["Тут тихо... и воздуха нет. Зато доход огромный.", "Смотри, Земля отсюда как на ладони!"],
        "generic": ["Я NPC. Но у меня есть мнение.", "Ты точно сохранился? Автосейв раз в 5 секунд.", "Тапни по подставке — увидишь подсказку.", "Коммуналка каждые 30 секунд, не забывай.", "Я бы тоже хотел Lymo Phone...", "Рекорд денег можно посмотреть в главном меню.", "Перерождение даёт множитель дохода.", "Кто-то сказал «пицца»? Нет? Ладно."],
    },
    "en": {
        "hungry0": ["You're starving! The ambulance is already looking for your address...", "Stomach growling? Fridge is on the left, hurry!"],
        "hungry": ["I can hear your stomach. Go eat something!", "Nobody codes well on an empty stomach."],
        "toilet": ["You're shifting around oddly... Toilet's on the left!", "Holding it is bad for you. Toilet's over there."],
        "broken": ["Something's smoking. Press Repair.", "Looks like you have a fault. Don't ignore it."],
        "first": ["Buy an ESP32 and build your first Lymo Phone!", "Start with the Code button — everything begins with a phone."],
        "move": ["You can afford the basement. Gadgets there pay more!", "Cramped in this room? Time to move."],
        "hire": ["Maybe hire a developer? You can't do it all alone.", "A team speeds up building. Salaries are worth it."],
        "guest": ["A guest is here! Show them your best prototypes.", "Guests pay once a minute — don't chase them away."],
        "base": ["The basement means business. Smells like solder.", "Consoles and laptops are our bread and butter."],
        "moon": ["Quiet up here... and no air. But the income is huge.", "Look, you can see the whole Earth from here!"],
        "generic": ["I'm an NPC. But I have opinions.", "Did you save? Autosave runs every 5 seconds.", "Click a stand to see a hint.", "Bills hit every 30 seconds, don't forget.", "I'd like a Lymo Phone too...", "You can see your money record in the main menu.", "Rebirth gives an income multiplier.", "Did somebody say pizza? No? Okay."],
    },
    "uk": {
        "hungry0": ["Ти ж голодний! Швидка вже шукає твою адресу...", "Живіт зводить? Холодильник ліворуч, не барись!"],
        "hungry": ["Чую, як у тебе бурчить. Піди поїж!", "На голодний шлунок код не пишеться."],
        "toilet": ["Ти якось дивно переминаєшся... Туалет ліворуч!", "Терпіти шкідливо. Туалет он там."],
        "broken": ["Щось димить. Натисни «Лагодити».", "Схоже, у тебе поломка. Не ігноруй."],
        "first": ["Купи ESP32 і збери перший Lymo Phone!", "Почни з кнопки «Код» — усе починається з телефону."],
        "move": ["Тобі вистачить на підвал. Там гаджети дорожчі!", "Тісно в кімнаті? Час переїжджати."],
        "hire": ["Може, наймеш розробника? Сам усе не встигнеш.", "Команда прискорить збирання. Зарплата того варта."],
        "guest": ["Гість прийшов! Покажи йому найкращі прототипи.", "Гості платять раз на хвилину — не проганяй."],
        "base": ["Підвал — це вже серйозно. Пахне паяльником.", "Консолі й ноутбуки — наше все."],
        "moon": ["Тут тихо... і повітря немає. Зате дохід величезний.", "Дивись, Земля звідси як на долоні!"],
        "generic": ["Я NPC. Але маю свою думку.", "Ти точно зберігся? Автосейв раз на 5 секунд.", "Клікни по підставці — побачиш підказку.", "Комуналка кожні 30 секунд, не забувай.", "Я б теж хотів Lymo Phone...", "Рекорд грошей можна побачити в головному меню.", "Переродження дає множник доходу.", "Хтось сказав «піца»? Ні? Гаразд."],
    },
}

GUEST_LINES = {
    "ru": ["Круто!", "Хм, интересно...", "Беру! Шучу.", "А что внутри?", "Вау, {g}!", "Дорого, но красиво."],
    "en": ["Cool!", "Hm, interesting...", "I'll take it! Kidding.", "What's inside?", "Wow, a {g}!", "Pricey, but pretty."],
    "uk": ["Круто!", "Хм, цікаво...", "Беру! Жартую.", "А що всередині?", "Вау, {g}!", "Дорого, але гарно."],
}


# ------------------------------------------------------------------ продажа и пасхалки
NEW_TRANSLATIONS_2 = {
    "ru": {
        "btn_to_inv": "В инв.", "btn_to_inv_ready": "В инв.!",
        "btn_sell": "Продать (+${price})",
        "btn_sell_none": "Продать",
        "sell_done": "Продан {gadget} за ${price} (+50% к цене создания).",
        "sell_nothing": "{gadget} нет в инвентаре — нечего продавать.",
        "tip_stand_gadget": "{gadget}\n+{inc:.1f}$/с. Красный X — снять. ПКМ — продать за ${price}.",
        "tip_nightstand": "Тумбочка. Интересно, что в ящике?",
        "tip_pc": "Компьютер. Можно заглянуть на YouTube.",
        "egg_found": "Пасхалка найдена! {n}/{total}",
        "egg_blade_1": "Что тут у меня в ящике...",
        "egg_blade_2": "Лезвие? Нет, оно мне не нужно.",
        "egg_blade_3": "Выкинул в окно. Лучше буду кодить!",
        "yt_sub": "YouTube-канал: прототипы и гаджеты",
        "yt_hint": "Спасибо, что играешь! Подпишись на lymoprototypes, чтобы не пропустить новые прототипы.",
        "yt_btn": "ПОДПИСАТЬСЯ (+$10)",
        "yt_btn_done": "ВЫ ПОДПИСАНЫ",
        "yt_reward": "Подписка оформлена! Бонус +$10.",
        "about_eggs": "Пасхалки: {n}/{total}",
        "hotkeys_hint": "ESC/P пауза • F11 окно • 1-6 гаджет • C код • E в инв. • V продать • B ускорить • G гости • T команда",
    },
    "en": {
        "btn_sell": "Sell (+${price})",
        "btn_sell_none": "Sell",
        "sell_done": "Sold {gadget} for ${price} (+50% of build cost).",
        "sell_nothing": "No {gadget} in inventory — nothing to sell.",
        "tip_stand_gadget": "{gadget}\n+{inc:.1f}$/s. Red X removes it. Right-click sells for ${price}.",
        "tip_nightstand": "Nightstand. What's in the drawer?",
        "tip_pc": "Computer. You can peek at YouTube.",
        "egg_found": "Easter egg found! {n}/{total}",
        "egg_blade_1": "What do I have in this drawer...",
        "egg_blade_2": "A blade? No, I don't need it.",
        "egg_blade_3": "Tossed it out the window. Better to code!",
        "yt_sub": "YouTube channel: prototypes and gadgets",
        "yt_hint": "Thanks for playing! Subscribe to lymoprototypes so you don't miss new prototypes.",
        "yt_btn": "SUBSCRIBE (+$10)",
        "yt_btn_done": "SUBSCRIBED",
        "yt_reward": "Subscribed! Bonus +$10.",
        "about_eggs": "Easter eggs: {n}/{total}",
        "hotkeys_hint": "ESC/P pause • F11 window • 1-6 gadget • C code • E to inv • V sell • B boost • G guests • T team",
    },
    "uk": {
        "btn_to_inv": "В інв.", "btn_to_inv_ready": "В інв.!",
        "btn_sell": "Продати (+${price})",
        "btn_sell_none": "Продати",
        "sell_done": "Продано {gadget} за ${price} (+50% до ціни створення).",
        "sell_nothing": "{gadget} немає в інвентарі — нічого продавати.",
        "tip_stand_gadget": "{gadget}\n+{inc:.1f}$/с. Червоний X — зняти. ПКМ — продати за ${price}.",
        "tip_nightstand": "Тумбочка. Цікаво, що в шухляді?",
        "tip_pc": "Комп'ютер. Можна зазирнути на YouTube.",
        "egg_found": "Пасхалку знайдено! {n}/{total}",
        "egg_blade_1": "Що тут у мене в шухляді...",
        "egg_blade_2": "Лезо? Ні, воно мені не потрібне.",
        "egg_blade_3": "Викинув у вікно. Краще кодитиму!",
        "yt_sub": "YouTube-канал: прототипи та гаджети",
        "yt_hint": "Дякуємо, що граєш! Підпишись на lymoprototypes, щоб не пропустити нові прототипи.",
        "yt_btn": "ПІДПИСАТИСЯ (+$10)",
        "yt_btn_done": "ВИ ПІДПИСАНІ",
        "yt_reward": "Підписку оформлено! Бонус +$10.",
        "about_eggs": "Пасхалки: {n}/{total}",
        "hotkeys_hint": "ESC/P пауза • F11 вікно • 1-6 гаджет • C код • E в інвентар • V продати • B прискорити • G гості • T команда",
    },
}
for _lang_code, _extra in NEW_TRANSLATIONS_2.items():
    TRANSLATIONS[_lang_code].update(_extra)


def tr(_lang, key, **kwargs):
    code = _lang if _lang in TRANSLATIONS else "ru"
    template = TRANSLATIONS[code].get(key) or TRANSLATIONS["ru"].get(key) or key
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, ValueError, IndexError):
            return template
    return template


def get_location_label(lang, loc_id):
    return tr(lang, f"loc_{loc_id}")


def get_guest_label(lang, guest_key):
    mapping = {
        "maks": "guest_maks",
        "anton": "guest_anton",
        "vasya": "guest_vasya",
        "Макс": "guest_maks",
        "Антон": "guest_anton",
        "Вася": "guest_vasya",
        "Maks": "guest_maks",
        "Anton": "guest_anton",
        "Vasya": "guest_vasya",
    }
    tkey = mapping.get(guest_key)
    return tr(lang, tkey) if tkey else str(guest_key)


def is_female_player_name(name):
    cleaned = " ".join(str(name or "").strip().split()).lower()
    return cleaned in FEMALE_PLAYER_NAMES


# ============================================================ ЗВУК: эффекты
SFX_VOLUME = 0.7


def get_mixer_params():
    info = pygame.mixer.get_init()
    if info:
        freq, fmt, channels = info
        sample_rate = max(8000, int(freq))
        ch = 2 if int(channels) >= 2 else 1
        return sample_rate, ch
    return 22050, 1


def build_tone_sound(freqs, duration_sec, wave_type="square", volume=0.14, slide_to=None):
    if not MIXER_READY:
        return None
    sample_rate, channels = get_mixer_params()
    total_samples = max(1, int(sample_rate * duration_sec))
    freq_list = freqs if isinstance(freqs, (list, tuple)) else [freqs]
    seg_len = max(1, total_samples // len(freq_list))
    buf = array.array("h")

    fade_in = min(total_samples // 6, int(sample_rate * 0.008))
    fade_out = min(total_samples // 4, int(sample_rate * 0.03))

    for i in range(total_samples):
        seg_idx = min(len(freq_list) - 1, i // seg_len)
        base_f = freq_list[seg_idx]
        if slide_to is not None:
            f = base_f + (slide_to - base_f) * (i / float(total_samples))
        else:
            f = base_f

        t = i / float(sample_rate)
        phase = (t * f) % 1.0

        if wave_type == "square":
            raw_val = 1.0 if phase < 0.5 else -1.0
        elif wave_type == "triangle":
            raw_val = 4.0 * abs(phase - 0.5) - 1.0
        elif wave_type == "saw":
            raw_val = 2.0 * phase - 1.0
        elif wave_type == "noise":
            raw_val = random.uniform(-1.0, 1.0)
        else:
            raw_val = math.sin(2.0 * math.pi * t * f)

        env = 1.0
        if fade_in > 0 and i < fade_in:
            env *= i / float(fade_in)
        if fade_out > 0 and (total_samples - i) < fade_out:
            env *= (total_samples - i) / float(fade_out)

        val = int(max(-32767, min(32767, raw_val * env * volume * 32767)))
        for _ in range(channels):
            buf.append(val)

    try:
        return pygame.mixer.Sound(buffer=buf.tobytes())
    except pygame.error:
        return None


SFX_SPECS = {
    "ui_click": ([660, 880], 0.055, "square", 0.08, None),
    "ui_warn": ([260, 195], 0.11, "saw", 0.09, None),
    "ui_collect": ([523, 659, 784, 1046], 0.16, "triangle", 0.12, None),
    "transition": ([320, 480], 0.14, "triangle", 0.08, 640),
    "rebirth": ([330, 440, 660, 880, 1320], 0.28, "square", 0.12, None),
    "pause_on": ([523, 392], 0.10, "triangle", 0.09, None),
    "pause_off": ([392, 523], 0.10, "triangle", 0.09, None),
    "hire": ([523, 659, 784], 0.20, "triangle", 0.11, None),
    "boost": ([392, 523, 659, 880, 1175], 0.24, "square", 0.09, None),
    "splash": ([262, 330, 392, 523, 659], 0.60, "triangle", 0.10, None),
    "siren": ([660, 880, 660, 880, 660, 880], 1.10, "square", 0.06, None),
    "beep": ([1000], 0.12, "sine", 0.09, None),
    "work_phone_code": ([740, 980, 740], 0.09, "square", 0.09, None),
    "work_phone_print": ([420, 460], 0.11, "triangle", 0.10, None),
    "work_tablet_code": ([587, 880, 1174], 0.10, "triangle", 0.09, None),
    "work_tablet_print": ([360, 390], 0.12, "square", 0.09, None),
    "work_console_code": ([440, 554, 659, 880], 0.11, "square", 0.10, None),
    "work_console_print": ([240, 310], 0.12, "saw", 0.10, None),
    "work_laptop_code": ([520, 780, 650, 910], 0.10, "square", 0.09, None),
    "work_laptop_print": ([310, 350], 0.12, "triangle", 0.10, None),
    "work_pc_code": ([660, 990, 1320, 880], 0.11, "saw", 0.10, None),
    "work_pc_print": ([210, 270, 330], 0.13, "square", 0.10, None),
    "work_tv_code": ([494, 740, 987, 1480], 0.12, "triangle", 0.10, None),
    "work_tv_print": ([190, 250, 310], 0.14, "saw", 0.10, None),
}


def get_sound(key):
    if not MIXER_READY:
        return None
    if key in SOUND_CACHE:
        return SOUND_CACHE[key]
    spec = SFX_SPECS.get(key)
    if not spec:
        SOUND_CACHE[key] = None
        return None
    snd = build_tone_sound(*spec)
    SOUND_CACHE[key] = snd
    return snd


def play_sfx(key):
    if not SOUND_ENABLED or SFX_VOLUME <= 0.001:
        return
    if not MIXER_READY and not init_audio_mixer():
        return
    snd = get_sound(key)
    if snd is not None:
        try:
            snd.set_volume(SFX_VOLUME)
            snd.play()
        except pygame.error:
            pass


# ============================================================ ЗВУК: музыка
# Музыка синтезируется в фоновом потоке во время загрузочного экрана.
def _midi_freq(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


# аккорды: (бас, (три ноты))
CHORDS = {
    "C": (48, (55, 60, 64)),
    "G": (43, (55, 59, 62)),
    "Am": (45, (57, 60, 64)),
    "F": (41, (53, 57, 60)),
    "Dm": (50, (57, 62, 65)),
    "Em": (52, (55, 59, 64)),
    "E": (40, (56, 59, 64)),
}
_ = None
MUSIC_SPECS = {
    # спокойная тема для меню
    "menu": {
        "bpm": 84,
        "prog": ["C", "G", "Am", "F", "C", "G", "F", "C"],
        "melody": [
            [79, _, _, 76, _, _, 72, _], [74, _, _, 71, _, _, 74, _],
            [76, _, _, 72, _, _, 69, _], [77, _, _, 72, _, _, 69, _],
            [79, _, 76, _, 72, _, 76, _], [74, _, 71, _, 67, _, 71, _],
            [72, _, 77, _, 76, _, 72, _], [76, _, _, _, 72, _, _, _],
        ],
        "lead": ("sine", 0.10, 2.2, 0.5),
        "pad": True, "bass": "long", "arp": False, "drums": False,
    },
    # основная тема игры
    "game": {
        "bpm": 112,
        "prog": ["Am", "F", "C", "G", "Am", "F", "G", "C"],
        "melody": [
            [76, _, 79, 76, 72, _, 74, _], [77, _, 76, 72, 69, _, 72, _],
            [79, _, 76, 72, 76, _, 79, _], [74, _, 71, 74, 79, _, 74, _],
            [76, _, 79, 81, 79, _, 76, _], [77, _, 81, 77, 72, _, 76, 77],
            [74, _, 79, 74, 71, _, 74, _], [72, _, 76, 79, 84, _, 79, _],
        ],
        "lead": ("square", 0.075, 3.4, 0.25),
        "pad": False, "bass": "groove", "arp": True, "drums": True,
    },
    # напряжённая тема космической миниигры
    "space": {
        "bpm": 138,
        "prog": ["Am", "Am", "F", "G", "Am", "Am", "Dm", "E"],
        "melody": [
            [81, _, 81, 76, _, 76, 79, _], [81, _, 84, 81, _, 79, 76, _],
            [77, _, 77, 72, _, 72, 76, _], [79, _, 79, 74, _, 74, 71, _],
            [81, _, 81, 76, _, 76, 79, _], [84, _, 81, 79, _, 76, 79, 81],
            [74, _, 77, 81, _, 77, 74, _], [76, _, 80, 83, _, 80, 76, _],
        ],
        "lead": ("square", 0.07, 5.0, 0.125),
        "pad": False, "bass": "pulse", "arp": False, "drums": True,
    },
}


def _synth_note(freq, dur, rate, wave, vol, decay, duty=0.5, attack=0.004, release=0.02):
    n = max(2, int(rate * dur))
    out = [0.0] * n
    step = freq / float(rate)
    ph = 0.0
    att = max(1, int(attack * rate))
    rel = max(1, int(release * rate))
    k = math.exp(-decay / (dur * rate)) if decay > 0 else 1.0
    env = 1.0
    two_pi = 6.283185307179586
    for i in range(n):
        ph += step
        if ph >= 1.0:
            ph -= 1.0
        if wave == "square":
            v = 1.0 if ph < duty else -1.0
        elif wave == "triangle":
            v = 4.0 * abs(ph - 0.5) - 1.0
        elif wave == "saw":
            v = 2.0 * ph - 1.0
        else:
            v = math.sin(two_pi * ph)
        a = (i / att) if i < att else 1.0
        left = n - i
        if left < rel:
            a = min(a, left / rel)
        out[i] = v * env * a * vol
        env *= k
    return out


def _synth_kick(rate):
    n = int(rate * 0.15)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        f = 150.0 - 105.0 * (i / n)
        ph += f / rate
        out[i] = math.sin(6.283185307 * ph) * math.exp(-5.0 * i / n) * 0.34
    return out


def _synth_noise(rate, dur, vol, decay):
    n = int(rate * dur)
    return [(random.random() * 2.0 - 1.0) * math.exp(-decay * i / n) * vol for i in range(n)]


def build_music_track(name, rate, channels):
    spec = MUSIC_SPECS[name]
    step_n = int(round(60.0 / spec["bpm"] / 2.0 * rate))
    bars = len(spec["prog"])
    total = bars * 8 * step_n
    master = [0.0] * total
    cache = {}

    def note(freq, dur, wave, vol, decay, duty=0.5, attack=0.004, release=0.02):
        key = (round(freq, 2), round(dur, 3), wave, vol, decay, duty, attack, release)
        buf = cache.get(key)
        if buf is None:
            buf = _synth_note(freq, dur, rate, wave, vol, decay, duty, attack, release)
            cache[key] = buf
        return buf

    def add(buf, start):
        end = start + len(buf)
        if end <= total:
            master[start:end] = [a + b for a, b in zip(master[start:end], buf)]
        else:
            first = total - start
            master[start:total] = [a + b for a, b in zip(master[start:total], buf[:first])]
            rest = end - total
            master[0:rest] = [a + b for a, b in zip(master[0:rest], buf[first:])]

    kick = _synth_kick(rate)
    snare = _synth_noise(rate, 0.10, 0.13, 6.0)
    hat = _synth_noise(rate, 0.035, 0.05, 5.0)
    lead_wave, lead_vol, lead_decay, lead_duty = spec["lead"]
    step_sec = step_n / float(rate)

    for bar, cname in enumerate(spec["prog"]):
        bass_m, tri = CHORDS[cname]
        bar_start = bar * 8 * step_n
        if spec["pad"]:
            for m in tri:
                add(note(_midi_freq(m), step_sec * 8, "triangle", 0.030, 0.6, 0.5, 0.18, 0.35), bar_start)
        for st in range(8):
            s0 = bar_start + st * step_n
            # бас
            if spec["bass"] == "long" and st == 0:
                add(note(_midi_freq(bass_m), step_sec * 7.5, "triangle", 0.10, 1.2, 0.5, 0.02, 0.2), s0)
            elif spec["bass"] == "groove" and st in (0, 2, 4, 6):
                m = bass_m + (7 if st == 4 else 0)
                add(note(_midi_freq(m), step_sec * 1.9, "triangle", 0.13, 2.0, 0.5, 0.006, 0.05), s0)
            elif spec["bass"] == "pulse":
                add(note(_midi_freq(bass_m), step_sec * 0.95, "square", 0.055, 2.5, 0.35, 0.004, 0.03), s0)
            # арпеджио
            if spec["arp"]:
                m = tri[[0, 1, 2, 1, 0, 1, 2, 1][st]] + 12
                add(note(_midi_freq(m), step_sec * 0.9, "square", 0.028, 3.0, 0.25), s0)
            # мелодия
            mel = spec["melody"][bar][st]
            if mel is not None:
                add(note(_midi_freq(mel), step_sec * (2.4 if lead_wave == "sine" else 1.8), lead_wave, lead_vol,
                         lead_decay, lead_duty, 0.006, 0.04), s0)
            # ударные
            if spec["drums"]:
                if st in (0, 4):
                    add(kick, s0)
                if st in (2, 6):
                    add(snare, s0)
                add(hat, s0)
                if name == "space" and st == 3:
                    add(kick, s0)

    peak = max(max(master), -min(master), 0.0001)
    gain = min(1.0, 0.78 / peak) * 32767.0
    mono = array.array("h", [int(max(-32767.0, min(32767.0, x * gain))) for x in master])
    if channels == 2:
        out = array.array("h", [0]) * (len(mono) * 2)
        out[0::2] = mono
        out[1::2] = mono
        return out.tobytes()
    return mono.tobytes()


class MusicPlayer:
    def __init__(self):
        self.raw = {}
        self.sounds = {}
        self.thread = None
        self.volume = 0.5
        self.enabled = True
        self.want = None
        self.playing = None
        self.build_done = False

    def start_build(self):
        if not MIXER_READY or self.thread is not None:
            return
        rate, ch = get_mixer_params()

        def work():
            for track in ("menu", "game", "space"):
                try:
                    self.raw[track] = build_music_track(track, rate, ch)
                except Exception:
                    pass
            self.build_done = True

        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def poll(self):
        """Вызывается из основного потока: превращает готовые данные в Sound."""
        if not MIXER_READY:
            return
        for track in list(self.raw.keys()):
            data = self.raw.pop(track, None)
            if data is None or track in self.sounds:
                continue
            try:
                snd = pygame.mixer.Sound(buffer=data)
                snd.set_volume(self.volume)
                self.sounds[track] = snd
            except pygame.error:
                self.sounds[track] = None
        self._sync()

    def set_track(self, name):
        if name != self.want:
            self.want = name
            self._sync()

    def set_volume(self, v):
        self.volume = max(0.0, min(1.0, float(v)))
        for snd in self.sounds.values():
            if snd is not None:
                snd.set_volume(self.volume)

    def set_enabled(self, flag):
        self.enabled = bool(flag)
        self._sync()

    def _sync(self):
        if not MIXER_READY:
            return
        try:
            ch = pygame.mixer.Channel(0)
            if not self.enabled or self.want is None or self.volume <= 0.001:
                if self.playing is not None:
                    ch.fadeout(400)
                    self.playing = None
                return
            if self.playing == self.want and ch.get_busy():
                return
            snd = self.sounds.get(self.want)
            if snd is None:
                return
            ch.play(snd, loops=-1, fade_ms=900)
            self.playing = self.want
        except pygame.error:
            pass


MUSIC = MusicPlayer()


def apply_audio_settings(music_volume, sfx_volume, enabled):
    global SFX_VOLUME, SOUND_ENABLED
    SFX_VOLUME = max(0.0, min(1.0, float(sfx_volume)))
    SOUND_ENABLED = bool(enabled and MIXER_READY)
    MUSIC.set_volume(music_volume)
    MUSIC.set_enabled(SOUND_ENABLED)


# ============================================================ ТЕКСТ (с кэшем)
FONT_NAME_CANDIDATES = ("Press Start 2P", "VT323", "DejaVu Sans Mono", "Consolas", "Courier New")
_FONT_PATH_STATE = {"done": False, "path": None}
TEXT_CACHE = {}
WIDTH_CACHE = {}
FIT_CACHE = {}
LAYOUT_CACHE = {}
MIN_FONT = 9


def _resolve_font_path():
    if not _FONT_PATH_STATE["done"]:
        _FONT_PATH_STATE["done"] = True
        bundled = resource_path(os.path.join("assets", "fonts", "DejaVuSansMono-Bold.ttf"))
        if os.path.isfile(bundled):
            _FONT_PATH_STATE["path"] = bundled
            return _FONT_PATH_STATE["path"]
        for name in FONT_NAME_CANDIDATES:
            try:
                p = pygame.font.match_font(name, bold=True)
            except Exception:
                p = None
            if p:
                _FONT_PATH_STATE["path"] = p
                break
        if _FONT_PATH_STATE["path"] is None and IS_ANDROID:
            for sys_font in (
                "/system/fonts/DroidSansMono.ttf",
                "/system/fonts/Roboto-Bold.ttf",
                "/system/fonts/NotoSans-Bold.ttf",
            ):
                if os.path.isfile(sys_font):
                    _FONT_PATH_STATE["path"] = sys_font
                    break
    return _FONT_PATH_STATE["path"]


def get_pixel_font(size):
    size = max(MIN_FONT, min(90, int(size)))
    f = FONT_CACHE.get(size)
    if f is None:
        try:
            f = pygame.font.Font(_resolve_font_path(), size)
        except Exception:
            f = pygame.font.Font(None, size)
        FONT_CACHE[size] = f
    return f


def get_letter_spacing(size):
    return max(1, int(size * 0.05))


def text_width(text, size, spacing=None):
    sz = max(MIN_FONT, min(90, int(size)))
    sp = get_letter_spacing(sz) if spacing is None else spacing
    key = (text, sz, sp)
    v = WIDTH_CACHE.get(key)
    if v is None:
        if not text:
            v = 0
        else:
            f = get_pixel_font(sz)
            v = sum(f.size(ch)[0] for ch in text) + sp * (len(text) - 1)
        if len(WIDTH_CACHE) > 8000:
            WIDTH_CACHE.clear()
        WIDTH_CACHE[key] = v
    return v


def measure_spaced_text(font_obj, text, spacing):
    txt = str(text)
    if not txt:
        return 0, font_obj.get_height()
    return sum(font_obj.size(ch)[0] for ch in txt) + spacing * (len(txt) - 1), font_obj.get_height()


def render_spaced_text(font_obj, text, color, spacing):
    txt = str(text)
    if not txt:
        return pygame.Surface((1, font_obj.get_height()), pygame.SRCALPHA)
    glyphs = [font_obj.render(ch, False, color) for ch in txt]
    total_w = sum(g.get_width() for g in glyphs) + spacing * max(0, len(glyphs) - 1)
    max_h = max((g.get_height() for g in glyphs), default=font_obj.get_height())
    surf = pygame.Surface((max(1, total_w), max(1, max_h)), pygame.SRCALPHA)
    cur_x = 0
    for g in glyphs:
        surf.blit(g, (cur_x, 0))
        cur_x += g.get_width() + spacing
    return surf


def get_text_surface(text, color, size, spacing, shadow):
    key = (text, color, size, spacing, shadow)
    entry = TEXT_CACHE.get(key)
    if entry is None:
        f = get_pixel_font(size)
        raw = render_spaced_text(f, text, color, spacing)
        rw, rh = raw.get_size()
        if shadow:
            sh = render_spaced_text(f, text, (6, 8, 12), spacing)
            comb = pygame.Surface((rw + 2, rh + 2), pygame.SRCALPHA)
            comb.blit(sh, (2, 2))
            comb.blit(raw, (0, 0))
            surf = comb
        else:
            surf = raw
        if len(TEXT_CACHE) > 1800:
            TEXT_CACHE.clear()
        entry = (surf, rw, rh)
        TEXT_CACHE[key] = entry
    return entry


def ellipsize(text, size, max_w, force=False):
    txt = str(text)
    if not force and text_width(txt, size) <= max_w:
        return txt
    t = txt
    while len(t) > 1 and text_width(t + "...", size) > max_w:
        t = t[:-1]
    return t + "..."


def fit_font_size_for_box(text, preferred_size, max_width, min_size=MIN_FONT):
    """Подбирает размер шрифта, чтобы текст влез по ширине (может уменьшать до 9px).
    min_size оставлен для совместимости со старым кодом и игнорируется."""
    txt = str(text)
    sz = max(MIN_FONT, min(90, int(preferred_size)))
    if max_width <= 8 or not txt:
        return sz
    key = (txt, sz, int(max_width))
    r = FIT_CACHE.get(key)
    if r is not None:
        return r
    cur = sz
    while cur > MIN_FONT and text_width(txt, cur) > max_width:
        cur -= 1
    if len(FIT_CACHE) > 6000:
        FIT_CACHE.clear()
    FIT_CACHE[key] = cur
    return cur


def draw_pixel_text(surf, text, x, y, color, size=22, align="left", shadow=True, letter_spacing=None, max_w=None):
    sz = max(MIN_FONT, min(90, int(size)))
    txt = str(text)
    if max_w is not None and max_w > 8:
        sz = fit_font_size_for_box(txt, sz, max_w)
        if text_width(txt, sz) > max_w:
            txt = ellipsize(txt, sz, max_w)
    sp = get_letter_spacing(sz) if letter_spacing is None else max(0, int(letter_spacing))
    s, rw, rh = get_text_surface(txt, tuple(color), sz, sp, shadow)
    rx, ry = int(x), int(y)
    if align == "center":
        rx -= rw // 2
        ry -= rh // 2
    elif align == "right":
        rx -= rw
    surf.blit(s, (rx, ry))
    return rw, rh


def wrap_text(text, size, max_w):
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for wd in para.split(" "):
            cand = wd if not cur else cur + " " + wd
            if text_width(cand, size) <= max_w:
                cur = cand
                continue
            if cur:
                lines.append(cur)
                cur = ""
            if text_width(wd, size) <= max_w:
                cur = wd
            else:
                piece = ""
                for ch in wd:
                    if text_width(piece + ch, size) <= max_w:
                        piece += ch
                    else:
                        lines.append(piece)
                        piece = ch
                cur = piece
        lines.append(cur)
    return lines


def layout_text_block(text, size, width, height, min_size=11, line_gap=3):
    key = (text, int(size), int(width), int(height), int(min_size), line_gap)
    res = LAYOUT_CACHE.get(key)
    if res is not None:
        return res
    max_w = max(10, int(width))
    sz = max(MIN_FONT, int(size))
    lines, lh = [], 12
    while True:
        lines = wrap_text(text, sz, max_w)
        lh = get_pixel_font(sz).get_height()
        total = len(lines) * lh + (len(lines) - 1) * line_gap
        if total <= height or sz <= max(MIN_FONT, int(min_size)):
            break
        sz -= 1
    if total > height:
        max_lines = max(1, (int(height) + line_gap) // (lh + line_gap))
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = ellipsize(lines[-1], sz, max_w, force=True)
    res = (lines, sz, lh)
    if len(LAYOUT_CACHE) > 800:
        LAYOUT_CACHE.clear()
    LAYOUT_CACHE[key] = res
    return res


def draw_text_block(surf, text, rect, color, size, min_size=11, align="center", valign="center", shadow=True, line_gap=3):
    """Текст с переносом строк внутри прямоугольника (никогда не вылезает за рамки)."""
    pad = 4
    inner_w = max(10, rect.width - pad * 2)
    lines, sz, lh = layout_text_block(text, size, inner_w, rect.height, min_size, line_gap)
    total = len(lines) * lh + (len(lines) - 1) * line_gap
    if valign == "top":
        y = rect.top
    elif valign == "bottom":
        y = rect.bottom - total
    else:
        y = rect.top + (rect.height - total) // 2
    for ln in lines:
        if align == "left":
            draw_pixel_text(surf, ln, rect.left + pad, y, color, size=sz, align="left", shadow=shadow)
        elif align == "right":
            draw_pixel_text(surf, ln, rect.right - pad, y, color, size=sz, align="right", shadow=shadow)
        else:
            draw_pixel_text(surf, ln, rect.centerx, y + lh // 2, color, size=sz, align="center", shadow=shadow)
        y += lh + line_gap
    return len(lines)


def get_fonts(scale_factor):
    s = max(0.95, min(1.55, scale_factor))
    return (
        max(22, min(70, int(24 * s))),
        max(26, min(70, int(32 * s))),
        max(30, min(70, int(44 * s))),
    )


# ============================================================ КЭШИ ПОВЕРХНОСТЕЙ
SOLID_CACHE = {}
TILED_CACHE = {}
FLIP_CACHE = {}


def blit_fade(surf, w, h, rgb, alpha):
    """Быстрое затемнение: один закэшированный сплошной Surface + set_alpha (без SRCALPHA на весь экран)."""
    a = int(max(0, min(255, alpha)))
    if a <= 0:
        return
    key = (w, h, tuple(rgb))
    s = SOLID_CACHE.get(key)
    if s is None:
        if len(SOLID_CACHE) > 16:
            SOLID_CACHE.clear()
        s = pygame.Surface((w, h))
        s.fill(rgb)
        SOLID_CACHE[key] = s
    s.set_alpha(a)
    surf.blit(s, (0, 0))


def flipped(spr):
    ent = FLIP_CACHE.get(id(spr))
    if ent is None or ent[0] is not spr:
        ent = (spr, pygame.transform.flip(spr, True, False))
        FLIP_CACHE[id(spr)] = ent
    return ent[1]

def make_sprite_from_grid(grid, palette, scale=3):
    h = len(grid)
    w = len(grid[0])
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in palette and palette[ch] is not None:
                surf.set_at((x, y), palette[ch])
    return pygame.transform.scale(surf, (w * scale, h * scale))


def get_tile_texture(kind, scale=3):
    key = ("tile", kind, scale)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]

    surf = pygame.Surface((16, 16))
    if kind == "room_floor":
        surf.fill((118, 102, 84))
        for y in range(16):
            for x in range(16):
                if y in (0, 8):
                    surf.set_at((x, y), (92, 78, 63))
                elif (y < 8 and x == 6) or (y >= 8 and x == 11):
                    surf.set_at((x, y), (92, 78, 63))
                elif (x + y * 3) % 7 == 0:
                    surf.set_at((x, y), (128, 111, 92))
                elif (x * 2 + y) % 11 == 0:
                    surf.set_at((x, y), (106, 91, 74))

    elif kind == "room_wall":
        surf.fill((165, 162, 154))
        for y in range(16):
            for x in range(16):
                if (x + y) % 8 == 0:
                    surf.set_at((x, y), (154, 151, 143))
                if y == 15:
                    surf.set_at((x, y), (120, 116, 108))

    elif kind == "basement_floor":
        surf.fill((18, 18, 28))
        for y in range(16):
            for x in range(16):
                if x == 0 or y == 0:
                    surf.set_at((x, y), (38, 26, 56))
                elif (x + y) % 5 == 0:
                    surf.set_at((x, y), (24, 24, 38))
                if x == 15 and y % 4 == 0:
                    surf.set_at((x, y), (70, 25, 110))

    elif kind == "basement_wall":
        surf.fill((14, 12, 24))
        for y in range(16):
            for x in range(16):
                if y in (7, 15):
                    surf.set_at((x, y), (35, 22, 52))
                if y == 14:
                    surf.set_at((x, y), (255, 65, 175))
                if x == 7 and y < 14 and y % 2 == 0:
                    surf.set_at((x, y), (35, 220, 245))

    elif kind == "moon_surface":
        surf.fill((128, 132, 142))
        for y in range(16):
            for x in range(16):
                n = (x * 13 + y * 29) % 17
                if n < 3:
                    surf.set_at((x, y), (102, 106, 116))
                elif n > 13:
                    surf.set_at((x, y), (156, 160, 172))

    else:
        surf.fill((12, 14, 22))
        for y in range(16):
            for x in range(16):
                if (x * 7 + y * 13) % 19 == 0:
                    surf.set_at((x, y), (24, 28, 42))

    scaled = pygame.transform.scale(surf, (16 * scale, 16 * scale))
    SPRITE_CACHE[key] = scaled
    return scaled


def get_prop_sprite(prop_id, phase=0, scale=3):
    key = ("prop", prop_id, phase, scale)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]

    if prop_id == "room_fridge":
        grid = [
            "...##########...",
            "..#1111111111#..",
            "..#1222222221#..",
            "..#1222222221#..",
            "..#1222222221#..",
            "..#1111111111#..",
            "..#1333333331#..",
            "..#1222222221#..",
            "..#1222222221#..",
            "..#1222222221#..",
            "..#1222222221#..",
            "..#1222222221#..",
            "..#1111111111#..",
            "...##########...",
            "....##....##....",
            "................",
        ]
        pal = {
            "#": (32, 38, 52),
            "1": (212, 222, 236),
            "2": (184, 198, 216),
            "3": (95, 235, 130),
        }

    elif prop_id == "room_toilet":
        grid = [
            "................",
            "................",
            "....########....",
            "...#11111111#...",
            "...#12222221#...",
            "...#11111111#...",
            "....########....",
            ".....######.....",
            "...##########...",
            "..#1111111111#..",
            "..#1222222221#..",
            "...#11111111#...",
            "....#111111#....",
            "....#111111#....",
            "...##########...",
            "................",
        ]
        pal = {
            "#": (42, 48, 64),
            "1": (226, 234, 246),
            "2": (125, 195, 245),
        }

    elif prop_id == "money_printer":
        led_col = (95, 235, 130) if phase % 2 == 0 else (235, 60, 75)
        grid = [
            "................",
            "....########....",
            "...#11111111#...",
            "...#12222221#...",
            "...#12233221#...",
            "...#11111111#...",
            "..############..",
            ".#111111111111#.",
            ".#1222222222L1#.",
            ".#111111111111#.",
            "..############..",
            "...#14444441#...",
            "...#14GGGG41#...",
            "...#14444441#...",
            "....########....",
            "................",
        ]
        pal = {
            "#": (26, 30, 42),
            "1": (168, 178, 196),
            "2": (45, 52, 70),
            "3": (235, 240, 248),
            "4": (110, 122, 145),
            "G": (95, 235, 130),
            "L": led_col,
        }

    elif prop_id == "window":
        grid = [
            ".##############.",
            "#1111111#111111#",
            "#1222221#122222#",
            "#1222221#122222#",
            "#1222221#122222#",
            "#1222221#122222#",
            "#1222221#122222#",
            "################",
            "#1222221#122222#",
            "#1222221#122222#",
            "#1222221#122222#",
            "#1222221#122222#",
            "#1222221#122222#",
            "#1111111#111111#",
            ".##############.",
            "................",
        ]
        pal = {"#": (95, 82, 68), "1": (135, 118, 98), "2": (182, 200, 218)}

    elif prop_id == "room_pc":
        grid = [
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            ".########.#####.",
            ".#111111#.#111#.",
            ".#122221#.#132#.",
            ".#123321#.#111#.",
            ".#122221#.#122#.",
            ".#111111#.#111#.",
            "...####...#111#.",
            ".########.#####.",
        ]
        pal = {
            "#": (28, 32, 42),
            "1": (195, 200, 208),
            "2": (48, 128, 185),
            "3": (130, 225, 250),
        }

    elif prop_id == "room_printer_pizza":
        nozzle_col = (255, 195, 65) if phase % 2 == 0 else (45, 235, 255)
        grid = [
            "....########....",
            "...#11111111#...",
            "...#12222221#...",
            "...#1222NN21#...",
            "...#12222221#...",
            "...#12233321#...",
            "...#11111111#...",
            "....########....",
            ".##############.",
            "#PPPPPPPPPPPPPP#",
            "#P11111R111111P#",
            ".##############.",
            "#PPPPPPPPPPPPPP#",
            "#P11111R111111P#",
            ".##############.",
            "................",
        ]
        pal = {
            "#": (32, 28, 26),
            "1": (75, 82, 98),
            "2": (20, 24, 34),
            "3": (95, 235, 130),
            "N": nozzle_col,
            "P": (215, 168, 112),
            "R": (210, 55, 55),
        }

    elif prop_id == "basement_pc":
        c_glow = (45, 235, 255) if phase % 2 == 0 else (255, 75, 185)
        grid = [
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            ".########.#####.",
            ".#111111#.#1CC#.",
            ".#1CCCC1#.#111#.",
            ".#1C22C1#.#1PP#.",
            ".#1CCCC1#.#111#.",
            ".#111111#.#1CC#.",
            "...####...#1PP#.",
            ".########.#####.",
        ]
        pal = {
            "#": (16, 14, 28),
            "1": (42, 46, 68),
            "2": (20, 22, 36),
            "C": c_glow,
            "P": (255, 75, 185),
        }

    elif prop_id == "basement_printer":
        c_glow = (255, 75, 185) if phase % 2 == 0 else (45, 235, 255)
        grid = [
            "................",
            "...##########...",
            "..#1111111111#..",
            "..#1222222221#..",
            "..#1222CC221#..",
            "..#1222222221#..",
            "..#1223333221#..",
            "..#1111111111#..",
            "..#1PPPPPPPP1#..",
            "..#1111111111#..",
            "...##########...",
            "....#11....11#..",
            "................",
            "................",
            "................",
            "................",
        ]
        pal = {
            "#": (16, 14, 28),
            "1": (44, 46, 72),
            "2": (18, 20, 32),
            "3": (45, 235, 255),
            "C": c_glow,
            "P": (255, 75, 185),
        }

    elif prop_id == "basement_rack":
        led = (45, 235, 255) if phase % 2 == 0 else (255, 75, 185)
        grid = [
            "..############..",
            "..#1111111111#..",
            "..#12222222L1#..",
            "..#1111111111#..",
            "..#12222222L1#..",
            "..#1111111111#..",
            "..#12222222L1#..",
            "..#1111111111#..",
            "..#12222222L1#..",
            "..#1111111111#..",
            "..#12222222L1#..",
            "..#1111111111#..",
            "..#12222222L1#..",
            "..#1111111111#..",
            "..############..",
            "................",
        ]
        pal = {"#": (14, 12, 24), "1": (36, 32, 58), "2": (20, 18, 34), "L": led}

    elif prop_id == "moon_pc":
        grid = [
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            "................",
            ".########.#####.",
            ".#111111#.#123#.",
            ".#122221#.#111#.",
            ".#123321#.#133#.",
            ".#122221#.#111#.",
            ".#111111#.#123#.",
            "...####...#111#.",
            ".########.#####.",
        ]
        pal = {"#": (24, 28, 38), "1": (165, 175, 195), "2": (30, 75, 130), "3": (95, 235, 130)}

    elif prop_id == "moon_printer_rock":
        nozzle_col = (45, 235, 255) if phase % 2 == 0 else (255, 195, 65)
        grid = [
            "....########....",
            "...#11111111#...",
            "...#12222221#...",
            "...#1222NN21#...",
            "...#12222221#...",
            "...#12233321#...",
            "...#11111111#...",
            "....########....",
            "...##########...",
            "..#RRRRRRRRRR#..",
            ".#RR11222211RR#.",
            ".#R1223333221R#.",
            "..#RR1122221RR#.",
            "...##########...",
            "................",
            "................",
        ]
        pal = {
            "#": (68, 72, 82),
            "1": (155, 165, 185),
            "2": (24, 28, 40),
            "3": (45, 235, 255),
            "N": nozzle_col,
            "R": (122, 126, 138),
        }

    elif prop_id == "moon_solar":
        grid = [
            "................",
            "................",
            "................",
            "................",
            ".##############.",
            "#12211221122112#",
            "#12211221122112#",
            "#11111111111111#",
            "#12211221122112#",
            "#12211221122112#",
            ".##############.",
            ".......##.......",
            ".......##.......",
            ".....######.....",
            "................",
            "................",
        ]
        pal = {"#": (24, 30, 44), "1": (165, 175, 190), "2": (48, 120, 215)}

    elif prop_id == "neon_sign":
        c1 = (45, 235, 255) if phase % 2 == 0 else (255, 75, 185)
        grid = [
            "################",
            "#PPPPPPPPPPPPPP#",
            "#P111111111111P#",
            "#P122222222222P#",
            "#P12C.C.MM.OO2P#",
            "#P12C.C.M.M.O2P#",
            "#P12CCC.M.M.O2P#",
            "#P12C...M.M.O2P#",
            "#P12CCC.M.M.OO2P#",
            "#P122222222222P#",
            "#P111111111111P#",
            "#PPPPPPPPPPPPPP#",
            "################",
            "................",
            "................",
            "................",
        ]
        pal = {
            "#": (15, 12, 26),
            "P": (255, 75, 185),
            "1": (26, 18, 44),
            "2": (18, 14, 34),
            "C": c1,
            "M": (255, 75, 185),
            "O": (95, 235, 130),
        }

    elif prop_id == "earth":
        grid = [
            ".....######.....",
            "...##111111##...",
            "..#11112211111#.",
            ".#1112222111111#.",
            ".#1112211111221#.",
            "#111111111112211#",
            "#111111112221111#",
            "#111122211221111#",
            "#111222111111111#",
            "#111111111111111#",
            ".#1111111111221#.",
            ".#1111111111111#.",
            "..#11111111111#.",
            "...##111111##...",
            ".....######.....",
            "................",
        ]
        pal = {"#": (20, 45, 95), "1": (45, 130, 235), "2": (85, 195, 115)}

    elif prop_id == "crater":
        grid = [
            "................",
            "................",
            "................",
            "....########....",
            "..##11111111##..",
            ".#111222222111#.",
            ".#112233332211#.",
            ".#112233332211#.",
            ".#111222222111#.",
            "..##11111111##..",
            "....########....",
            "................",
            "................",
            "................",
            "................",
            "................",
        ]
        pal = {"#": (82, 86, 98), "1": (106, 110, 122), "2": (92, 96, 108), "3": (76, 80, 92)}

    elif prop_id == "chair_pc":
        scr_col = (45, 235, 255) if phase % 2 == 0 else (95, 235, 130)
        grid = [
            "....########....",
            "...#11111111#...",
            "...#12222221#...",
            "...#12SSSS21#...",
            "...#12222221#...",
            "...#11111111#...",
            ".....######.....",
            "...##########...",
            "..#3333333333#..",
            "..#3333333333#..",
            "..#3333333333#..",
            "...##########...",
            "......#33#......",
            "....########....",
            "..#33..##..33#..",
            "................",
        ]
        pal = {
            "#": (24, 28, 38),
            "1": (75, 85, 112),
            "2": (18, 22, 34),
            "S": scr_col,
            "3": (48, 54, 72),
        }

    elif prop_id == "meteor":
        grid = [
            "....########....",
            "..##11111111##..",
            ".#112211112211#.",
            ".#122221112221#.",
            "#11223322222211#",
            "#11123332211111#",
            "#11112222112211#",
            "#11221111112211#",
            "#11222111222211#",
            ".#112222222111#.",
            ".#111122221111#.",
            "..##11111111##..",
            "....########....",
            "................",
            "................",
            "................",
        ]
        pal = {"#": (38, 32, 30), "1": (118, 96, 82), "2": (88, 70, 60), "3": (62, 48, 42)}

    elif prop_id == "comet":
        grid = [
            "..........####..",
            ".........#1122#.",
            "........#12233#.",
            ".......#1233TT#.",
            "......#123TTTT#.",
            ".....#123TTTT#..",
            "....#123TTTT#...",
            "...#123TTT#.....",
            "..#123TT#.......",
            ".#123T#.........",
            "#12T#...........",
            "#T#.............",
            "................",
            "................",
            "................",
            "................",
        ]
        pal = {"#": (40, 80, 120), "1": (140, 235, 255), "2": (90, 185, 255), "3": (55, 130, 225), "T": (190, 245, 255)}

    else:
        grid = [
            "................",
            "...######.......",
            "..#111111#......",
            "..#122221#..####",
            "..#111111#.#111#",
            "...######..#121#",
            "......#11..#111#",
            ".....#11111111#.",
            "......#11..#111#",
            ".....#11#...####",
            "....#11#........",
            "...#11#.........",
            "................",
            "................",
            "................",
            "................",
        ]
        pal = {"#": (30, 34, 46), "1": (155, 165, 185), "2": (235, 95, 95)}

    surf = make_sprite_from_grid(grid, pal, scale=scale)
    SPRITE_CACHE[key] = surf
    return surf


def get_ship_sprite(scale=3):
    key = ("ship", scale)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]

    grid = [
        ".......##.......",
        "......#11#......",
        ".....#1221#.....",
        "....#123321#....",
        "....#123321#....",
        "...#11222211#...",
        "..#1111111111#..",
        ".#411111111114#.",
        "#44111111111144#",
        "#41111111111114#",
        ".#111111111111#.",
        "..###111111###..",
        ".....#FF..FF#...",
        ".....#FF..FF#...",
        "......#F..F#....",
        "................",
    ]
    pal = {
        "#": (20, 24, 38),
        "1": (215, 225, 240),
        "2": (45, 235, 255),
        "3": (155, 245, 255),
        "4": (255, 75, 185),
        "F": (255, 185, 55),
    }
    surf = make_sprite_from_grid(grid, pal, scale=scale)
    SPRITE_CACHE[key] = surf
    return surf


def get_character_sprite(variant="player", frame=0, scale=3, gender=None):
    resolved_gender = gender if gender in ("male", "female") else "male"
    key = ("char", variant, frame % 2, scale, resolved_gender)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]

    step_f = frame % 2 == 1

    if resolved_gender == "female":
        if not step_f:
            grid = [
                "...##########...",
                "..#HHHHHHHHHH#..",
                ".#HH11111111HH#.",
                ".#H1111111111H#.",
                ".#HHSSSS1SSSSHH#",
                ".#HHSESSSSSEESHH#",
                ".#HHSSSSSSSSSSHH#",
                "..#HHSSSSSSSSHH.",
                "...##########...",
                "...##########...",
                "..#1111CC11111#.",
                "...#111111111#..",
                "....#BBBBBBB#...",
                "....#BB...BB#...",
                "....#FF...FF#...",
                "....###...###...",
            ]
        else:
            grid = [
                "...##########...",
                "..#HHHHHHHHHH#..",
                ".#HH11111111HH#.",
                ".#H1111111111H#.",
                ".#HHSSSS1SSSSHH#",
                ".#HHSESSSSSEESHH#",
                ".#HHSSSSSSSSSSHH#",
                "..#HHSSSSSSSSHH.",
                "...##########...",
                "...##########...",
                "..#1111CC11111#.",
                "...#111111111#..",
                "....#BBBBBBB#...",
                "...#BB.....BB#..",
                "...#FF.....FF#..",
                "...###.....###..",
            ]
        pal = {
            "#": (15, 16, 22),
            "H": (122, 66, 94),
            "1": (88, 44, 68),
            "S": (246, 212, 192),
            "E": (28, 22, 32),
            "C": (255, 95, 185),
            "G": (36, 28, 42),
            "B": (42, 46, 68),
            "F": (225, 220, 232),
        }
    else:
        if not step_f:
            grid = [
                "...###########..",
                "..#HHH11111HHH#.",
                ".#HH111111111HH#.",
                ".#H11111111111H#.",
                ".#HSSSS11SSSSSH#.",
                "..#SSEESSSSEESS#.",
                "..#SSSSSSSSSSSS#.",
                "...#HSSSSSSSSSH#.",
                "....###########.",
                "..###############",
                ".#1111CC11CC1111#",
                ".#G111111111111G#",
                "....#BBBBBBBB#..",
                "....#BB....BB#..",
                "....#FF....FF#..",
                "....###....###..",
            ]
        else:
            grid = [
                "...###########..",
                "..#HHH11111HHH#.",
                ".#HH111111111HH#.",
                ".#H11111111111H#.",
                ".#HSSSS11SSSSSH#.",
                "..#SSEESSSSEESS#.",
                "..#SSSSSSSSSSSS#.",
                "...#HSSSSSSSSSH#.",
                "....###########.",
                "..###############",
                ".#1111CC11CC1111#",
                ".#G111111111111G#",
                "....#BBBBBBBB#..",
                "...#BB......BB#.",
                "...#FF......FF#.",
                "...###......###.",
            ]

        if variant == "npc":
            pal = {
                "#": (15, 16, 22),
                "H": (48, 86, 128),
                "1": (34, 60, 92),
                "S": (238, 202, 178),
                "E": (24, 24, 34),
                "C": (45, 205, 235),
                "G": (26, 30, 42),
                "B": (32, 36, 52),
                "F": (215, 220, 230),
            }
        elif variant == "guest_maks":
            pal = {
                "#": (15, 16, 22),
                "H": (36, 42, 58),
                "1": (24, 28, 40),
                "S": (242, 206, 184),
                "E": (24, 24, 34),
                "C": (45, 235, 255),
                "G": (24, 36, 56),
                "B": (28, 34, 48),
                "F": (215, 225, 238),
            }
        elif variant == "guest_anton":
            pal = {
                "#": (15, 16, 22),
                "H": (198, 92, 38),
                "1": (146, 62, 24),
                "S": (246, 210, 186),
                "E": (24, 28, 24),
                "C": (95, 235, 130),
                "G": (26, 54, 36),
                "B": (36, 44, 38),
                "F": (220, 224, 216),
            }
        elif variant in ("guest_vasya", "guest"):
            pal = {
                "#": (15, 16, 22),
                "H": (216, 194, 92),
                "1": (162, 142, 62),
                "S": (240, 204, 180),
                "E": (28, 22, 36),
                "C": (168, 92, 245),
                "G": (48, 28, 68),
                "B": (38, 30, 52),
                "F": (222, 218, 235),
            }
        else:
            pal = {
                "#": (15, 16, 22),
                "H": (96, 74, 56),
                "1": (66, 50, 38),
                "S": (242, 206, 184),
                "E": (28, 24, 26),
                "C": (42, 46, 58),
                "G": (24, 26, 34),
                "B": (22, 24, 32),
                "F": (210, 215, 225),
            }

    surf = make_sprite_from_grid(grid, pal, scale=scale)
    SPRITE_CACHE[key] = surf
    return surf


def get_guest_sprite_key(guest_key):
    mapping = {
        "maks": "guest_maks",
        "anton": "guest_anton",
        "vasya": "guest_vasya",
        "Макс": "guest_maks",
        "Антон": "guest_anton",
        "Вася": "guest_vasya",
        "Maks": "guest_maks",
        "Anton": "guest_anton",
        "Vasya": "guest_vasya",
    }
    return mapping.get(guest_key, "guest_maks")


def get_player_sprite(frame=0, scale=3, player_name="Lymo"):
    g = "female" if is_female_player_name(player_name) else "male"
    return get_character_sprite("player", frame=frame, scale=scale, gender=g)


def get_gadget_sprite(gadget_id, scale=3):
    key = ("gadget", gadget_id, scale)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]

    if gadget_id == "phone":
        grid = [
            "....##########..",
            "...#1111111111#.",
            "...#1222222221#.",
            "...#1233333321#.",
            "...#1233333321#.",
            "...#1233333321#.",
            "...#1233333321#.",
            "...#1233333321#.",
            "...#1233333321#.",
            "...#1233333321#.",
            "...#1233333321#.",
            "...#1222222221#.",
            "...#1111OO1111#.",
            "...#1111111111#.",
            "....##########..",
            "................",
        ]
        pal = {"#": (25, 28, 38), "1": (65, 75, 105), "2": (40, 175, 235), "3": (110, 230, 255), "O": (210, 220, 240)}
    elif gadget_id == "tablet":
        grid = [
            ".##############.",
            "#11111111111111#",
            "#12222222222221#",
            "#12333333333321#",
            "#12333333333321#",
            "#12333333333321#",
            "#12333333333321#",
            "#12333333333321#",
            "#12333333333321#",
            "#12333333333321#",
            "#12333333333321#",
            "#12222222222221#",
            "#1111111OO11111#",
            "#11111111111111#",
            ".##############.",
            "................",
        ]
        pal = {"#": (22, 25, 35), "1": (85, 70, 130), "2": (135, 85, 245), "3": (205, 165, 255), "O": (230, 235, 245)}
    elif gadget_id == "console":
        grid = [
            "................",
            "..####....####..",
            ".#1111####1111#.",
            "#11C11111111P11#",
            "#1CCC11222211P1#",
            "#11C1112LL21111#",
            "#11111111111111#",
            ".#11111..11111#.",
            "..###......###..",
            "................",
            "....########....",
            "...#12222221#...",
            "...#12LLLL21#...",
            "...#11111111#...",
            "....########....",
            "................",
        ]
        pal = {"#": (15, 15, 25), "1": (45, 42, 72), "2": (25, 220, 245), "C": (45, 235, 255), "P": (255, 75, 185), "L": (245, 245, 255)}
    elif gadget_id == "laptop":
        grid = [
            "..############..",
            "..#1111111111#..",
            "..#1222222222#..",
            "..#1233333332#..",
            "..#1233333332#..",
            "..#1233333332#..",
            "..#1233333332#..",
            "..#1222222222#..",
            "..#1111111111#..",
            ".##############.",
            "#11111111111111#",
            "#1KKKKKK11KKKK1#",
            "#1111111TTTT111#",
            ".##############.",
            "................",
            "................",
        ]
        pal = {"#": (20, 22, 34), "1": (55, 65, 95), "2": (255, 70, 180), "3": (255, 165, 225), "K": (30, 32, 48), "T": (90, 235, 255)}
    elif gadget_id == "pc":
        grid = [
            ".#########..###.",
            ".#1111111#.#121#.",
            ".#1222221#.#111#.",
            ".#1233321#.#1OO1#.",
            ".#1222221#.#111#.",
            ".#1111111#.#111#.",
            "..###11###.#121#.",
            "....#11#...#111#.",
            "..#######..#111#.",
            "...........#121#.",
            "###########.###.",
            "#11111111111111#",
            "#1KKKKKKKKKKKK1#",
            "#11111111111111#",
            ".##############.",
            "................",
        ]
        pal = {"#": (20, 24, 34), "1": (75, 90, 120), "2": (70, 190, 255), "3": (175, 235, 255), "O": (95, 235, 130), "K": (35, 40, 55)}
    else:
        grid = [
            "################",
            "#11111111111111#",
            "#12222222222222#",
            "#12333333333332#",
            "#12333333333332#",
            "#12333333333332#",
            "#12333333333332#",
            "#12333333333332#",
            "#12333333333332#",
            "#12222222222222#",
            "#11111111111111#",
            "################",
            "......#11#......",
            ".....#1111#.....",
            "...#########....",
            "................",
        ]
        pal = {"#": (18, 20, 28), "1": (65, 75, 100), "2": (95, 135, 255), "3": (195, 220, 255)}

    surf = make_sprite_from_grid(grid, pal, scale=scale)
    SPRITE_CACHE[key] = surf
    return surf


def get_stand_sprite(occupied=False, scale=3):
    key = ("stand", occupied, scale)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]

    grid = [
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "....########....",
        "...#11111111#...",
        "...#12222221#...",
        "....########....",
        "......#11#......",
        ".....#1111#.....",
        "...#########....",
        "..#111111111#...",
        "...#########....",
    ]
    pal = {
        "#": (25, 28, 38),
        "1": (95, 108, 138) if not occupied else (65, 195, 235),
        "2": (45, 52, 70) if not occupied else (95, 235, 130),
    }
    surf = make_sprite_from_grid(grid, pal, scale=scale)
    SPRITE_CACHE[key] = surf
    return surf

GADGETS = {
    "phone": {
        "name": "Lymo Phone",
        "short": "Phone",
        "loc": "room",
        "part_name": "ESP32",
        "part_cost": 40,
        "repair_cost": 8,
        "code_time": 45.0,
        "print_time": 22.0,
        "income": 1.1,
        "guest_reward": 25.0,
        "code_sound": "work_phone_code",
        "print_sound": "work_phone_print",
        "code_lines": [
            "import esp32, lymo_os",
            "esp32.init_wifi(2.4)",
            "lymo_os.boot_ui('120Hz')",
            "return 'LYMO_PHONE_OK'",
        ],
    },
    "tablet": {
        "name": "Lymo Tablet",
        "short": "Tablet",
        "loc": "room",
        "part_name": "Lymo SoC + Glass",
        "part_cost": 180,
        "repair_cost": 25,
        "code_time": 180.0,
        "print_time": 45.0,
        "income": 5.5,
        "guest_reward": 40.0,
        "code_sound": "work_tablet_code",
        "print_sound": "work_tablet_print",
        "code_lines": [
            "kernel.load_stylus_grid()",
            "gpu.alloc_vram(512)",
            "lymo_pad.sync_pen_1ms()",
            "return 'LYMO_TAB_READY'",
        ],
    },
    "console": {
        "name": "Lymo Console",
        "short": "Console",
        "loc": "basement",
        "part_name": "Neon APU + JoyChip",
        "part_cost": 650,
        "repair_cost": 65,
        "code_time": 95.0,
        "print_time": 35.0,
        "income": 25.0,
        "guest_reward": 70.0,
        "code_sound": "work_console_code",
        "print_sound": "work_console_print",
        "code_lines": [
            "pad.set_sticks('SYMMETRIC')",
            "render.enable_neon_bloom()",
            "cartridge.mount('LYMO_64')",
            "return 'CONSOLE_BOOT_60FPS'",
        ],
    },
    "laptop": {
        "name": "Lymo Laptop",
        "short": "Laptop",
        "loc": "basement",
        "part_name": "OctaCore + OLED",
        "part_cost": 1650,
        "repair_cost": 140,
        "code_time": 140.0,
        "print_time": 45.0,
        "income": 90.0,
        "guest_reward": 130.0,
        "code_sound": "work_laptop_code",
        "print_sound": "work_laptop_print",
        "code_lines": [
            "acpi.tune_low_power()",
            "display.set_refresh(144)",
            "lymo_shell.start_compositor()",
            "return 'LAPTOP_ONLINE'",
        ],
    },
    "pc": {
        "name": "Lymo PC",
        "short": "PC",
        "loc": "moon",
        "part_name": "Lunar Core + RayGPU",
        "part_cost": 4200,
        "repair_cost": 420,
        "code_time": 180.0,
        "print_time": 70.0,
        "income": 250.0,
        "guest_reward": 260.0,
        "code_sound": "work_pc_code",
        "print_sound": "work_pc_print",
        "code_lines": [
            "cuda_moon.init_tensor_core()",
            "net.beam_earth_relay()",
            "lymo_rig.unlock_overclock()",
            "return 'MOON_PC_ACTIVE'",
        ],
    },
    "tv": {
        "name": "Lymo TV",
        "short": "TV",
        "loc": "moon",
        "part_name": "8K MicroLED + Matrix",
        "part_cost": 11000,
        "repair_cost": 750,
        "code_time": 240.0,
        "print_time": 90.0,
        "income": 600.0,
        "guest_reward": 600.0,
        "code_sound": "work_tv_code",
        "print_sound": "work_tv_print",
        "code_lines": [
            "panel.calibrate_hdr1000()",
            "audio.spatial_lunar_sync()",
            "stream.connect_lymo_cloud()",
            "return 'LYMO_TV_8K_LIVE'",
        ],
    },
}

LOCATIONS = [
    {"id": "room", "name": "Дом", "stands": 4, "unlock_cost": 0, "equip_repair": 25},
    {"id": "basement", "name": "Подвал", "stands": 8, "unlock_cost": 1100, "equip_repair": 130},
    {"id": "moon", "name": "Луна", "stands": 15, "unlock_cost": 13500, "equip_repair": 650},
]

GUEST_KEYS = ["maks", "anton", "vasya"]
GUEST_CHOICES = ["Макс", "Антон", "Вася"]
START_NAME_CHOICES = ["Мика", "Женя", "Наташа", "Катя", "Lymo"]


def normalize_guest_key(val):
    mapping = {
        "maks": "maks",
        "anton": "anton",
        "vasya": "vasya",
        "Макс": "maks",
        "Антон": "anton",
        "Вася": "vasya",
        "Maks": "maks",
        "Anton": "anton",
        "Vasya": "vasya",
    }
    return mapping.get(val)


def get_gadgets_for_location(loc_id):
    return [g_id for g_id, g in GADGETS.items() if g["loc"] == loc_id]

class TransitionAnim:
    def __init__(self):
        self.active = False
        self.elapsed = 0.0
        self.duration = 0.36
        self.midpoint_fired = False
        self.on_midpoint = None
        self.color = C_NEON_CYAN
        self.label = ""

    def trigger(self, on_midpoint=None, color=C_NEON_CYAN, label="", duration=0.36):
        self.active = True
        self.elapsed = 0.0
        self.duration = max(0.14, duration)
        self.midpoint_fired = False
        self.on_midpoint = on_midpoint
        self.color = color
        self.label = label
        play_sfx("transition")

    def get_alpha(self):
        if not self.active:
            return 0
        p = min(1.0, self.elapsed / max(0.01, self.duration))
        if p < 0.5:
            return int((p / 0.5) * 235)
        return int(((1.0 - p) / 0.5) * 235)

    def update(self, dt):
        if not self.active:
            return
        self.elapsed += max(0.0, dt)
        if not self.midpoint_fired and self.elapsed >= self.duration * 0.5:
            self.midpoint_fired = True
            cb = self.on_midpoint
            self.on_midpoint = None
            if callable(cb):
                cb()
        if self.elapsed >= self.duration:
            self.active = False
            self.elapsed = 0.0
            self.label = ""
            self.on_midpoint = None


class SpaceMinigame:
    def __init__(self):
        self.active = False
        self.game_over = False
        self.completed_100 = False
        self.wave = 1
        self.max_waves = 100
        self.wave_timer = 0.0
        self.wave_duration = 5.0
        self.spawn_timer = 0.0

        self.ship_x = 0.5
        self.ship_y = 0.78
        self.last_pointer = None
        self.hazards = []
        self.hits = 0

    def reset_for_run(self):
        self.game_over = False
        self.completed_100 = False
        self.wave = 1
        self.wave_timer = 0.0
        self.spawn_timer = 0.0
        self.ship_x = 0.5
        self.ship_y = 0.78
        self.last_pointer = None
        self.hazards = []
        self.hits = 0

    def start_or_resume(self):
        self.game_over = False
        self.spawn_timer = 0.0
        self.last_pointer = None
        self.hazards = []
        self.hits = 0
        self.ship_x = max(0.08, min(0.92, float(self.ship_x)))
        self.ship_y = max(0.14, min(0.90, float(self.ship_y)))
        self.wave = max(1, min(self.max_waves, int(self.wave)))
        self.wave_timer = max(0.0, min(self.wave_duration, float(self.wave_timer)))
        self.active = True

    def apply_drag(self, dx_px, dy_px, w, h):
        if not self.active or self.game_over:
            return
        self.ship_x = max(0.08, min(0.92, self.ship_x + dx_px / max(1, w)))
        self.ship_y = max(0.14, min(0.90, self.ship_y + dy_px / max(1, h)))

    def update(self, dt, on_wave_100_done, on_game_over=None):
        if not self.active or self.game_over:
            return

        diff = (self.wave - 1) / float(max(1, self.max_waves - 1))
        spawn_interval = max(0.075, 0.52 - diff * 0.42)
        fall_speed = 0.36 + diff * 0.96

        self.spawn_timer += dt
        if self.spawn_timer >= spawn_interval:
            self.spawn_timer = 0.0
            kind = random.choice(["junk", "meteor", "comet"])
            hx = random.uniform(0.06, 0.94)
            drift = random.uniform(-0.26, 0.26) * (0.65 + diff * 0.8)
            speed_mul = 1.38 if kind == "comet" else (1.05 if kind == "meteor" else 1.18)
            self.hazards.append(
                {
                    "x": hx,
                    "y": 0.07,
                    "vx": drift,
                    "vy": fall_speed * speed_mul,
                    "kind": kind,
                    "r": 0.055 if kind == "meteor" else 0.046,
                }
            )

        remaining = []
        ship_r = 0.050
        for hz in self.hazards:
            hz["x"] += hz["vx"] * dt
            hz["y"] += hz["vy"] * dt
            if hz["x"] < 0.04 or hz["x"] > 0.96:
                hz["vx"] *= -1.0

            if hz["y"] > 1.04:
                continue

            dist = math.hypot(hz["x"] - self.ship_x, hz["y"] - self.ship_y)
            if dist < (hz["r"] + ship_r):
                self.hits = 1
                self.game_over = True
                self.active = False
                self.hazards = []
                self.last_pointer = None
                play_sfx("ui_warn")
                if callable(on_game_over):
                    on_game_over()
                return

            remaining.append(hz)

        self.hazards = remaining

        self.wave_timer += dt
        if self.wave_timer >= self.wave_duration:
            self.wave_timer = 0.0
            if self.wave < self.max_waves:
                self.wave += 1
            else:
                self.completed_100 = True
                self.active = False
                if callable(on_wave_100_done):
                    on_wave_100_done()


class IntroCutscene:
    def __init__(self):
        self.active = False
        self.elapsed = 0.0
        self.duration = 1.90
        self.sit_progress = 0.0

    def start(self):
        self.active = True
        self.elapsed = 0.0
        self.sit_progress = 0.0

    def get_fade_alpha(self):
        t = self.elapsed
        if t < 0.18:
            return int(min(255, (t / 0.18) * 255))
        elif t < 0.75:
            p = (t - 0.18) / (0.75 - 0.18)
            return int(max(0, 255 * (1.0 - p)))
        elif t < 1.35:
            return 0
        else:
            p = min(1.0, (t - 1.35) / max(0.01, self.duration - 1.35))
            return int(255 * p)

    def update(self, dt, on_done):
        if not self.active:
            return
        self.elapsed += dt
        if self.elapsed >= 0.18:
            self.sit_progress = min(1.0, (self.elapsed - 0.18) / 0.90)
        if self.elapsed >= self.duration:
            self.active = False
            if callable(on_done):
                on_done()


TUTORIAL_STEPS = 6


def gadget_short(lang, g_id):
    key = f"short_{g_id}"
    v = TRANSLATIONS.get(lang, {}).get(key) or TRANSLATIONS["ru"].get(key)
    return v or GADGETS[g_id]["short"]


class HospitalScene:
    """Сценка: слишком долго без еды -> скорая -> больница -> счёт."""
    DURATION = 10.0
    SWITCH_T = 3.5
    CHARGE_T = 5.6

    def __init__(self):
        self.active = False
        self.elapsed = 0.0
        self.charged = False
        self.paid = 0
        self.name = "Lymo"
        self.siren_t = 0.0
        self.beep_t = 0.0

    def start(self, name):
        self.active = True
        self.elapsed = 0.0
        self.charged = False
        self.paid = 0
        self.name = name
        self.siren_t = 0.0
        self.beep_t = 0.0

    def fade_alpha(self):
        t = self.elapsed
        if t < 0.4:
            return int(255 * (1.0 - t / 0.4))
        if 3.0 <= t < self.SWITCH_T:
            return int(255 * (t - 3.0) / 0.5)
        if self.SWITCH_T <= t < 4.0:
            return int(255 * (1.0 - (t - self.SWITCH_T) / 0.5))
        if t >= self.DURATION - 0.8:
            return int(255 * min(1.0, (t - (self.DURATION - 0.8)) / 0.8))
        return 0

    def in_ward(self):
        return self.elapsed >= self.SWITCH_T

    def update(self, dt, state):
        if not self.active:
            return
        self.elapsed += dt
        if self.elapsed < 3.2:
            self.siren_t -= dt
            if self.siren_t <= 0.0:
                play_sfx("siren")
                self.siren_t = 1.2
        elif 4.2 < self.elapsed < self.DURATION - 1.0:
            self.beep_t -= dt
            if self.beep_t <= 0.0:
                play_sfx("beep")
                self.beep_t = 0.9
        if not self.charged and self.elapsed >= self.CHARGE_T:
            self.charged = True
            self.paid = int(min(HOSPITAL_FEE, max(0.0, state.money)))
            state.money = max(0.0, state.money - self.paid)
            play_sfx("ui_warn")
        if self.elapsed >= self.DURATION:
            self.active = False
            state.finish_hospital()


class StartSplash:
    """Заставка «Начало...» при входе в новую игру."""
    DURATION = 5.4

    def __init__(self):
        self.active = False
        self.elapsed = 0.0

    def start(self):
        self.active = True
        self.elapsed = 0.0
        play_sfx("splash")

    def skip(self):
        if self.active and 0.9 < self.elapsed < self.DURATION - 0.6:
            self.elapsed = self.DURATION - 0.6

    def fade_alpha(self):
        t = self.elapsed
        if t < 0.6:
            return int(255 * (1.0 - t / 0.6))
        if t > self.DURATION - 0.6:
            return int(255 * min(1.0, (t - (self.DURATION - 0.6)) / 0.6))
        return 0

    def update(self, dt, on_done):
        if not self.active:
            return
        self.elapsed += dt
        if self.elapsed >= self.DURATION:
            self.active = False
            if callable(on_done):
                on_done()


class LoadingScreen:
    """Загрузочный экран с логотипом Lymo. Реально прогревает кэши и запускает синтез музыки."""
    MIN_TIME = 2.8

    def __init__(self):
        self.elapsed = 0.0
        self.done_tasks = 0
        self.finished = False
        self.tip_idx = random.randint(1, 4)
        self.tasks = [
            MUSIC.start_build,
            self._warm_tiles,
            self._warm_characters,
            self._warm_gadgets,
            self._warm_props,
            self._warm_sfx_a,
            self._warm_sfx_b,
        ]

    @staticmethod
    def _warm_tiles():
        for kind in ("void_space", "room_wall", "room_floor", "basement_wall", "basement_floor", "moon_surface"):
            get_tile_texture(kind, scale=3)

    @staticmethod
    def _warm_characters():
        for fr in range(4):
            get_character_sprite("player", frame=fr, scale=3, gender="male")
            get_character_sprite("player", frame=fr, scale=3, gender="female")
            get_character_sprite("npc", frame=fr, scale=3, gender="male")
            for gk in GUEST_KEYS:
                get_character_sprite(get_guest_sprite_key(gk), frame=fr, scale=3, gender="male")

    @staticmethod
    def _warm_gadgets():
        for g_id in GADGETS:
            get_gadget_sprite(g_id, scale=3)
        get_stand_sprite(occupied=False, scale=3)
        get_stand_sprite(occupied=True, scale=3)

    @staticmethod
    def _warm_props():
        for pid in ("room_fridge", "room_toilet", "money_printer", "room_pc", "room_printer_pizza", "window",
                    "neon_sign", "basement_rack", "basement_pc", "basement_printer", "moon_pc",
                    "moon_printer_rock", "earth", "moon_solar", "crater", "chair_pc", "junk", "meteor", "comet"):
            for ph in (0, 1):
                get_prop_sprite(pid, phase=ph, scale=3)

    @staticmethod
    def _warm_sfx_a():
        for key in list(SFX_SPECS.keys())[:12]:
            get_sound(key)

    @staticmethod
    def _warm_sfx_b():
        for key in list(SFX_SPECS.keys())[12:]:
            get_sound(key)

    def progress(self):
        frac = self.done_tasks / float(len(self.tasks))
        return max(0.0, min(1.0, min(frac, self.elapsed / self.MIN_TIME)))

    def update(self, dt):
        self.elapsed += dt
        if self.done_tasks < len(self.tasks):
            try:
                self.tasks[self.done_tasks]()
            except Exception:
                pass
            self.done_tasks += 1
        if self.done_tasks >= len(self.tasks) and self.elapsed >= self.MIN_TIME:
            self.finished = True

class GameState:
    FOOD_COST = 18
    PRINTER_CLICK_GAIN = 0.1

    def __init__(self):
        global SOUND_ENABLED
        self.autosave_timer = 0.0
        self.work_sound_timer = 0.0
        self.need_warn_timer = 0.0
        self.starving_warn_timer = 0.0
        self.utility_timer = 0.0
        self.utility_penalty_timer = 0.0
        self.breakdown_check_timer = 0.0
        self.hunger = 100.0
        self.bladder = 0.0
        self.transition = TransitionAnim()
        self.language = "ru"
        self.name_chosen = False
        self.player_name = "Lymo"
        self.active_guest = None
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = False
        self.guest_cooldown = 0.0
        self.guest_payout_timer = 0.0
        self.guest_x_norm = 0.32
        self.guest_y_norm = 0.68
        self.guest_target_norm = None
        self.guest_inspect_timer = 0.0
        self.guest_walk_anim = 0.0
        self.guest_facing_left = False
        self.guest_inspecting_gadget = None
        self.guest_bubble_text = ""
        self.guest_bubble_timer = 0.0
        self.guest_leaving_empty = False
        self.stand_broken = {}
        self.equip_broken = {}
        # --- настройки/рекорд (хранятся отдельно от сохранения)
        self.sound_enabled = bool(MIXER_READY)
        self.music_volume = 0.35
        self.sfx_volume = 0.7
        self.best_money = 0.0
        self.meta_loaded = False
        self.paused = False
        self.team_menu_open = False
        self.reset_all(keep_rebirths=False, delete_save=False, keep_language=False)
        self.meta_loaded = self.load_settings()
        if not self.load_save():
            self.name_chosen = False
            self.save_game()
        SOUND_ENABLED = bool(self.sound_enabled and MIXER_READY)
        self.apply_audio()

    def t(self, key, **kwargs):
        return tr(self.language, key, **kwargs)

    def set_language(self, lang_code):
        if lang_code not in TRANSLATIONS:
            return
        self.language = lang_code
        opt = next((x for x in LANGUAGE_OPTIONS if x["code"] == lang_code), None)
        lbl = opt["label"] if opt else lang_code
        play_sfx("ui_click")
        self.notify(self.t("lang_changed_toast", lang=lbl))
        self.save_game()

    def ensure_selection_for_location(self):
        allowed = get_gadgets_for_location(self.location)
        if allowed and self.selected_gadget not in allowed:
            self.selected_gadget = allowed[0]

    def apply_audio(self):
        apply_audio_settings(self.music_volume, self.sfx_volume, self.sound_enabled)

    def toggle_sound(self):
        global SOUND_ENABLED
        if not self.sound_enabled:
            if not MIXER_READY and not init_audio_mixer():
                self.notify(self.t("audio_unavail"))
                return
            self.sound_enabled = True
            self.apply_audio()
            play_sfx("ui_collect")
            self.notify(self.t("sound_enabled_toast"))
        else:
            self.sound_enabled = False
            self.apply_audio()
            self.notify(self.t("sound_disabled_toast"))
        self.save_game()

    def set_music_volume(self, v):
        self.music_volume = max(0.0, min(1.0, round(float(v), 2)))
        self.apply_audio()

    def set_sfx_volume(self, v):
        self.sfx_volume = max(0.0, min(1.0, round(float(v), 2)))
        self.apply_audio()

    def save_settings(self):
        data = {
            "language": self.language if self.language in TRANSLATIONS else "ru",
            "sound_enabled": bool(self.sound_enabled),
            "music_volume": round(float(self.music_volume), 2),
            "sfx_volume": round(float(self.sfx_volume), 2),
            "best_money": round(float(self.best_money), 2),
        }
        tmp_path = META_PATH + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp_path, META_PATH)
        except OSError:
            pass

    def load_settings(self):
        if not os.path.exists(META_PATH):
            return False
        try:
            with open(META_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return False
            lang = data.get("language", "ru")
            self.language = lang if lang in TRANSLATIONS else "ru"
            self.sound_enabled = bool(data.get("sound_enabled", True)) and bool(MIXER_READY)
            self.music_volume = max(0.0, min(1.0, float(data.get("music_volume", 0.35))))
            self.sfx_volume = max(0.0, min(1.0, float(data.get("sfx_volume", 0.7))))
            self.best_money = max(0.0, float(data.get("best_money", 0.0)))
            return True
        except (OSError, ValueError, TypeError):
            return False

    def _init_breakdowns(self):
        self.stand_broken = {
            "room": [0] * 4,
            "basement": [0] * 8,
            "moon": [0] * 15,
        }
        self.equip_broken = {
            "room": 0,
            "basement": 0,
            "moon": 0,
        }

    def reset_all(self, keep_rebirths=False, delete_save=False, keep_name=False, keep_language=True):
        global SOUND_ENABLED
        self.money = 100.0
        self.hunger = 100.0
        self.bladder = 0.0
        self.need_warn_timer = 0.0
        self.starving_warn_timer = 0.0
        self.utility_timer = 0.0
        self.utility_penalty_timer = 0.0
        self.breakdown_check_timer = 0.0
        if not keep_rebirths:
            self.rebirths = 0
        self.rebirthed_once = False
        self.game_won = False
        self.location = "room"
        self.unlocked_locs = {"room"}
        self.active_guest = None
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = False
        self.team_menu_open = False
        self.paused = False
        if not keep_language:
            self.language = "ru"
        self.guest_cooldown = 0.0
        self.guest_payout_timer = 0.0
        self.guest_x_norm = 0.32
        self.guest_y_norm = 0.68
        self.guest_target_norm = None
        self.guest_inspect_timer = 0.0
        self.guest_walk_anim = 0.0
        self.guest_facing_left = False
        self.guest_inspecting_gadget = None
        self.guest_bubble_text = ""
        self.guest_bubble_timer = 0.0
        self.guest_leaving_empty = False

        if not keep_name:
            self.player_name = "Lymo"
            self.name_chosen = False

        self.stands = {
            "room": [None] * 4,
            "basement": [None] * 8,
            "moon": [None] * 15,
        }
        self._init_breakdowns()
        self.inventory = {k: 0 for k in GADGETS}
        self.work = {"state": None, "gadget_id": None, "elapsed": 0.0, "total": 0.0}
        self.work_sound_timer = 0.0
        self.selected_gadget = "phone"

        self.px_norm = 0.5
        self.py_norm = 0.72
        self.target_norm = None
        self.walk_anim = 0.0
        self.facing_left = False

        self.minigame = SpaceMinigame()
        self.intro_cutscene = IntroCutscene()
        self.toast = self.t("start_toast")
        self.toast_timer = 4.5

        # команда разработчиков
        self.devs = 0
        self.dev_pay_timer = 0.0
        # обучение (0..TUTORIAL_STEPS-1 — идёт, -1 — завершено/пропущено)
        self.tutorial_step = 0
        self.tut_anchor = (0.5, 0.72)
        # пасхалки
        self.eggs_found = set()
        self.egg = None
        self.yt_menu_open = False
        self.yt_subscribed = False
        # больница
        self.starve_timer = 0.0
        self.starve_warn_left = 0.0
        self.hospital = HospitalScene()
        # NPC
        self.npc_bubble_text = ""
        self.npc_bubble_timer = 0.0
        self.npc_next_comment = 9.0
        self.npc_last_line = ""
        self.npc_tip_idx = 0

        if delete_save and os.path.exists(SAVE_PATH):
            try:
                os.remove(SAVE_PATH)
            except OSError:
                pass

    def repair_stand(self, stand_idx):
        loc_id = self.location
        b_list = self.stand_broken.get(loc_id)
        if not b_list or stand_idx < 0 or stand_idx >= len(b_list):
            return False
        cost = int(b_list[stand_idx])
        if cost <= 0:
            return False
        if self.money < cost:
            play_sfx("ui_warn")
            self.notify(self.t("repair_need_money", cost=cost))
            return False
        self.money -= cost
        b_list[stand_idx] = 0
        play_sfx("ui_collect")
        self.notify(self.t("repaired_toast", cost=cost))
        self.save_game()
        return True

    def repair_current_location_issue(self):
        loc_id = self.location
        b_list = self.stand_broken.get(loc_id) or []
        for idx, cost in enumerate(b_list):
            if int(cost) > 0:
                return self.repair_stand(idx)
        eq_cost = int(self.equip_broken.get(loc_id, 0))
        if eq_cost > 0:
            if self.money < eq_cost:
                play_sfx("ui_warn")
                self.notify(self.t("repair_need_money", cost=eq_cost))
                return False
            self.money -= eq_cost
            self.equip_broken[loc_id] = 0
            play_sfx("ui_collect")
            self.notify(self.t("repaired_toast", cost=eq_cost))
            self.save_game()
            return True
        return False

    def get_next_repair_prompt(self):
        loc_id = self.location
        b_list = self.stand_broken.get(loc_id) or []
        for idx, cost in enumerate(b_list):
            val = int(cost)
            if val > 0:
                return val
        eq_cost = int(self.equip_broken.get(loc_id, 0))
        if eq_cost > 0:
            return eq_cost
        return 0

    def _trigger_random_breakdown(self):
        candidates_stands = []
        for loc_id, loc_stands in self.stands.items():
            b_list = self.stand_broken.get(loc_id) or []
            for idx, g_id in enumerate(loc_stands):
                if g_id in GADGETS and idx < len(b_list) and int(b_list[idx]) == 0:
                    candidates_stands.append((loc_id, idx, g_id))

        candidates_equip = []
        for loc_id in self.unlocked_locs:
            if int(self.equip_broken.get(loc_id, 0)) == 0:
                meta = next((x for x in LOCATIONS if x["id"] == loc_id), None)
                if meta:
                    candidates_equip.append((loc_id, int(meta["equip_repair"])))

        if candidates_stands and (not candidates_equip or random.random() < 0.75):
            loc_id, idx, g_id = random.choice(candidates_stands)
            rcost = int(GADGETS[g_id]["repair_cost"])
            self.stand_broken[loc_id][idx] = rcost
            play_sfx("ui_warn")
            if loc_id == self.location:
                self.notify(self.t("broken_stand_toast", gadget=GADGETS[g_id]["name"], cost=rcost))
        elif candidates_equip:
            loc_id, rcost = random.choice(candidates_equip)
            self.equip_broken[loc_id] = rcost
            play_sfx("ui_warn")
            if loc_id == self.location:
                loc_lbl = get_location_label(self.language, loc_id)
                self.notify(self.t("broken_equip_toast", loc=loc_lbl, cost=rcost))

    def _process_utilities(self):
        cost = UTILITY_COSTS.get(self.location, 6.0)
        loc_lbl = get_location_label(self.language, self.location)
        if self.money >= cost:
            self.money -= cost
            self.notify(self.t("utility_paid_toast", loc=loc_lbl, cost=cost), duration=2.2)
        else:
            paid = max(0.0, self.money)
            self.money = 0.0
            self.utility_penalty_timer = 6.0
            play_sfx("ui_warn")
            self.notify(self.t("utility_short_toast", loc=loc_lbl, paid=paid), duration=2.5)

    def use_fridge(self):
        if self.location != "room":
            play_sfx("ui_warn")
            self.notify(self.t("need_room_fridge"))
            return
        if self.money < self.FOOD_COST:
            play_sfx("ui_warn")
            self.notify(self.t("fridge_need_money", cost=self.FOOD_COST))
            return
        self.money -= self.FOOD_COST
        self.hunger = 100.0
        self.starving_warn_timer = 0.0
        self.starve_timer = 0.0
        self.starve_warn_left = 0.0
        self.bladder = min(100.0, self.bladder + 15.0)
        play_sfx("ui_collect")
        self.notify(self.t("ate_food_toast", cost=self.FOOD_COST))
        self.save_game()

    def use_toilet(self):
        if self.location != "room":
            play_sfx("ui_warn")
            self.notify(self.t("need_room_toilet"))
            return
        self.bladder = 0.0
        play_sfx("ui_collect")
        self.notify(self.t("used_toilet_toast"))
        self.save_game()

    def open_money_printer(self):
        if self.location != "room":
            play_sfx("ui_warn")
            self.notify(self.t("need_room_printer"))
            return
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = True
        play_sfx("ui_click")

    def click_money_printer(self):
        gain = self.PRINTER_CLICK_GAIN * self.mult()
        self.money += gain
        play_sfx("ui_click")

    def restart_from_beginning(self, on_reset=None):
        if self.transition.active:
            return

        def _do_restart():
            self.reset_all(keep_rebirths=False, delete_save=True, keep_name=False, keep_language=True)
            self.name_chosen = False
            self.autosave_timer = 0.0
            self.save_game()
            self.notify(self.t("name_choose_toast"))
            if callable(on_reset):
                on_reset()

        self.transition.trigger(
            on_midpoint=_do_restart,
            color=C_NEON_PINK,
            label=self.t("name_title"),
            duration=0.40,
        )

    def confirm_player_name(self, raw_name):
        cleaned = " ".join(str(raw_name).strip().split())[:16]
        self.player_name = cleaned if cleaned else "Lymo"
        self.name_chosen = True
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = False
        self.team_menu_open = False
        self.tutorial_step = 0
        self.tut_anchor = (self.px_norm, self.py_norm)
        self.save_game()

    def has_any_prototypes(self):
        for loc_stands in self.stands.values():
            for g_id in loc_stands:
                if g_id in GADGETS:
                    return True
        for g_id, cnt in self.inventory.items():
            if g_id in GADGETS and cnt > 0:
                return True
        return False

    def get_location_prototypes(self, loc_id=None):
        target_loc = loc_id if loc_id in self.stands else self.location
        return [g_id for g_id in self.stands.get(target_loc, []) if g_id in GADGETS]

    def get_best_guest_reward(self, gadget_id=None):
        if gadget_id in GADGETS:
            return GADGETS[gadget_id]["guest_reward"] * self.mult()

        loc_protos = self.get_location_prototypes(self.location)
        if loc_protos:
            best_g = max(loc_protos, key=lambda gid: GADGETS[gid]["guest_reward"])
            return GADGETS[best_g]["guest_reward"] * self.mult()

        all_protos = []
        for loc_stands in self.stands.values():
            for gid in loc_stands:
                if gid in GADGETS:
                    all_protos.append(gid)
        for gid, cnt in self.inventory.items():
            if gid in GADGETS and cnt > 0:
                all_protos.append(gid)

        if all_protos:
            best_g = max(all_protos, key=lambda gid: GADGETS[gid]["guest_reward"])
            return GADGETS[best_g]["guest_reward"] * self.mult()

        return 25.0 * self.mult()

    def _dismiss_guest_empty(self):
        guest_label = get_guest_label(self.language, self.active_guest) if self.active_guest else self.t("btn_guests")
        msg = self.t("guest_empty_msg")
        self.active_guest = None
        self.guest_cooldown = 0.0
        self.guest_payout_timer = 0.0
        self.guest_target_norm = None
        self.guest_inspect_timer = 0.0
        self.guest_inspecting_gadget = None
        self.guest_leaving_empty = False
        self.notify(self.t("guest_empty_notify", guest=guest_label, msg=msg))
        self.save_game()

    def set_guest(self, guest_choice):
        gkey = normalize_guest_key(guest_choice)
        if gkey in GUEST_KEYS:
            gname = get_guest_label(self.language, gkey)
            empty_msg = self.t("guest_empty_msg")
            if not self.has_any_prototypes():
                play_sfx("ui_warn")
                self.notify(self.t("need_proto_guest"))
                return
            if self.guest_cooldown > 0.0:
                rem = int(math.ceil(self.guest_cooldown))
                play_sfx("ui_warn")
                self.notify(self.t("guest_cd_toast", sec=rem))
                return

            self.active_guest = gkey
            self.guests_menu_open = False
            self.guest_cooldown = GUEST_COOLDOWN_SEC
            self.guest_payout_timer = 0.0
            self.guest_x_norm = random.uniform(0.18, 0.82)
            self.guest_y_norm = random.uniform(0.32, 0.80)
            self.guest_target_norm = None
            self.guest_inspect_timer = 0.4
            self.guest_inspecting_gadget = None

            if not self.get_location_prototypes(self.location):
                self.guest_bubble_text = empty_msg
                self.guest_bubble_timer = 2.6
                self.guest_leaving_empty = True
                play_sfx("ui_warn")
                self.notify(f"{gname}: {empty_msg}")
            else:
                self.guest_bubble_text = ""
                self.guest_bubble_timer = 0.0
                self.guest_leaving_empty = False
                play_sfx("ui_collect")
                reward_preview = self.get_best_guest_reward()
                self.notify(self.t("guest_entered_toast", guest=gname, reward=reward_preview))
        else:
            self.active_guest = None
            self.guests_menu_open = False
            self.guest_target_norm = None
            self.guest_inspecting_gadget = None
            self.guest_bubble_text = ""
            self.guest_bubble_timer = 0.0
            self.guest_leaving_empty = False
            play_sfx("ui_click")
            self.notify(self.t("guest_left_toast"))
        self.save_game()

    def _pick_next_guest_goal(self):
        occupied_spots = []
        cur_stands = self.stands.get(self.location, [])
        count = len(cur_stands)
        if count <= 0:
            return
        cols = 2 if count <= 4 else (4 if count <= 8 else 5)
        rows = max(1, math.ceil(count / cols))
        for idx, g_id in enumerate(cur_stands):
            if g_id is not None:
                r = idx // cols
                c = idx % cols
                sx = max(0.12, min(0.88, (c + 0.5) / float(cols)))
                sy = max(0.22, min(0.82, (r + 0.5) / float(rows) * 0.72 + 0.14))
                occupied_spots.append((sx, sy, g_id))

        if occupied_spots:
            sx, sy, g_id = random.choice(occupied_spots)
            tx = max(0.12, min(0.88, sx + random.uniform(-0.07, 0.07)))
            ty = max(0.22, min(0.86, sy + random.uniform(0.04, 0.12)))
            self.guest_target_norm = (tx, ty)
            self.guest_inspecting_gadget = g_id
            self.guest_leaving_empty = False
        else:
            self.guest_target_norm = None
            self.guest_inspecting_gadget = None
            self.guest_bubble_text = self.t("guest_empty_msg")
            self.guest_bubble_timer = 2.6
            self.guest_leaving_empty = True
            play_sfx("ui_warn")

    def update_guest(self, dt):
        if self.guest_cooldown > 0.0:
            self.guest_cooldown = max(0.0, self.guest_cooldown - dt)

        if self.guest_bubble_timer > 0.0:
            self.guest_bubble_timer = max(0.0, self.guest_bubble_timer - dt)
            if self.guest_bubble_timer == 0.0:
                self.guest_bubble_text = ""
                if self.guest_leaving_empty and self.active_guest:
                    self._dismiss_guest_empty()
                    return

        if not self.active_guest or self.guest_leaving_empty:
            return

        if not self.get_location_prototypes(self.location):
            self.guest_target_norm = None
            self.guest_inspecting_gadget = None
            self.guest_bubble_text = self.t("guest_empty_msg")
            self.guest_bubble_timer = 2.6
            self.guest_leaving_empty = True
            play_sfx("ui_warn")
            return

        self.guest_payout_timer += dt
        if self.guest_payout_timer >= GUEST_COOLDOWN_SEC:
            self.guest_payout_timer -= GUEST_COOLDOWN_SEC
            bonus = self.get_best_guest_reward(self.guest_inspecting_gadget)
            self.money += bonus
            gname = get_guest_label(self.language, self.active_guest)
            play_sfx("ui_collect")
            self.notify(self.t("guest_earned_toast", guest=gname, bonus=bonus))

        if self.guest_inspect_timer > 0.0:
            self.guest_inspect_timer = max(0.0, self.guest_inspect_timer - dt)
            if self.guest_inspect_timer == 0.0:
                self._pick_next_guest_goal()
            return

        if self.guest_target_norm is None:
            self._pick_next_guest_goal()
            return

        tx, ty = self.guest_target_norm
        vx = tx - self.guest_x_norm
        vy = ty - self.guest_y_norm
        dist = math.hypot(vx, vy)
        if dist > 0.02:
            speed = 0.28
            step = min(dist, speed * dt)
            self.guest_x_norm += (vx / dist) * step
            self.guest_y_norm += (vy / dist) * step
            if vx < -0.01:
                self.guest_facing_left = True
            elif vx > 0.01:
                self.guest_facing_left = False
            self.guest_walk_anim += dt * 8.0
        else:
            self.guest_target_norm = None
            self.guest_inspect_timer = random.uniform(1.6, 3.0)
            if self.guest_inspecting_gadget in GADGETS and self.guest_bubble_timer <= 0.0 and random.random() < 0.7:
                lines = GUEST_LINES.get(self.language) or GUEST_LINES["ru"]
                gshort = gadget_short(self.language, self.guest_inspecting_gadget)
                self.guest_bubble_text = random.choice(lines).format(g=gshort)
                self.guest_bubble_timer = 2.2

    def save_game(self):
        norm_guest = normalize_guest_key(self.active_guest)
        data = {
            "language": self.language if self.language in TRANSLATIONS else "ru",
            "player_name": self.player_name,
            "name_chosen": bool(self.name_chosen),
            "sound_enabled": bool(self.sound_enabled),
            "hunger": round(float(self.hunger), 2),
            "bladder": round(float(self.bladder), 2),
            "active_guest": norm_guest,
            "guest_cooldown": round(float(self.guest_cooldown), 2),
            "guest_payout_timer": round(float(self.guest_payout_timer), 2),
            "guest_x_norm": float(self.guest_x_norm),
            "guest_y_norm": float(self.guest_y_norm),
            "money": round(float(self.money), 2),
            "rebirths": int(self.rebirths),
            "rebirthed_once": bool(self.rebirthed_once),
            "game_won": bool(self.game_won),
            "location": self.location if self.location in self.stands else "room",
            "unlocked_locs": [loc for loc in self.unlocked_locs if loc in self.stands],
            "stands": {
                loc: [g if (g is None or g in GADGETS) else None for g in items]
                for loc, items in self.stands.items()
            },
            "stand_broken": {
                loc: [int(x) for x in items]
                for loc, items in self.stand_broken.items()
            },
            "equip_broken": {
                loc: int(val) for loc, val in self.equip_broken.items()
            },
            "inventory": {k: int(self.inventory.get(k, 0)) for k in GADGETS},
            "work": {
                "state": self.work.get("state"),
                "gadget_id": self.work.get("gadget_id") if self.work.get("gadget_id") in GADGETS else None,
                "elapsed": float(self.work.get("elapsed", 0.0)),
                "total": float(self.work.get("total", 0.0)),
            },
            "selected_gadget": self.selected_gadget if self.selected_gadget in GADGETS else "phone",
            "px_norm": float(self.px_norm),
            "py_norm": float(self.py_norm),
            "facing_left": bool(self.facing_left),
            "minigame_completed_100": bool(self.minigame.completed_100),
            "minigame_wave": int(self.minigame.wave),
            "minigame_wave_timer": round(float(self.minigame.wave_timer), 3),
            "minigame_ship_x": round(float(self.minigame.ship_x), 4),
            "minigame_ship_y": round(float(self.minigame.ship_y), 4),
            "minigame_game_over": bool(self.minigame.game_over),
            "devs": int(self.devs),
            "dev_pay_timer": round(float(self.dev_pay_timer), 2),
            "tutorial_step": int(self.tutorial_step),
            "eggs": sorted(self.eggs_found),
            "yt_sub": bool(self.yt_subscribed),
        }
        self.save_settings()
        tmp_path = SAVE_PATH + ".tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp_path, SAVE_PATH)
        except OSError:
            pass

    def load_save(self):
        if not os.path.exists(SAVE_PATH):
            return False
        try:
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return False

            if not self.meta_loaded:
                saved_lang = data.get("language", "ru")
                self.language = saved_lang if saved_lang in TRANSLATIONS else "ru"

            raw_name = " ".join(str(data.get("player_name", "Lymo")).strip().split())[:16]
            self.player_name = raw_name if raw_name else "Lymo"
            self.name_chosen = bool(data.get("name_chosen", False))
            if not self.meta_loaded:
                self.sound_enabled = bool(data.get("sound_enabled", True)) and bool(MIXER_READY)
            self.hunger = max(0.0, min(100.0, float(data.get("hunger", 100.0))))
            self.bladder = max(0.0, min(100.0, float(data.get("bladder", 0.0))))
            g_saved = normalize_guest_key(data.get("active_guest"))
            self.active_guest = g_saved if g_saved in GUEST_KEYS else None
            self.guest_cooldown = max(0.0, min(GUEST_COOLDOWN_SEC, float(data.get("guest_cooldown", 0.0))))
            self.guest_payout_timer = max(0.0, min(GUEST_COOLDOWN_SEC, float(data.get("guest_payout_timer", 0.0))))
            self.guest_x_norm = max(0.12, min(0.88, float(data.get("guest_x_norm", 0.32))))
            self.guest_y_norm = max(0.22, min(0.86, float(data.get("guest_y_norm", 0.68))))

            self.money = max(0.0, float(data.get("money", 100.0)))
            self.best_money = max(self.best_money, self.money)
            self.rebirths = max(0, int(data.get("rebirths", 0)))
            self.rebirthed_once = bool(data.get("rebirthed_once", self.rebirths > 0))
            self.game_won = bool(data.get("game_won", False))

            loaded_unlocked = {loc for loc in data.get("unlocked_locs", ["room"]) if loc in self.stands}
            loaded_unlocked.add("room")
            self.unlocked_locs = loaded_unlocked

            loc = data.get("location", "room")
            self.location = loc if loc in self.unlocked_locs else "room"

            saved_stands = data.get("stands", {})
            for loc_key, default_list in self.stands.items():
                raw_list = saved_stands.get(loc_key, [])
                if isinstance(raw_list, list):
                    fixed = []
                    for i in range(len(default_list)):
                        val = raw_list[i] if i < len(raw_list) else None
                        fixed.append(val if val in GADGETS else None)
                    self.stands[loc_key] = fixed

            self._init_breakdowns()
            saved_b = data.get("stand_broken", {})
            if isinstance(saved_b, dict):
                for loc_key, b_list in self.stand_broken.items():
                    raw_b = saved_b.get(loc_key, [])
                    if isinstance(raw_b, list):
                        for i in range(len(b_list)):
                            g_id = self.stands[loc_key][i]
                            if g_id in GADGETS and i < len(raw_b) and int(raw_b[i]) > 0:
                                b_list[i] = int(GADGETS[g_id]["repair_cost"])

            saved_eq = data.get("equip_broken", {})
            if isinstance(saved_eq, dict):
                for loc_key in self.equip_broken:
                    if int(saved_eq.get(loc_key, 0)) > 0:
                        meta = next((x for x in LOCATIONS if x["id"] == loc_key), None)
                        self.equip_broken[loc_key] = int(meta["equip_repair"]) if meta else 25

            saved_inv = data.get("inventory", {})
            if isinstance(saved_inv, dict):
                for k in GADGETS:
                    self.inventory[k] = max(0, int(saved_inv.get(k, 0)))

            saved_work = data.get("work", {})
            if isinstance(saved_work, dict):
                w_st = saved_work.get("state")
                w_gid = saved_work.get("gadget_id")
                if w_st in ("coding", "printing", "ready") and w_gid in GADGETS:
                    self.work = {
                        "state": w_st,
                        "gadget_id": w_gid,
                        "elapsed": max(0.0, float(saved_work.get("elapsed", 0.0))),
                        "total": max(0.1, float(saved_work.get("total", 1.0))),
                    }

            sel = data.get("selected_gadget", "phone")
            self.selected_gadget = sel if sel in GADGETS else "phone"
            self.ensure_selection_for_location()

            self.px_norm = max(0.10, min(0.90, float(data.get("px_norm", 0.5))))
            self.py_norm = max(0.20, min(0.88, float(data.get("py_norm", 0.72))))
            self.facing_left = bool(data.get("facing_left", False))

            self.minigame.completed_100 = bool(data.get("minigame_completed_100", False))
            self.minigame.wave = max(1, min(self.minigame.max_waves, int(data.get("minigame_wave", 1))))
            self.minigame.wave_timer = max(0.0, min(self.minigame.wave_duration, float(data.get("minigame_wave_timer", 0.0))))
            self.minigame.ship_x = max(0.08, min(0.92, float(data.get("minigame_ship_x", 0.5))))
            self.minigame.ship_y = max(0.14, min(0.90, float(data.get("minigame_ship_y", 0.78))))
            self.minigame.game_over = bool(data.get("minigame_game_over", False))

            if self.active_guest and not self.get_location_prototypes(self.location):
                self.guest_bubble_text = self.t("guest_empty_msg")
                self.guest_bubble_timer = 2.6
                self.guest_leaving_empty = True

            eggs = data.get("eggs", [])
            self.eggs_found = {e for e in eggs if e in ("blade", "yt")} if isinstance(eggs, list) else set()
            self.yt_subscribed = bool(data.get("yt_sub", False))
            self.devs = max(0, min(MAX_DEVS, int(data.get("devs", 0))))
            self.dev_pay_timer = max(0.0, min(DEV_PAY_INTERVAL, float(data.get("dev_pay_timer", 0.0))))
            tstep = int(data.get("tutorial_step", -1))
            self.tutorial_step = tstep if -1 <= tstep < TUTORIAL_STEPS else -1

            if self.name_chosen:
                self.toast = self.t("save_loaded_toast")
                self.toast_timer = 3.5
            return True
        except (OSError, ValueError, TypeError):
            return False

    def notify(self, text, duration=3.0):
        self.toast = text
        self.toast_timer = duration

    def mult(self):
        return 1.0 + 0.85 * self.rebirths

    def total_income_per_sec(self):
        inc = 0.0
        for loc_id, loc_stands in self.stands.items():
            b_list = self.stand_broken.get(loc_id) or []
            for idx, g_id in enumerate(loc_stands):
                if g_id in GADGETS:
                    is_broken = idx < len(b_list) and int(b_list[idx]) > 0
                    if not is_broken:
                        inc += GADGETS[g_id]["income"]
        return inc * self.mult()

    def can_craft_here(self, g_id):
        return g_id in GADGETS and GADGETS[g_id]["loc"] == self.location

    def can_afford_part(self, g_id):
        return self.can_craft_here(g_id) and self.money >= GADGETS[g_id]["part_cost"]

    def start_coding(self, g_id):
        if self.work["state"] is not None:
            play_sfx("ui_warn")
            self.notify(self.t("work_busy_toast"))
            return
        g = GADGETS[g_id]
        if g["loc"] != self.location:
            play_sfx("ui_warn")
            req_name = get_location_label(self.language, g["loc"])
            self.notify(self.t("craft_wrong_loc", gadget=g["name"], loc=req_name))
            return
        if self.money < g["part_cost"]:
            play_sfx("ui_warn")
            self.notify(self.t("craft_need_money", cost=g["part_cost"], part=g["part_name"]))
            return
        self.money -= g["part_cost"]
        self.work = {
            "state": "coding",
            "gadget_id": g_id,
            "elapsed": 0.0,
            "total": g["code_time"],
        }
        self.work_sound_timer = 0.0
        play_sfx(g["code_sound"])
        self.notify(self.t("craft_started", part=g["part_name"], gadget=g["name"]))
        self.save_game()

    def finish_coding_and_print(self):
        g_id = self.work["gadget_id"]
        if g_id not in GADGETS:
            self.work = {"state": None, "gadget_id": None, "elapsed": 0.0, "total": 0.0}
            return
        g = GADGETS[g_id]
        self.work = {
            "state": "printing",
            "gadget_id": g_id,
            "elapsed": 0.0,
            "total": g["print_time"],
        }
        self.work_sound_timer = 0.0
        play_sfx(g["print_sound"])
        self.notify(self.t("print_started", gadget=g["name"]))
        self.save_game()

    def collect_work_to_inventory(self):
        if self.work["state"] != "ready":
            return
        g_id = self.work["gadget_id"]
        if g_id not in GADGETS:
            self.work = {"state": None, "gadget_id": None, "elapsed": 0.0, "total": 0.0}
            return
        self.inventory[g_id] += 1
        g = GADGETS[g_id]
        self.work = {"state": None, "gadget_id": None, "elapsed": 0.0, "total": 0.0}
        self.work_sound_timer = 0.0
        play_sfx("ui_collect")
        self.notify(self.t("collected_toast", gadget=g["name"]))
        self.save_game()

    def place_on_stand(self, stand_idx):
        cur_loc_stands = self.stands.get(self.location)
        if not cur_loc_stands or stand_idx < 0 or stand_idx >= len(cur_loc_stands):
            return
        if cur_loc_stands[stand_idx] is not None:
            if int((self.stand_broken.get(self.location) or [0] * len(cur_loc_stands))[stand_idx]) > 0:
                self.repair_stand(stand_idx)
                return
            play_sfx("ui_warn")
            self.notify(self.t("stand_occupied"))
            return

        chosen = None
        if self.inventory.get(self.selected_gadget, 0) > 0:
            chosen = self.selected_gadget
        else:
            for g_id, cnt in self.inventory.items():
                if cnt > 0 and g_id in GADGETS and GADGETS[g_id]["loc"] == self.location:
                    chosen = g_id
                    break
            if chosen is None:
                for g_id, cnt in self.inventory.items():
                    if cnt > 0 and g_id in GADGETS:
                        chosen = g_id
                        break

        if chosen is None:
            play_sfx("ui_warn")
            self.notify(self.t("inv_empty"))
            return

        self.inventory[chosen] -= 1
        cur_loc_stands[stand_idx] = chosen
        if self.location in self.stand_broken and stand_idx < len(self.stand_broken[self.location]):
            self.stand_broken[self.location][stand_idx] = 0
        if self.active_guest and self.guest_leaving_empty:
            self.guest_leaving_empty = False
            self.guest_bubble_text = ""
            self.guest_bubble_timer = 0.0
            self._pick_next_guest_goal()
        inc = GADGETS[chosen]["income"] * self.mult()
        play_sfx("ui_collect")
        self.notify(self.t("placed_toast", gadget=GADGETS[chosen]["name"], inc=inc))
        self.save_game()

    def remove_from_stand(self, stand_idx):
        cur_loc_stands = self.stands.get(self.location)
        if not cur_loc_stands or stand_idx < 0 or stand_idx >= len(cur_loc_stands):
            return
        g_id = cur_loc_stands[stand_idx]
        if g_id is None or g_id not in GADGETS:
            return
        cur_loc_stands[stand_idx] = None
        if self.location in self.stand_broken and stand_idx < len(self.stand_broken[self.location]):
            self.stand_broken[self.location][stand_idx] = 0
        self.inventory[g_id] = self.inventory.get(g_id, 0) + 1
        if self.guest_inspecting_gadget == g_id:
            self.guest_inspecting_gadget = None
        play_sfx("ui_click")
        self.notify(self.t("removed_toast", gadget=GADGETS[g_id]["name"]))
        self.save_game()

    def _apply_location_switch(self, loc_id, loc_label, was_unlocked):
        if loc_id not in self.stands:
            loc_id = "room"
        self.unlocked_locs.add(loc_id)
        self.location = loc_id
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = False
        self.target_norm = None
        self.guest_target_norm = None
        self.guest_inspecting_gadget = None
        self.ensure_selection_for_location()
        if self.active_guest and not self.get_location_prototypes(self.location):
            self.guest_bubble_text = self.t("guest_empty_msg")
            self.guest_bubble_timer = 2.6
            self.guest_leaving_empty = True
            play_sfx("ui_warn")
        elif self.active_guest:
            self.guest_bubble_text = ""
            self.guest_bubble_timer = 0.0
            self.guest_leaving_empty = False
            self._pick_next_guest_goal()
        if was_unlocked:
            self.notify(self.t("loc_switched", loc=loc_label))
        else:
            self.notify(self.t("loc_unlocked", loc=loc_label))
        self.save_game()

    def switch_location(self, loc_id):
        if self.transition.active:
            return
        if loc_id == self.location and loc_id in self.unlocked_locs:
            return
        loc_meta = next((x for x in LOCATIONS if x["id"] == loc_id), None)
        if loc_meta is None:
            return
        loc_label = get_location_label(self.language, loc_id)
        if loc_id in self.unlocked_locs:
            self.transition.trigger(
                on_midpoint=lambda lid=loc_id, llbl=loc_label: self._apply_location_switch(lid, llbl, True),
                color=C_NEON_CYAN if loc_id != "basement" else C_NEON_PINK,
                label=loc_label,
                duration=0.34,
            )
            return

        if self.money >= loc_meta["unlock_cost"]:
            self.money -= loc_meta["unlock_cost"]
            self.unlocked_locs.add(loc_id)
            self.transition.trigger(
                on_midpoint=lambda lid=loc_id, llbl=loc_label: self._apply_location_switch(lid, llbl, False),
                color=C_WARN,
                label=f"{loc_label}!",
                duration=0.42,
            )
        else:
            play_sfx("ui_warn")
            self.notify(self.t("loc_need_money", cost=loc_meta["unlock_cost"], loc=loc_label))

    def can_rebirth(self):
        return any(x in ("pc", "tv") for x in self.stands.get("moon", []))

    def _apply_rebirth(self):
        self.rebirths += 1
        self.rebirthed_once = True
        self.money = 100.0
        self.hunger = 100.0
        self.bladder = 0.0
        self.utility_timer = 0.0
        self.utility_penalty_timer = 0.0
        self.breakdown_check_timer = 0.0
        self.location = "room"
        self.unlocked_locs = {"room"}
        self.active_guest = None
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = False
        self.guest_cooldown = 0.0
        self.guest_payout_timer = 0.0
        self.guest_target_norm = None
        self.guest_inspecting_gadget = None
        self.guest_bubble_text = ""
        self.guest_bubble_timer = 0.0
        self.guest_leaving_empty = False
        self.stands = {
            "room": [None] * 4,
            "basement": [None] * 8,
            "moon": [None] * 15,
        }
        self._init_breakdowns()
        self.inventory = {k: 0 for k in GADGETS}
        self.work = {"state": None, "gadget_id": None, "elapsed": 0.0, "total": 0.0}
        self.work_sound_timer = 0.0
        self.selected_gadget = "phone"
        self.devs = 0
        self.dev_pay_timer = 0.0
        self.px_norm, self.py_norm = 0.5, 0.72
        self.target_norm = None
        play_sfx("rebirth")
        self.notify(self.t("rebirth_toast", num=self.rebirths, mult=self.mult()))
        self.save_game()

    def do_rebirth(self):
        if self.transition.active:
            return
        if not self.can_rebirth():
            play_sfx("ui_warn")
            self.notify(self.t("rebirth_need_moon"))
            return
        self.transition.trigger(
            on_midpoint=self._apply_rebirth,
            color=C_NEON_PINK,
            label=self.t("rebirth_label", mult=self.mult() + 0.85),
            duration=0.52,
        )

    def launch_minigame_with_cutscene(self):
        if self.transition.active or self.intro_cutscene.active:
            return
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = False
        self.minigame.game_over = False
        self.minigame.hazards = []
        self.minigame.last_pointer = None
        self.minigame.hits = 0

        def _start_cut():
            self.intro_cutscene.start()

        self.transition.trigger(
            on_midpoint=_start_cut,
            color=C_NEON_CYAN,
            label=self.t("orbit_launch"),
            duration=0.38,
        )

    def return_minigame_to_room(self):
        self.minigame.active = False
        self.minigame.game_over = False
        self.minigame.hazards = []
        self.minigame.last_pointer = None
        self.location = "room"
        self.unlocked_locs.add("room")
        self.ensure_selection_for_location()
        play_sfx("ui_click")
        self.notify(self.t("minigame_to_room"))
        self.save_game()

    def retry_minigame_from_wave_one(self):
        self.minigame.reset_for_run()
        self.minigame.active = True
        play_sfx("ui_click")
        self.notify(self.t("minigame_retry"))
        self.save_game()

    def has_all_gadget_types(self):
        seen = set()
        for loc_stands in self.stands.values():
            for g_id in loc_stands:
                if g_id:
                    seen.add(g_id)
        for g_id, cnt in self.inventory.items():
            if cnt > 0:
                seen.add(g_id)
        return all(k in seen for k in GADGETS)

    def on_minigame_100_complete(self):
        if self.has_all_gadget_types():
            self.game_won = True
            play_sfx("rebirth")
            self.notify(self.t("minigame_won_all"))
        else:
            play_sfx("ui_collect")
            self.notify(self.t("minigame_won_partial"))
        self.save_game()

    def on_minigame_game_over(self):
        self.notify(self.t("minigame_gameover", wave=self.minigame.wave), duration=3.5)
        self.save_game()

    def move_player(self, dx, dy, dt):
        if dx != 0 or dy != 0:
            self.target_norm = None
            length = math.hypot(dx, dy)
            nx = dx / length
            ny = dy / length
            speed = 0.44
            self.px_norm = max(0.10, min(0.90, self.px_norm + nx * speed * dt))
            self.py_norm = max(0.20, min(0.88, self.py_norm + ny * speed * dt))
            if nx < -0.05:
                self.facing_left = True
            elif nx > 0.05:
                self.facing_left = False
            self.walk_anim += dt * 10.0

    def needs_speed_factor(self):
        factor = 1.0
        if self.hunger <= 0.0:
            factor *= 0.75
        elif self.hunger <= 20.0:
            factor *= 0.88
        if self.bladder >= 100.0:
            factor *= 0.85
        elif self.bladder >= 85.0:
            factor *= 0.92
        if self.utility_penalty_timer > 0.0:
            factor *= 0.90
        if int(self.equip_broken.get(self.location, 0)) > 0:
            factor *= 0.75
        return factor

    # ------------------------------------------------------------ продажа устройств
    def sell_price(self, g_id):
        return int(round(GADGETS[g_id]["part_cost"] * SELL_MULT))

    def sell_from_inventory(self, g_id=None):
        g_id = g_id or self.selected_gadget
        if g_id not in GADGETS:
            return
        if self.inventory.get(g_id, 0) <= 0:
            play_sfx("ui_warn")
            self.notify(self.t("sell_nothing", gadget=GADGETS[g_id]["name"]))
            return
        price = self.sell_price(g_id)
        self.inventory[g_id] -= 1
        self.money += price
        play_sfx("ui_collect")
        self.notify(self.t("sell_done", gadget=GADGETS[g_id]["name"], price=price))
        self.save_game()

    def sell_from_stand(self, stand_idx):
        cur = self.stands.get(self.location)
        if not cur or stand_idx < 0 or stand_idx >= len(cur):
            return
        g_id = cur[stand_idx]
        if g_id not in GADGETS:
            return
        cur[stand_idx] = None
        if self.location in self.stand_broken and stand_idx < len(self.stand_broken[self.location]):
            self.stand_broken[self.location][stand_idx] = 0
        if self.guest_inspecting_gadget == g_id:
            self.guest_inspecting_gadget = None
        price = self.sell_price(g_id)
        self.money += price
        play_sfx("ui_collect")
        self.notify(self.t("sell_done", gadget=GADGETS[g_id]["name"], price=price))
        self.save_game()

    # ------------------------------------------------------------ пасхалки
    def egg_mark(self, key):
        if key not in self.eggs_found:
            self.eggs_found.add(key)
            play_sfx("splash")
            self.notify(self.t("egg_found", n=len(self.eggs_found), total=EGG_TOTAL), duration=3.5)
            self.save_game()

    def egg_playing(self):
        return self.egg is not None and self.egg.get("stage") == "play"

    def start_blade_egg(self, target_norm):
        if self.egg is not None or self.location != "room":
            return
        self.egg = {"kind": "blade", "stage": "walk", "t": 0.0, "target": target_norm, "thrown": False, "clink": False}
        self.target_norm = target_norm

    def update_eggs(self, dt):
        e = self.egg
        if e is None:
            return
        e["t"] += dt
        if e["stage"] == "walk":
            tx, ty = e["target"]
            if math.hypot(self.px_norm - tx, self.py_norm - ty) < 0.07 or e["t"] > 3.5:
                e["stage"] = "play"
                e["t"] = 0.0
                self.target_norm = None
                play_sfx("ui_click")
            return
        t = e["t"]
        if t >= 2.2 and not e["thrown"]:
            e["thrown"] = True
            play_sfx("transition")
        if t >= 3.4 and not e["clink"]:
            e["clink"] = True
            play_sfx("beep")
        if t >= BLADE_EGG_DURATION:
            self.egg = None
            self.egg_mark("blade")

    def egg_player_line(self):
        if not self.egg_playing():
            return ""
        t = self.egg["t"]
        if 0.4 <= t < 1.4:
            return self.t("egg_blade_1")
        if 1.4 <= t < 2.2:
            return self.t("egg_blade_2")
        if t >= 3.4:
            return self.t("egg_blade_3")
        return ""

    def open_yt(self):
        self.yt_menu_open = True
        play_sfx("ui_click")
        self.egg_mark("yt")

    def yt_subscribe(self):
        if self.yt_subscribed:
            play_sfx("ui_warn")
            return
        self.yt_subscribed = True
        self.money += 10
        play_sfx("hire")
        self.notify(self.t("yt_reward"))
        self.save_game()

    # ------------------------------------------------------------ команда разработчиков
    def dev_tier(self):
        t = 1.0
        for loc in self.unlocked_locs:
            t = max(t, LOC_TIER.get(loc, 1.0))
        return t

    def dev_salary_each(self):
        return int(round(DEV_BASE_SALARY * self.dev_tier()))

    def dev_salary_total(self):
        return self.dev_salary_each() * self.devs

    def dev_hire_cost(self):
        return int(round(DEV_BASE_HIRE * self.dev_tier() * (1.5 ** self.devs)))

    def dev_speed_factor(self):
        return 1.0 + DEV_SPEED_BONUS * self.devs

    def hire_dev(self):
        if self.devs >= MAX_DEVS:
            play_sfx("ui_warn")
            self.notify(self.t("team_max"))
            return
        cost = self.dev_hire_cost()
        if self.money < cost:
            play_sfx("ui_warn")
            self.notify(self.t("team_need_money", cost=cost))
            return
        self.money -= cost
        self.devs += 1
        if self.devs == 1:
            self.dev_pay_timer = 0.0
        play_sfx("hire")
        self.notify(self.t("team_hired", n=self.devs, pct=int(round(DEV_SPEED_BONUS * self.devs * 100))))
        self.save_game()

    def fire_dev(self):
        if self.devs <= 0:
            play_sfx("ui_warn")
            self.notify(self.t("team_none"))
            return
        self.devs -= 1
        play_sfx("ui_click")
        self.notify(self.t("team_fired"))
        self.save_game()

    def _process_salaries(self):
        total = self.dev_salary_total()
        if total <= 0:
            return
        if self.money >= total:
            self.money -= total
            self.notify(self.t("team_salary_paid", total=total), duration=2.2)
        else:
            self.devs = max(0, self.devs - 1)
            play_sfx("ui_warn")
            self.notify(self.t("team_quit"), duration=3.0)

    # ------------------------------------------------------------ ускорение за игровую валюту
    def boost_cost(self):
        st = self.work.get("state")
        g_id = self.work.get("gadget_id")
        if st not in ("coding", "printing") or g_id not in GADGETS:
            return 0
        g = GADGETS[g_id]
        rem = max(0.0, float(self.work["total"]) - float(self.work["elapsed"]))
        per_sec = max(0.3, g["part_cost"] / float(g["code_time"] + g["print_time"])) * 1.5
        return max(2, int(math.ceil(rem * per_sec)))

    def boost_work(self):
        cost = self.boost_cost()
        if cost <= 0:
            play_sfx("ui_warn")
            self.notify(self.t("boost_nothing"))
            return
        if self.money < cost:
            play_sfx("ui_warn")
            self.notify(self.t("boost_need_money", cost=cost))
            return
        self.money -= cost
        self.work["elapsed"] = self.work["total"]
        play_sfx("boost")
        self.notify(self.t("boost_done", cost=cost))
        self.save_game()

    # ------------------------------------------------------------ больница
    def start_hospital(self):
        self.guests_menu_open = False
        self.settings_menu_open = False
        self.printer_menu_open = False
        self.team_menu_open = False
        self.yt_menu_open = False
        self.egg = None
        self.starve_timer = 0.0
        self.starve_warn_left = 0.0
        self.target_norm = None
        self.hospital.start(self.player_name)

    def finish_hospital(self):
        self.hunger = 60.0
        self.bladder = 0.0
        self.starve_timer = 0.0
        self.starve_warn_left = 0.0
        self.px_norm, self.py_norm = 0.5, 0.72
        self.target_norm = None
        self._apply_location_switch("room", get_location_label(self.language, "room"), True)
        self.notify(self.t("hosp_discharged", paid=self.hospital.paid), duration=4.0)
        self.save_game()

    # ------------------------------------------------------------ комментарии NPC
    def npc_context_categories(self):
        cats = []
        if self.hunger <= 0.0:
            cats.append("hungry0")
        elif self.hunger <= 25.0:
            cats.append("hungry")
        if self.bladder >= 90.0:
            cats.append("toilet")
        if self.get_next_repair_prompt() > 0:
            cats.append("broken")
        if self.location == "room" and not self.has_any_prototypes():
            cats.append("first")
        for meta in LOCATIONS:
            if meta["id"] not in self.unlocked_locs and meta["unlock_cost"] > 0 and self.money >= meta["unlock_cost"]:
                cats.append("move")
                break
        if self.devs == 0 and self.money >= 150 and self.has_any_prototypes():
            cats.append("hire")
        if self.active_guest:
            cats.append("guest")
        if self.location == "basement":
            cats.append("base")
        elif self.location == "moon":
            cats.append("moon")
        return cats

    def npc_pick_line(self):
        lines = NPC_LINES.get(self.language) or NPC_LINES["ru"]
        cats = self.npc_context_categories()
        if cats and random.random() < 0.72:
            pool = lines.get(random.choice(cats)) or lines["generic"]
        else:
            pool = lines["generic"]
        choices = [x for x in pool if x != self.npc_last_line] or list(pool)
        line = random.choice(choices)
        self.npc_last_line = line
        return line

    def npc_say(self, text, duration=4.6):
        self.npc_bubble_text = text
        self.npc_bubble_timer = duration

    def update_npc_comments(self, dt):
        if self.npc_bubble_timer > 0.0:
            self.npc_bubble_timer = max(0.0, self.npc_bubble_timer - dt)
            if self.npc_bubble_timer == 0.0:
                self.npc_bubble_text = ""
        self.npc_next_comment -= dt
        if self.npc_next_comment <= 0.0:
            if self.npc_bubble_timer <= 0.0 and self.tutorial_step < 0:
                self.npc_say(self.npc_pick_line())
            self.npc_next_comment = random.uniform(14.0, 24.0)

    # ------------------------------------------------------------ обучение
    def tutorial_active(self):
        return 0 <= self.tutorial_step < TUTORIAL_STEPS

    def tutorial_advance(self):
        if not self.tutorial_active():
            return
        self.tutorial_step += 1
        if self.tutorial_step >= TUTORIAL_STEPS:
            self.tutorial_step = -1
        play_sfx("ui_click")
        self.save_game()

    def tutorial_skip(self):
        if self.tutorial_active():
            self.tutorial_step = -1
            play_sfx("ui_click")
            self.save_game()

    def update_tutorial(self):
        step = self.tutorial_step
        if step < 0:
            return
        any_on_stand = any(g in GADGETS for g in self.stands.get("room", []))
        inv_total = sum(self.inventory.values())
        if step == 0:
            moved = abs(self.px_norm - self.tut_anchor[0]) + abs(self.py_norm - self.tut_anchor[1])
            if moved > 0.10:
                self.tutorial_advance()
        elif step == 1:
            if self.work["state"] is not None or self.has_any_prototypes():
                self.tutorial_advance()
        elif step == 2:
            if self.work["state"] == "ready" or inv_total > 0 or any_on_stand:
                self.tutorial_advance()
        elif step == 3:
            if inv_total > 0 or any_on_stand:
                self.tutorial_advance()
        elif step == 4:
            if any_on_stand:
                self.tutorial_advance()

    def update(self, dt, move_vec):
        dt = max(0.0, min(0.25, float(dt)))
        if self.toast_timer > 0:
            self.toast_timer = max(0.0, self.toast_timer - dt)

        if self.transition.active:
            self.transition.update(dt)

        if not self.name_chosen:
            return

        if self.hospital.active:
            self.hospital.update(dt, self)
            return

        self.hunger = max(0.0, self.hunger - 0.45 * dt)
        self.bladder = min(100.0, self.bladder + 0.65 * dt)

        if self.utility_penalty_timer > 0.0:
            self.utility_penalty_timer = max(0.0, self.utility_penalty_timer - dt)

        self.utility_timer += dt
        if self.utility_timer >= UTILITY_INTERVAL_SEC:
            self.utility_timer -= UTILITY_INTERVAL_SEC
            self._process_utilities()

        if self.devs > 0:
            self.dev_pay_timer += dt
            if self.dev_pay_timer >= DEV_PAY_INTERVAL:
                self.dev_pay_timer -= DEV_PAY_INTERVAL
                self._process_salaries()

        self.breakdown_check_timer += dt
        if self.breakdown_check_timer >= 18.0:
            self.breakdown_check_timer = 0.0
            if random.random() < 0.25:
                self._trigger_random_breakdown()

        in_main_view = not (self.intro_cutscene.active or self.minigame.active or self.minigame.game_over)
        if self.hunger > 0.0:
            self.starve_timer = 0.0
            self.starve_warn_left = 0.0
        elif in_main_view:
            self.starve_timer += dt
            self.starve_warn_left -= dt
            if self.starve_warn_left <= 0.0:
                remaining = max(0.0, HOSPITAL_STARVE_SEC - self.starve_timer)
                self.notify(self.t("starving_hospital_warn", sec=int(math.ceil(remaining))), duration=2.6)
                self.starve_warn_left = 10.0
            if self.starve_timer >= HOSPITAL_STARVE_SEC:
                self.start_hospital()
                return

        if self.need_warn_timer > 0.0:
            self.need_warn_timer = max(0.0, self.need_warn_timer - dt)
        elif self.toast_timer <= 0.0:
            if 0.0 < self.hunger <= 20.0:
                self.notify(self.t("need_food_warn", cost=self.FOOD_COST), duration=2.2)
                self.need_warn_timer = 18.0
            elif self.bladder >= 90.0:
                self.notify(self.t("need_toilet_warn"), duration=2.2)
                self.need_warn_timer = 18.0

        self.money += self.total_income_per_sec() * dt
        if self.money > self.best_money:
            self.best_money = self.money
        self.update_guest(dt)

        self.autosave_timer += dt
        if self.autosave_timer >= 5.0:
            self.autosave_timer = 0.0
            self.save_game()

        if self.intro_cutscene.active:
            def _enter_game():
                self.minigame.start_or_resume()
                self.notify(self.t("minigame_wave_start", wave=self.minigame.wave))

            self.intro_cutscene.update(dt, _enter_game)
            return

        if self.minigame.active:
            self.minigame.update(dt, self.on_minigame_100_complete, on_game_over=self.on_minigame_game_over)
            return

        if self.minigame.game_over:
            return

        self.update_npc_comments(dt)
        self.update_tutorial()
        self.update_eggs(dt)

        mx, my = move_vec
        if self.egg_playing():
            mx = my = 0.0
            self.target_norm = None
        if mx != 0 or my != 0:
            self.move_player(mx, my, dt)
        elif self.target_norm is not None:
            tx, ty = self.target_norm
            vx = tx - self.px_norm
            vy = ty - self.py_norm
            dist = math.hypot(vx, vy)
            if dist > 0.02:
                speed = 0.46
                step = min(dist, speed * dt)
                self.px_norm += (vx / dist) * step
                self.py_norm += (vy / dist) * step
                if vx < -0.01:
                    self.facing_left = True
                elif vx > 0.01:
                    self.facing_left = False
                self.walk_anim += dt * 10.0
            else:
                self.target_norm = None

        speed_mult = (1.0 + 0.12 * self.rebirths) * self.needs_speed_factor() * self.dev_speed_factor()
        if self.work["state"] == "coding" and self.work["gadget_id"] in GADGETS:
            wg = GADGETS[self.work["gadget_id"]]
            self.work_sound_timer -= dt
            if self.work_sound_timer <= 0.0:
                play_sfx(wg["code_sound"])
                self.work_sound_timer = 0.55
            self.work["elapsed"] += dt * speed_mult
            if self.work["elapsed"] >= self.work["total"]:
                self.finish_coding_and_print()
        elif self.work["state"] == "printing" and self.work["gadget_id"] in GADGETS:
            wg = GADGETS[self.work["gadget_id"]]
            self.work_sound_timer -= dt
            if self.work_sound_timer <= 0.0:
                play_sfx(wg["print_sound"])
                self.work_sound_timer = 0.48
            self.work["elapsed"] += dt * speed_mult
            if self.work["elapsed"] >= self.work["total"]:
                self.work["state"] = "ready"
                self.work["elapsed"] = self.work["total"]
                self.work_sound_timer = 0.0
                play_sfx("ui_collect")
                self.notify(self.t("craft_ready_toast", gadget=wg["name"]))
                self.save_game()



# =================================================================== БАЗОВЫЕ ПРИМИТИВЫ
def draw_tiled_area(surf, rect, tile_surf):
    if rect.width <= 0 or rect.height <= 0:
        return
    tw, th = tile_surf.get_width(), tile_surf.get_height()
    if tw <= 0 or th <= 0:
        return
    key = (id(tile_surf), rect.width, rect.height)
    ent = TILED_CACHE.get(key)
    if ent is None or ent[0] is not tile_surf:
        big = pygame.Surface((rect.width, rect.height))
        for y in range(0, rect.height, th):
            for x in range(0, rect.width, tw):
                big.blit(tile_surf, (x, y))
        if len(TILED_CACHE) > 48:
            TILED_CACHE.clear()
        ent = (tile_surf, big)
        TILED_CACHE[key] = ent
    surf.blit(ent[1], rect.topleft)


def draw_pixel_box(surf, rect, fill_col, border_col, border_px=2):
    if fill_col is not None and len(fill_col) == 3:
        pygame.draw.rect(surf, fill_col, rect)
    pygame.draw.rect(surf, border_col, rect, border_px)


def draw_button(surf, rect, text, font_sz, bg=C_PANEL, border=C_BORDER, text_col=C_TEXT, active=False, disabled=False):
    if disabled:
        fill = (20, 22, 30)
        bcol = (52, 58, 76)
    else:
        fill = C_PANEL_HI if active else bg
        bcol = C_NEON_CYAN if active else border
    draw_pixel_box(surf, rect, fill, bcol, 2)
    inner = max(8, rect.width - 10)
    fitted = fit_font_size_for_box(text, font_sz, inner)
    if " " in str(text) and rect.height >= 34 and fitted < font_sz * 0.66:
        draw_text_block(surf, text, rect.inflate(-4, -4), text_col, int(font_sz * 0.8), min_size=10, line_gap=1)
    else:
        draw_pixel_text(surf, text, rect.centerx, rect.centery, text_col, size=font_sz, align="center", max_w=inner)


def draw_label_clamped(surf, text, cx, y, color, size, bounds):
    """Подпись, которая гарантированно остаётся внутри bounds."""
    tw = text_width(text, size)
    half = tw // 2 + 2
    cx = max(bounds.left + half, min(bounds.right - half, cx))
    draw_pixel_text(surf, text, cx, y, color, size=size, align="center", max_w=max(20, bounds.width - 4))


# =================================================================== РАСКЛАДКА
def _layout_portrait(w, h):
    pad = max(8, int(w * 0.02))
    top_h = max(38, int(h * 0.050))
    loc_h = max(36, int(h * 0.046))
    toast_h = max(34, int(h * 0.044))
    bottom_row_h = max(40, int(h * 0.054))
    gadget_h = max(38, int(h * 0.052))
    work_h = max(170, int(h * 0.215))

    bottom_reserved = toast_h + bottom_row_h + gadget_h * 2 + work_h + pad * 6
    scene_h = max(140, h - (pad + top_h + pad + loc_h + pad + bottom_reserved))

    top_bar = pygame.Rect(pad, pad, max(100, w - pad * 2), top_h)
    loc_y = top_bar.bottom + pad
    pause_w = max(92, int(w * 0.22))
    loc_area_w = max(120, w - pad * 2 - pause_w - pad)
    loc_w = max(56, (loc_area_w - pad * 2) // 3)
    loc_buttons = {
        "room": pygame.Rect(pad, loc_y, loc_w, loc_h),
        "basement": pygame.Rect(pad + loc_w + pad, loc_y, loc_w, loc_h),
        "moon": pygame.Rect(pad + (loc_w + pad) * 2, loc_y, max(56, loc_area_w - (loc_w + pad) * 2), loc_h),
    }
    btn_pause = pygame.Rect(pad + loc_area_w + pad, loc_y, pause_w, loc_h)
    scene_rect = pygame.Rect(pad, loc_y + loc_h + pad, max(100, w - pad * 2), scene_h)

    work_panel = pygame.Rect(pad, scene_rect.bottom + pad, max(100, w - pad * 2), work_h)
    lay = {
        "top_bar": top_bar, "loc_buttons": loc_buttons, "btn_pause": btn_pause,
        "scene_rect": scene_rect, "work_panel": work_panel,
    }
    _layout_work_buttons(lay, work_panel, pad)

    g_top = work_panel.bottom + pad
    g_w = max(70, (w - pad * 4) // 3)
    gadget_buttons = {}
    for idx, g_id in enumerate(GADGETS.keys()):
        col = idx % 3
        row = idx // 3
        gadget_buttons[g_id] = pygame.Rect(pad + col * (g_w + pad), g_top + row * (gadget_h + pad // 2), g_w, gadget_h)
    lay["gadget_buttons"] = gadget_buttons

    ctrl_y = g_top + (gadget_h + pad // 2) * 2 + pad // 2
    total_w = w - pad * 2
    gap = max(4, pad // 2)
    widths = [int(total_w * 0.19), int(total_w * 0.21), int(total_w * 0.21)]
    x = pad
    lay["btn_guests"] = pygame.Rect(x, ctrl_y, widths[0], bottom_row_h)
    x += widths[0] + gap
    lay["btn_team"] = pygame.Rect(x, ctrl_y, widths[1], bottom_row_h)
    x += widths[1] + gap
    lay["btn_settings"] = pygame.Rect(x, ctrl_y, widths[2], bottom_row_h)
    x += widths[2] + gap
    lay["btn_action_bottom"] = pygame.Rect(x, ctrl_y, max(80, w - pad - x), bottom_row_h)
    lay["toast_rect"] = pygame.Rect(pad, ctrl_y + bottom_row_h + pad // 2, max(100, w - pad * 2), toast_h)
    return lay


def _layout_work_buttons(lay, work_panel, pad):
    work_h = work_panel.height
    btn_h = max(36, int(work_h * 0.23))
    btn_y = work_panel.bottom - btn_h - max(8, pad // 2)
    gap = max(4, pad // 2)
    bw = max(44, (work_panel.width - gap * 6) // 5)
    x = work_panel.left + gap
    lay["btn_start_code"] = pygame.Rect(x, btn_y, bw, btn_h)
    x += bw + gap
    lay["btn_collect"] = pygame.Rect(x, btn_y, bw, btn_h)
    x += bw + gap
    lay["btn_sell"] = pygame.Rect(x, btn_y, bw, btn_h)
    x += bw + gap
    lay["btn_boost"] = pygame.Rect(x, btn_y, bw, btn_h)
    x += bw + gap
    lay["btn_repair"] = pygame.Rect(x, btn_y, max(50, work_panel.right - gap - x), btn_h)


def _layout_wide(w, h):
    """Раскладка для ПК: сцена слева, панели справа."""
    pad = max(8, min(16, int(min(w, h) * 0.02)))
    top_h = max(40, min(60, int(h * 0.07)))
    loc_h = max(38, min(54, int(h * 0.06)))
    toast_h = max(36, min(58, int(h * 0.062)))

    top_bar = pygame.Rect(pad, pad, w - pad * 2, top_h)
    loc_y = top_bar.bottom + pad
    scene_w = int((w - pad * 3) * 0.60)
    pause_w = max(96, int(scene_w * 0.20))
    loc_area_w = scene_w - pause_w - pad
    loc_w = max(56, (loc_area_w - pad * 2) // 3)
    loc_buttons = {
        "room": pygame.Rect(pad, loc_y, loc_w, loc_h),
        "basement": pygame.Rect(pad + loc_w + pad, loc_y, loc_w, loc_h),
        "moon": pygame.Rect(pad + (loc_w + pad) * 2, loc_y, max(56, loc_area_w - (loc_w + pad) * 2), loc_h),
    }
    btn_pause = pygame.Rect(pad + loc_area_w + pad, loc_y, pause_w, loc_h)
    toast_rect = pygame.Rect(pad, h - pad - toast_h, w - pad * 2, toast_h)
    scene_top = loc_y + loc_h + pad
    scene_rect = pygame.Rect(pad, scene_top, scene_w, max(140, toast_rect.top - pad - scene_top))

    rx = pad + scene_w + pad
    rw = max(200, w - rx - pad)
    r_top = loc_y
    r_bottom = toast_rect.top - pad
    content = max(300, r_bottom - r_top - pad * 3)
    work_h = max(172, int(content * 0.46))
    gad_total = int(content * 0.27)
    ctrl_total = max(80, content - work_h - gad_total)

    work_panel = pygame.Rect(rx, r_top, rw, work_h)
    lay = {
        "top_bar": top_bar, "loc_buttons": loc_buttons, "btn_pause": btn_pause,
        "scene_rect": scene_rect, "work_panel": work_panel, "toast_rect": toast_rect,
    }
    _layout_work_buttons(lay, work_panel, pad)

    g_top = work_panel.bottom + pad
    g_w = max(60, (rw - pad * 2) // 3)
    g_h = max(36, (gad_total - pad // 2) // 2)
    gadget_buttons = {}
    for idx, g_id in enumerate(GADGETS.keys()):
        col = idx % 3
        row = idx // 3
        gadget_buttons[g_id] = pygame.Rect(rx + col * (g_w + pad), g_top + row * (g_h + pad // 2), g_w, g_h)
    lay["gadget_buttons"] = gadget_buttons

    c_top = g_top + g_h * 2 + pad // 2 + pad
    c_h = max(36, (ctrl_total - pad // 2) // 2)
    half_w = (rw - pad) // 2
    lay["btn_guests"] = pygame.Rect(rx, c_top, half_w, c_h)
    lay["btn_team"] = pygame.Rect(rx + half_w + pad, c_top, rw - half_w - pad, c_h)
    lay["btn_settings"] = pygame.Rect(rx, c_top + c_h + pad // 2, half_w, c_h)
    lay["btn_action_bottom"] = pygame.Rect(rx + half_w + pad, c_top + c_h + pad // 2, rw - half_w - pad, c_h)
    return lay


def compute_layout(w, h):
    if w >= 760 and w >= h * 1.12:
        return _layout_wide(w, h)
    return _layout_portrait(w, h)


def get_active_world_rect(state, scene_rect):
    if state.location == "room":
        rw = max(140, int(scene_rect.width * 0.72))
        rh = max(120, int(scene_rect.height * 0.72))
        rx = scene_rect.left + (scene_rect.width - rw) // 2
        ry = scene_rect.top + (scene_rect.height - rh) // 2
        return pygame.Rect(rx, ry, rw, rh)
    return scene_rect


def get_stand_grid(count):
    if count <= 4:
        return 2
    if count <= 8:
        return 4
    return 5


def get_floor_top(world_rect):
    return world_rect.top + max(64, int(world_rect.height * 0.38))


def choose_sprite_scale(scene_rect, world_rect, stand_count):
    m = min(scene_rect.width, scene_rect.height)
    s = 2 if m < 300 else (3 if m < 620 else (4 if m < 880 else 5))
    cols = get_stand_grid(stand_count)
    rows = max(1, math.ceil(stand_count / float(cols)))
    area_top = get_floor_top(world_rect)
    area_h = max(56, world_rect.bottom - area_top - 8)
    while s > 2 and (area_h // rows < int(24.5 * s) or world_rect.width // cols < int(18 * s)):
        s -= 1
    return s


def get_stand_rects(state, world_rect, spr_scale=3):
    cur_stands = state.stands.get(state.location) or []
    count = len(cur_stands)
    if count <= 0:
        return []
    cols = get_stand_grid(count)
    rows = max(1, math.ceil(count / cols))
    area_top = get_floor_top(world_rect)
    area_h = max(56, world_rect.bottom - area_top - 8)
    row_h = area_h // rows
    col_w = world_rect.width // cols
    half = 8 * spr_scale
    rects = []
    for idx in range(count):
        r = idx // cols
        c = idx % cols
        cx = world_rect.left + c * col_w + col_w // 2
        cy = area_top + r * row_h + row_h // 2
        rects.append(pygame.Rect(cx - half, cy - half, half * 2, half * 2))
    return rects


def get_stand_visual_rect(sr, spr_scale):
    top = sr.centery - 8 * spr_scale - 4
    bottom = sr.centery + 2 + 16 * spr_scale
    return pygame.Rect(sr.left, top, sr.width, bottom - top)


def get_remove_cross_rect(stand_rect):
    return pygame.Rect(stand_rect.centerx - 10, stand_rect.top - 18, 20, 18)


def get_room_fridge_rect(state, world_rect, spr_scale):
    if state.location != "room":
        return pygame.Rect(0, 0, 0, 0)
    spr = get_prop_sprite("room_fridge", scale=spr_scale)
    x = world_rect.left + 6
    y = world_rect.top + max(18, int(world_rect.height * 0.24))
    return pygame.Rect(x, y, spr.get_width(), spr.get_height())


def get_room_toilet_rect(state, world_rect, spr_scale):
    if state.location != "room":
        return pygame.Rect(0, 0, 0, 0)
    spr = get_prop_sprite("room_toilet", scale=spr_scale)
    x = world_rect.left + 6
    y = max(world_rect.top + 36, world_rect.bottom - spr.get_height() - 6)
    return pygame.Rect(x, y, spr.get_width(), spr.get_height())


def get_money_printer_rect(state, world_rect, spr_scale):
    if state.location != "room":
        return pygame.Rect(0, 0, 0, 0)
    fridge_r = get_room_fridge_rect(state, world_rect, spr_scale)
    spr = get_prop_sprite("money_printer", scale=spr_scale)
    wall_h = max(44, min(max(44, world_rect.height - 40), int(world_rect.height * 0.34)))
    desk_y = world_rect.top + wall_h - 6
    pc_spr = get_prop_sprite("room_pc", scale=spr_scale)
    pr_spr = get_prop_sprite("room_printer_pizza", scale=spr_scale)
    desk_w = min(max(64, world_rect.width // 3), pc_spr.get_width() + pr_spr.get_width() + 14)
    desk_x = world_rect.right - desk_w - 6
    pr_x = world_rect.right - pc_spr.get_width() - pr_spr.get_width() - 8
    right_bound = pr_x if pr_x > fridge_r.right + 4 else desk_x
    left_bound = fridge_r.right + 6
    mid_x = (left_bound + right_bound) // 2
    x = max(left_bound, min(right_bound - spr.get_width(), mid_x - spr.get_width() // 2))
    y = max(world_rect.top + 20, min(desk_y - spr.get_height() - 2, world_rect.top + wall_h - spr.get_height() - 8))
    return pygame.Rect(x, y, spr.get_width(), spr.get_height())


def get_room_wall_h(world_rect):
    return max(44, min(max(44, world_rect.height - 40), int(world_rect.height * 0.34)))


def get_room_pc_rect(state, world_rect, spr_scale):
    if state.location != "room":
        return pygame.Rect(0, 0, 0, 0)
    pc = get_prop_sprite("room_pc", scale=spr_scale)
    desk_y = world_rect.top + get_room_wall_h(world_rect) - 6
    return pygame.Rect(world_rect.right - pc.get_width() - 6, desk_y - pc.get_height() + 1, pc.get_width(), pc.get_height())


def get_room_window_rect(state, world_rect, spr_scale):
    if state.location != "room":
        return pygame.Rect(0, 0, 0, 0)
    pr = get_money_printer_rect(state, world_rect, spr_scale)
    win = get_prop_sprite("window", scale=spr_scale)
    return pygame.Rect(pr.left, world_rect.top + 4, win.get_width(), win.get_height())


def get_nightstand_rect(state, world_rect, spr_scale):
    """Тумбочка стоит под столом с компьютером."""
    if state.location != "room":
        return pygame.Rect(0, 0, 0, 0)
    size = 16 * spr_scale
    return pygame.Rect(world_rect.right - size - 4, world_rect.top + get_room_wall_h(world_rect) + 1, size, size)


def get_nightstand_sprite(scale, open_drawer=False):
    key = ("nightstand", scale, open_drawer)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]
    top = "..kkkkkkkkkkkk.."
    face = "..kwwwwwwwwwwk.."
    face = "..kwwwwwwwwwwk.."
    knob = "..kwwwwmmwwwwk.."
    sep = "..kkkkkkkkkkkk.."
    inside = "..kxxxxxxxxxxk.."
    grid = [
        "................",
        "................",
        top,
        "..klllllllllllk..".replace("..klllllllllllk..", "..kllllllllllk.."),
        "..kddddddddddk..",
        inside if open_drawer else face,
        inside if open_drawer else knob,
        knob if open_drawer else face,
        sep,
        face, knob, face,
        sep,
        "..kk........kk..",
        "..kk........kk..",
        "................",
    ]
    grid = [r.ljust(16, ".")[:16] for r in grid]
    pal = {"k": (58, 38, 28), "w": (150, 100, 64), "l": (196, 146, 94), "d": (108, 70, 44),
           "m": (232, 202, 92), "x": (26, 18, 14)}
    surf = make_sprite_from_grid(grid, pal, scale)
    SPRITE_CACHE[key] = surf
    return surf


def get_blade_sprite(scale):
    key = ("blade", scale)
    if key in SPRITE_CACHE:
        return SPRITE_CACHE[key]
    grid = ["kkkkkkkk", "kssssssk", "kskkkksk", "kssssssk", "kkkkkkkk"]
    surf = make_sprite_from_grid(grid, {"k": (70, 76, 92), "s": (200, 208, 224)}, max(1, scale - 1))
    SPRITE_CACHE[key] = surf
    return surf


def get_scene_prop_rects(state, world_rect, spr_scale):
    """Прямоугольники декора на полу — чтобы NPC не вставал поверх них."""
    size = 16 * spr_scale
    rects = []
    if state.location == "room":
        rects += [get_room_fridge_rect(state, world_rect, spr_scale), get_room_toilet_rect(state, world_rect, spr_scale),
                  get_nightstand_rect(state, world_rect, spr_scale)]
    elif state.location == "basement":
        rects.append(pygame.Rect(world_rect.left + 10, world_rect.bottom - size - 6, size, size))
    else:
        rects.append(pygame.Rect(world_rect.left + 10, world_rect.bottom - size - 6, size, size))
        rects.append(pygame.Rect(world_rect.right - size - 18, world_rect.bottom - size - 8, size, size))
    return rects


NPC_POS_CACHE = {}


def get_npc_rect(state, world_rect, spr_scale, stand_rects):
    """Ставит NPC в свободное место пола, где он не перекрывает стенды и декор."""
    size = 16 * spr_scale
    key = (state.location, tuple(world_rect), spr_scale, len(stand_rects))
    cached = NPC_POS_CACHE.get(key)
    if cached is not None:
        return pygame.Rect(cached[0], cached[1], size, size)

    avoid = [get_stand_visual_rect(sr, spr_scale).inflate(10, 10) for sr in stand_rects]
    avoid += [r.inflate(6, 6) for r in get_scene_prop_rects(state, world_rect, spr_scale)]

    floor_top = get_floor_top(world_rect)
    x_min = world_rect.left + 4
    x_max = world_rect.right - size - 4
    y_min = floor_top
    y_max = world_rect.bottom - size - 2
    step = max(6, size // 4)
    best = None
    best_score = None
    y = y_max
    while y >= y_min:
        x = x_max
        while x >= x_min:
            r = pygame.Rect(x, y, size, size)
            overlap = 0
            for a in avoid:
                clip = r.clip(a)
                overlap += clip.width * clip.height
            dist = (world_rect.right - r.right) + (world_rect.bottom - r.bottom)
            score = overlap * 40 + dist
            if best_score is None or score < best_score:
                best_score = score
                best = (x, y)
            x -= step
        y -= step
    if best is None:
        best = (max(x_min, x_max), max(y_min, y_max))
    if len(NPC_POS_CACHE) > 64:
        NPC_POS_CACHE.clear()
    NPC_POS_CACHE[key] = best
    return pygame.Rect(best[0], best[1], size, size)



# =================================================================== ПЛАШКИ НАД ПЕРСОНАЖАМИ
def draw_name_tag_above_player(surf, name, center_x, top_y, font_sm, bubble_text="", bubble_col=C_WARN):
    clean = (name or "Lymo").strip()[:24] or "Lymo"
    clip = surf.get_clip() or surf.get_rect()
    tag_size = max(13, min(26, int(font_sm * 0.66)))
    sp = get_letter_spacing(tag_size)
    s, rw, rh = get_text_surface(clean, (192, 202, 224), tag_size, sp, False)
    pw, ph = rw + 8, rh + 4
    bx = int(max(clip.left + 2, min(clip.right - pw - 2, center_x - pw // 2)))
    by = int(max(clip.top + 2, top_y - ph - 3))
    bg = pygame.Surface((pw, ph), pygame.SRCALPHA)
    bg.fill((14, 16, 22, 150))
    surf.blit(bg, (bx, by))
    pygame.draw.rect(surf, (80, 92, 122), (bx, by, pw, ph), 1)
    surf.blit(s, (bx + 4, by + 2))

    if bubble_text:
        max_w = max(80, min(int(clip.width * 0.62), 300))
        lines = wrap_text(bubble_text, tag_size, max_w - 12)
        lines = lines[:4]
        lh = rh + 1
        bw = max(text_width(l, tag_size) for l in lines) + 14
        bh = lh * len(lines) + 8
        bbx = int(max(clip.left + 2, min(clip.right - bw - 2, center_x - bw // 2)))
        bby = int(max(clip.top + 2, by - bh - 6))
        bbg = pygame.Surface((bw, bh), pygame.SRCALPHA)
        bbg.fill((18, 16, 28, 235))
        surf.blit(bbg, (bbx, bby))
        pygame.draw.rect(surf, bubble_col, (bbx, bby, bw, bh), 1)
        yy = bby + 4
        for ln in lines:
            ls, _, _ = get_text_surface(ln, tuple(bubble_col), tag_size, sp, False)
            surf.blit(ls, (bbx + 7, yy))
            yy += lh


def draw_transition_overlay(surf, transition, w, h, fonts):
    if not transition.active:
        return
    alpha = transition.get_alpha()
    if alpha <= 0:
        return
    blit_fade(surf, w, h, (10, 12, 20), alpha)
    p = min(1.0, transition.elapsed / max(0.01, transition.duration))
    bar_h = max(4, int(6 * (1.0 - abs(p * 2.0 - 1.0))))
    pygame.draw.rect(surf, transition.color, (0, h // 2 - bar_h // 2, int(w * p), bar_h))
    if transition.label:
        _, f_md, _ = fonts
        draw_pixel_text(surf, transition.label, w // 2, h // 2 - 24, transition.color, size=f_md,
                        align="center", max_w=max(20, w - 24))


# =================================================================== ФОН СЦЕНЫ
def draw_scene_background(surf, state, scene_rect, world_rect, spr_scale):
    loc = state.location
    k = spr_scale / 3.0
    phase = (pygame.time.get_ticks() // 350) % 2
    eq_fault = int(state.equip_broken.get(loc, 0)) > 0
    lab = max(12, int(14 * max(1.0, k)))

    if loc == "room":
        draw_tiled_area(surf, scene_rect, get_tile_texture("void_space", scale=spr_scale))
        wall_h = max(44, min(max(44, world_rect.height - 40), int(world_rect.height * 0.34)))
        wall_rect = pygame.Rect(world_rect.left, world_rect.top, world_rect.width, wall_h)
        floor_rect = pygame.Rect(world_rect.left, world_rect.top + wall_h, world_rect.width,
                                 max(20, world_rect.height - wall_h))
        draw_tiled_area(surf, wall_rect, get_tile_texture("room_wall", scale=spr_scale))
        draw_tiled_area(surf, floor_rect, get_tile_texture("room_floor", scale=spr_scale))

        rug_w = max(72, int(world_rect.width * 0.38))
        rug_h = max(32, int(floor_rect.height * 0.22))
        rug_x = world_rect.left + (world_rect.width - rug_w) // 2
        rug_y = floor_rect.top + (floor_rect.height - rug_h) // 2
        pygame.draw.rect(surf, (132, 68, 72), (rug_x, rug_y, rug_w, rug_h))
        pygame.draw.rect(surf, (176, 128, 96), (rug_x + 3, rug_y + 3, max(4, rug_w - 6), max(4, rug_h - 6)), 2)

        fridge_r = get_room_fridge_rect(state, world_rect, spr_scale)
        toilet_r = get_room_toilet_rect(state, world_rect, spr_scale)
        printer_r = get_money_printer_rect(state, world_rect, spr_scale)
        surf.blit(get_prop_sprite("room_fridge", scale=spr_scale), fridge_r.topleft)
        surf.blit(get_prop_sprite("room_toilet", scale=spr_scale), toilet_r.topleft)
        surf.blit(get_prop_sprite("money_printer", phase=phase, scale=spr_scale), printer_r.topleft)
        pygame.draw.rect(surf, C_MONEY, fridge_r, 1)
        pygame.draw.rect(surf, C_NEON_CYAN, toilet_r, 1)
        pygame.draw.rect(surf, C_RED, printer_r, 1)
        draw_label_clamped(surf, f"{state.t('lbl_food')} -${state.FOOD_COST}", fridge_r.centerx, fridge_r.top - 9,
                           C_MONEY, lab, scene_rect)
        draw_label_clamped(surf, state.t("lbl_toilet"), toilet_r.centerx, toilet_r.top - 9, C_NEON_CYAN, lab, scene_rect)
        draw_label_clamped(surf, state.t("lbl_printer"), printer_r.centerx, printer_r.top - 9, C_RED, lab, scene_rect)

        desk_y = world_rect.top + wall_h - 6
        pc_spr = get_prop_sprite("room_pc", phase=phase, scale=spr_scale)
        pr_spr = get_prop_sprite("room_printer_pizza", phase=phase, scale=spr_scale)
        desk_w = min(max(64, world_rect.width // 3), pc_spr.get_width() + pr_spr.get_width() + 14)
        desk_x = world_rect.right - desk_w - 6
        pygame.draw.rect(surf, (95, 76, 58), (desk_x, desk_y, desk_w, 6))
        surf.blit(pc_spr, (world_rect.right - pc_spr.get_width() - 6, desk_y - pc_spr.get_height() + 1))
        pr_x = world_rect.right - pc_spr.get_width() - pr_spr.get_width() - 8
        if pr_x > fridge_r.right + 4:
            surf.blit(pr_spr, (pr_x, desk_y - pr_spr.get_height() + 1))

        ns_open = state.egg_playing() and 0.3 <= state.egg["t"] < 3.6
        ns_r = get_nightstand_rect(state, world_rect, spr_scale)
        surf.blit(get_nightstand_sprite(spr_scale, ns_open), ns_r.topleft)

        win_spr = get_prop_sprite("window", scale=spr_scale)
        win_x = printer_r.left
        if win_x + win_spr.get_width() < pr_x - 4 and win_x > fridge_r.right + 4:
            surf.blit(win_spr, (win_x, world_rect.top + 4))

        if eq_fault:
            draw_label_clamped(surf, f"! ${state.equip_broken[loc]}", world_rect.right - 44,
                               desk_y - pc_spr.get_height() - 10, C_RED, lab, scene_rect)
        pygame.draw.rect(surf, (130, 112, 92), world_rect, 2)

    elif loc == "basement":
        wall_h = max(60, min(max(60, world_rect.height - 40), int(world_rect.height * 0.36)))
        wall_rect = pygame.Rect(world_rect.left, world_rect.top, world_rect.width, wall_h)
        floor_rect = pygame.Rect(world_rect.left, world_rect.top + wall_h, world_rect.width,
                                 max(20, world_rect.height - wall_h))
        draw_tiled_area(surf, wall_rect, get_tile_texture("basement_wall", scale=spr_scale))
        draw_tiled_area(surf, floor_rect, get_tile_texture("basement_floor", scale=spr_scale))
        surf.blit(get_prop_sprite("neon_sign", phase=phase, scale=spr_scale), (world_rect.left + 12, world_rect.top + 6))
        rack_spr = get_prop_sprite("basement_rack", phase=phase, scale=spr_scale)
        surf.blit(rack_spr, (world_rect.left + 10, world_rect.bottom - rack_spr.get_height() - 6))

        desk_y = world_rect.top + wall_h - 6
        dw = int(134 * k)
        pygame.draw.rect(surf, (32, 24, 54), (world_rect.right - dw - 10, desk_y, dw, 6))
        pygame.draw.rect(surf, C_NEON_PINK, (world_rect.right - dw - 10, desk_y, dw, 6), 1)
        b_pc = get_prop_sprite("basement_pc", phase=phase, scale=spr_scale)
        b_pr = get_prop_sprite("basement_printer", phase=phase, scale=spr_scale)
        surf.blit(b_pc, (world_rect.right - b_pc.get_width() - 8, desk_y - b_pc.get_height() + 1))
        surf.blit(b_pr, (world_rect.right - b_pc.get_width() - b_pr.get_width() - 8, desk_y - b_pr.get_height() + 1))
        if eq_fault:
            draw_label_clamped(surf, f"! ${state.equip_broken[loc]}", world_rect.right - 56,
                               desk_y - b_pc.get_height() - 10, C_RED, lab, scene_rect)
    else:
        draw_tiled_area(surf, world_rect, get_tile_texture("moon_surface", scale=spr_scale))
        space_h = max(36, min(max(36, world_rect.height - 48), int(world_rect.height * 0.20)))
        pygame.draw.rect(surf, (8, 10, 20), (world_rect.left, world_rect.top, world_rect.width, space_h))
        px_step = max(2, spr_scale)
        for i in range(10):
            sx = world_rect.left + int((i + 0.5) * world_rect.width / 10)
            sy = world_rect.top + 6 + (i * 9) % max(8, space_h - 12)
            pygame.draw.rect(surf, (235, 240, 255), (sx, sy, px_step, px_step))
        earth_spr = get_prop_sprite("earth", scale=max(2, spr_scale - 1))
        surf.blit(earth_spr, (world_rect.right - earth_spr.get_width() - 10, world_rect.top + 4))

        m_pc = get_prop_sprite("moon_pc", phase=phase, scale=spr_scale)
        m_pr = get_prop_sprite("moon_printer_rock", phase=phase, scale=spr_scale)
        eq_top = world_rect.top + space_h + 10
        eq_x = world_rect.left + 12
        desk_w = m_pc.get_width() + m_pr.get_width() + 12
        desk_y = eq_top + max(m_pc.get_height(), m_pr.get_height()) - 2
        pygame.draw.rect(surf, (58, 64, 78), (eq_x - 2, desk_y, desk_w, 6))
        pygame.draw.rect(surf, C_NEON_CYAN, (eq_x - 2, desk_y, desk_w, 6), 1)
        surf.blit(m_pc, (eq_x, eq_top))
        surf.blit(m_pr, (eq_x + m_pc.get_width() + 6, eq_top + 2))
        if eq_fault:
            draw_label_clamped(surf, f"! ${state.equip_broken[loc]}", eq_x + 36, eq_top - 10, C_RED, lab, scene_rect)
        solar_spr = get_prop_sprite("moon_solar", scale=spr_scale)
        surf.blit(solar_spr, (world_rect.left + 10, world_rect.bottom - solar_spr.get_height() - 6))
        crater_spr = get_prop_sprite("crater", scale=max(2, spr_scale - 1))
        surf.blit(crater_spr, (world_rect.right - crater_spr.get_width() - 18,
                               world_rect.bottom - crater_spr.get_height() - 8))


# =================================================================== ЗВЁЗДНЫЙ ФОН
def draw_starfield(surf, w, h, speed=1.0, count=40):
    t = pygame.time.get_ticks()
    for i in range(count):
        sx = (i * 73 + int(t * 0.02 * speed * (1 + i % 3))) % max(1, w)
        sy = (i * 137 + int(t * 0.01 * speed * (1 + i % 2))) % max(1, h)
        c = 120 + (i * 37) % 120
        sz = 2 + (i % 3 == 0)
        pygame.draw.rect(surf, (c, c, min(255, c + 30)), (sx, sy, sz, sz))


LOGO_CACHE = {}


def get_logo(size):
    """Логотип КОМПАНИИ Lymo на сером градиенте (запасные варианты, если файла нет)."""
    size = max(16, int(size))
    key = ("company", size)
    s = LOGO_CACHE.get(key)
    if s is None:
        if BRAND_CARD is not None:
            s = pygame.transform.smoothscale(BRAND_CARD, (size, size))
        elif BRAND_LOGO is not None:
            s = pygame.Surface((size, size), pygame.SRCALPHA)
            for y in range(size):
                t = y / float(max(1, size - 1))
                c = (int(112 + 114 * t), int(116 + 112 * t), int(124 + 108 * t))
                pygame.draw.line(s, c, (0, y), (size, y))
            mask = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=int(size * 0.2))
            s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            bw, bh = BRAND_LOGO.get_size()
            k = (size * 0.66) / float(max(bw, bh))
            mark = pygame.transform.smoothscale(BRAND_LOGO, (max(1, int(bw * k)), max(1, int(bh * k))))
            s.blit(mark, ((size - mark.get_width()) // 2, (size - mark.get_height()) // 2))
        else:
            s = render_lymo_logo(max(16, size // 16 * 16))
        if len(LOGO_CACHE) > 40:
            LOGO_CACHE.clear()
        LOGO_CACHE[key] = s
    return s


def get_game_icon(size):
    """Иконка самой игры (пиксель-арт ракета над Луной)."""
    size = max(16, int(size))
    key = ("game", size)
    s = LOGO_CACHE.get(key)
    if s is None:
        if GAME_ICON_IMG is not None:
            s = pygame.transform.scale(GAME_ICON_IMG, (size, size))
        else:
            s = get_logo(size)
        if len(LOGO_CACHE) > 40:
            LOGO_CACHE.clear()
        LOGO_CACHE[key] = s
    return s


# =================================================================== ЗАГРУЗКА / МЕНЮ / ЗАСТАВКА
def draw_loading_screen(surf, state, loading, w, h, fonts):
    f_sm, f_md, f_lg = fonts
    surf.fill((10, 12, 20))
    draw_starfield(surf, w, h, 0.6, 50)
    size = max(96, min(220, int(min(w, h) * 0.30)))
    logo = get_logo(size)
    bob = int(math.sin(loading.elapsed * 3.0) * 5)
    cx = w // 2
    top = int(h * 0.20) + bob
    glow = pygame.Surface((logo.get_width() + 40, logo.get_height() + 40), pygame.SRCALPHA)
    a = 18 + int(14 * (1 + math.sin(loading.elapsed * 4.0)))
    pygame.draw.rect(glow, (45, 235, 255, a), glow.get_rect(), border_radius=18)
    surf.blit(glow, (cx - glow.get_width() // 2, top - 20))
    surf.blit(logo, (cx - logo.get_width() // 2, top))
    ty = top + logo.get_height() + 56
    draw_pixel_text(surf, "LYMO", cx, ty, C_NEON_CYAN, size=int(f_lg * 1.5), align="center", max_w=w - 30)
    draw_pixel_text(surf, "FROM ROOM TO MOON", cx, ty + int(f_lg * 1.1), C_NEON_PINK, size=f_sm,
                    align="center", max_w=w - 30)

    bw = min(int(w * 0.7), 440)
    bar = pygame.Rect(cx - bw // 2, int(h * 0.78), bw, 16)
    draw_pixel_box(surf, bar, (16, 18, 26), C_BORDER, 2)
    fill = int((bar.width - 4) * loading.progress())
    if fill > 0:
        pygame.draw.rect(surf, C_NEON_CYAN, (bar.left + 2, bar.top + 2, fill, bar.height - 4))
    draw_pixel_text(surf, state.t("loading"), cx, bar.bottom + 20, C_TEXT, size=f_sm, align="center", max_w=w - 30)
    tip = state.t(f"loading_tip_{loading.tip_idx}")
    draw_text_block(surf, tip, pygame.Rect(cx - bw // 2, bar.bottom + 38, bw, 54), C_MUTED, f_sm, min_size=11)
    draw_pixel_text(surf, "Made by Lymo", cx, h - 22, C_MUTED, size=int(f_sm * 0.8), align="center", max_w=w - 20)


def get_menu_rects(w, h):
    bw = max(180, min(int(w * 0.8), 380))
    bh = max(38, min(54, int(h * 0.062)))
    gap = max(8, int(bh * 0.22))
    n = 5
    total = n * bh + (n - 1) * gap
    start_y = min(h - total - 44, int(h * 0.46))
    start_y = max(start_y, int(h * 0.36))
    x = (w - bw) // 2
    keys = ["continue", "new", "settings", "about", "quit"]
    return {k: pygame.Rect(x, start_y + i * (bh + gap), bw, bh) for i, k in enumerate(keys)}


def draw_menu_screen(surf, state, app, w, h, fonts):
    f_sm, f_md, f_lg = fonts
    draw_tiled_area(surf, pygame.Rect(0, 0, w, h), get_tile_texture("void_space", scale=3))
    blit_fade(surf, w, h, (6, 8, 16), 120)
    draw_starfield(surf, w, h, 1.0, 55)
    t = pygame.time.get_ticks() / 1000.0
    rects = get_menu_rects(w, h)
    cx = w // 2

    # лунная полоса и персонажи внизу
    ground_h = max(50, int(h * 0.12))
    ground = pygame.Rect(0, h - ground_h, w, ground_h)
    draw_tiled_area(surf, ground, get_tile_texture("moon_surface", scale=3))
    pygame.draw.rect(surf, C_NEON_CYAN, (0, ground.top, w, 2))
    spr_s = 3 if min(w, h) < 800 else 4
    ship = get_ship_sprite(scale=spr_s + 1)
    sx = int((t * 40) % (w + ship.get_width() * 2)) - ship.get_width()
    surf.blit(ship, (sx, int(h * 0.18 + math.sin(t * 2) * 8)))
    pl = get_player_sprite(frame=int(t * 6), scale=spr_s, player_name=state.player_name)
    surf.blit(pl, (int(w * 0.12), ground.top - pl.get_height() + 10))
    npc = get_character_sprite("npc", frame=int(t * 4), scale=spr_s, gender="male")
    surf.blit(flipped(npc), (int(w * 0.88) - npc.get_width(), ground.top - npc.get_height() + 10))

    logo_size = max(64, min(128, int(h * 0.14)))
    logo = get_game_icon(logo_size)
    top = max(10, int(h * 0.04))
    surf.blit(logo, (cx - logo.get_width() // 2, top + int(math.sin(t * 2.2) * 3)))
    ty = top + logo.get_height() + 34
    draw_pixel_text(surf, "LYMO", cx, ty, C_NEON_CYAN, size=int(f_lg * 1.3), align="center", max_w=w - 30)
    draw_pixel_text(surf, "FROM ROOM TO MOON", cx, ty + int(f_lg * 0.95), C_NEON_PINK, size=f_sm,
                    align="center", max_w=w - 30)

    # рекорд и сохранение
    info = pygame.Rect(rects["continue"].left, int(ty + f_lg * 1.5), rects["continue"].width, max(44, int(f_sm * 2.4)))
    if info.bottom < rects["continue"].top - 4:
        draw_pixel_box(surf, info, (20, 24, 36), C_BORDER, 2)
        rec = state.t("menu_record", val=f"{state.best_money:,.0f}")
        draw_pixel_text(surf, rec, info.centerx, info.top + info.height // 3, C_MONEY, size=f_sm, align="center",
                        max_w=info.width - 10)
        if state.name_chosen:
            si = state.t("menu_save_info", name=state.player_name, money=f"{state.money:,.0f}", reb=state.rebirths)
            col = C_MUTED
        else:
            si = state.t("menu_no_save")
            col = C_MUTED
        draw_pixel_text(surf, si, info.centerx, info.top + info.height * 2 // 3 + 2, col, size=int(f_sm * 0.8),
                        align="center", max_w=info.width - 10)

    can_continue = bool(state.name_chosen)
    draw_button(surf, rects["continue"], state.t("menu_continue"), f_md, border=C_OK if can_continue else C_BORDER,
                text_col=C_OK if can_continue else C_MUTED, active=can_continue, disabled=not can_continue)
    draw_button(surf, rects["new"], state.t("menu_new"), f_md, border=C_NEON_PINK, text_col=C_NEON_PINK)
    draw_button(surf, rects["settings"], state.t("menu_settings"), f_md)
    draw_button(surf, rects["about"], state.t("menu_about"), f_md)
    draw_button(surf, rects["quit"], state.t("menu_quit"), f_md, border=C_RED, text_col=C_RED)
    foot = f"Made by Lymo  •  v{GAME_VERSION}"
    fsz = int(f_sm * 0.75)
    ftw = text_width(foot, fsz)
    cl = get_logo(24)
    surf.blit(cl, (cx - ftw // 2 - 32, h - 14 - cl.get_height() // 2))
    draw_pixel_text(surf, foot, cx + 14, h - 14, C_TEXT, size=fsz, align="center", max_w=w - 70)
    return rects


def draw_splash_screen(surf, state, splash, w, h, fonts):
    f_sm, f_md, f_lg = fonts
    surf.fill((4, 5, 10))
    draw_starfield(surf, w, h, 0.4, 40)
    t = splash.elapsed
    cx = w // 2
    logo = get_logo(max(48, int(min(w, h) * 0.12)))
    la = max(0, min(255, int(255 * min(1.0, t / 0.8))))
    lg = logo.copy()
    lg.set_alpha(la)
    surf.blit(lg, (cx - lg.get_width() // 2, int(h * 0.14)))

    def fade(start, dur=0.6):
        return max(0.0, min(1.0, (t - start) / dur))

    def col(c, f):
        return tuple(int(v * f) for v in c)

    draw_pixel_text(surf, state.t("splash_chapter"), cx, int(h * 0.38), col(C_MUTED, fade(0.5)), size=f_md,
                    align="center", max_w=w - 30)
    title = state.t("splash_title")
    typed = int(len(title) * max(0.0, min(1.0, (t - 1.2) / 1.5)))
    shown = title[:typed]
    if shown:
        draw_pixel_text(surf, shown, cx, int(h * 0.48), C_NEON_CYAN, size=int(f_lg * 1.5), align="center",
                        max_w=w - 30)
    sub = state.t("splash_sub")
    draw_text_block(surf, sub, pygame.Rect(int(w * 0.08), int(h * 0.58), int(w * 0.84), int(h * 0.14)),
                    col(C_TEXT, fade(3.0)), f_md, min_size=12)
    draw_pixel_text(surf, state.player_name, cx, int(h * 0.76), col(C_NEON_PINK, fade(3.4)), size=f_md,
                    align="center", max_w=w - 30)
    if t > 1.0:
        draw_pixel_text(surf, state.t("splash_skip"), cx, h - 26, col(C_MUTED, 0.6), size=int(f_sm * 0.75),
                        align="center", max_w=w - 20)
    blit_fade(surf, w, h, (0, 0, 0), splash.fade_alpha())


# =================================================================== БОЛЬНИЦА
def draw_hospital_screen(surf, state, w, h, fonts):
    f_sm, f_md, f_lg = fonts
    hs = state.hospital
    t = hs.elapsed
    u = max(0.7, min(w, h) / 600.0)
    s = 3 if min(w, h) < 800 else 4
    blink = (pygame.time.get_ticks() // 160) % 2

    if not hs.in_ward():
        surf.fill((14, 18, 36))
        draw_starfield(surf, w, int(h * 0.55), 0.3, 40)
        road = pygame.Rect(0, int(h * 0.66), w, h - int(h * 0.66))
        pygame.draw.rect(surf, (40, 42, 52), road)
        for x in range(0, w, int(60 * u)):
            pygame.draw.rect(surf, (210, 210, 120), (x, road.top + road.height // 2, int(30 * u), 4))
        # дом игрока
        house = pygame.Rect(int(w * 0.04), int(h * 0.36), int(w * 0.22), int(h * 0.30))
        pygame.draw.rect(surf, (70, 56, 60), house)
        pygame.draw.polygon(surf, (110, 54, 54), [(house.left - 8, house.top), (house.right + 8, house.top), (house.centerx, house.top - int(50 * u))])
        pygame.draw.rect(surf, (255, 214, 120), (house.centerx - int(14 * u), house.top + int(20 * u), int(28 * u), int(28 * u)))
        pygame.draw.rect(surf, (50, 36, 30), (house.centerx - int(12 * u), house.bottom - int(40 * u), int(24 * u), int(40 * u)))
        # скорая
        aw, ah = int(150 * u), int(72 * u)
        arrive = min(1.0, t / 1.8)
        leave = max(0.0, (t - 2.3) / 1.0)
        ax = int(-aw + (w * 0.50 + aw) * (1 - (1 - arrive) ** 2)) + int(leave * w * 0.7)
        ay = road.top - ah + int(30 * u)
        body = pygame.Rect(ax, ay, aw, ah)
        pygame.draw.rect(surf, (240, 240, 245), body)
        pygame.draw.rect(surf, (200, 40, 50), (ax, ay + ah // 2, aw, int(8 * u)))
        pygame.draw.rect(surf, (150, 190, 230), (ax + int(aw * 0.68), ay + int(8 * u), int(aw * 0.26), int(22 * u)))
        cross_c = (ax + int(aw * 0.32), ay + int(ah * 0.30))
        pygame.draw.rect(surf, (210, 30, 40), (cross_c[0] - int(4 * u), cross_c[1] - int(12 * u), int(8 * u), int(24 * u)))
        pygame.draw.rect(surf, (210, 30, 40), (cross_c[0] - int(12 * u), cross_c[1] - int(4 * u), int(24 * u), int(8 * u)))
        for wx in (ax + int(aw * 0.2), ax + int(aw * 0.78)):
            pygame.draw.circle(surf, (20, 20, 24), (wx, ay + ah), int(12 * u))
            pygame.draw.circle(surf, (120, 120, 130), (wx, ay + ah), int(5 * u))
        l1 = (255, 60, 60) if blink else (90, 20, 20)
        l2 = (70, 120, 255) if not blink else (20, 30, 90)
        pygame.draw.rect(surf, l1, (ax + int(aw * 0.35), ay - int(10 * u), int(18 * u), int(10 * u)))
        pygame.draw.rect(surf, l2, (ax + int(aw * 0.35) + int(22 * u), ay - int(10 * u), int(18 * u), int(10 * u)))
        if t < 3.4:
            glow = pygame.Surface((int(120 * u), int(120 * u)), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 60, 60, 60) if blink else (70, 120, 255, 60), (glow.get_width() // 2, glow.get_height() // 2), glow.get_width() // 2)
            surf.blit(glow, (ax + aw // 2 - glow.get_width() // 2, ay - glow.get_height() // 2))
        # игрок идёт к скорой и исчезает
        pl = get_player_sprite(frame=int(t * 8), scale=s, player_name=hs.name)
        walk = max(0.0, min(1.0, (t - 1.6) / 0.8))
        px = int(house.centerx + (cross_c[0] - house.centerx) * walk)
        py = road.top - pl.get_height() // 2 + int(10 * u)
        if walk < 1.0:
            draw_name_tag_above_player(surf, hs.name, px, py - pl.get_height() // 2, f_sm)
            surf.blit(pl, (px - pl.get_width() // 2, py - pl.get_height() // 2))
        draw_text_block(surf, state.t("hosp_arrive", name=hs.name), pygame.Rect(int(w * 0.06), int(h * 0.06), int(w * 0.88), int(h * 0.16)),
                        C_WARN, f_md, min_size=12)
    else:
        surf.fill((196, 226, 226))
        pygame.draw.rect(surf, (150, 190, 192), (0, int(h * 0.62), w, h - int(h * 0.62)))
        pygame.draw.rect(surf, (120, 170, 176), (0, int(h * 0.62), w, 4))
        # кровать
        bw_, bh_ = int(w * 0.50), int(70 * u)
        bed = pygame.Rect(int(w * 0.22), int(h * 0.50), bw_, bh_)
        pygame.draw.rect(surf, (90, 96, 110), (bed.left, bed.bottom, int(8 * u), int(40 * u)))
        pygame.draw.rect(surf, (90, 96, 110), (bed.right - int(8 * u), bed.bottom, int(8 * u), int(40 * u)))
        pygame.draw.rect(surf, (245, 245, 250), bed)
        pygame.draw.rect(surf, (120, 160, 220), (bed.left + int(bw_ * 0.30), bed.top, int(bw_ * 0.70), bed.height))
        pygame.draw.rect(surf, (255, 255, 255), (bed.left + int(6 * u), bed.top + int(6 * u), int(bw_ * 0.18), int(22 * u)))
        pl = pygame.transform.rotate(get_player_sprite(frame=0, scale=s, player_name=hs.name), 90)
        surf.blit(pl, (bed.left + int(bw_ * 0.05), bed.top - pl.get_height() + int(26 * u)))
        # капельница
        ix = bed.right + int(30 * u)
        pygame.draw.rect(surf, (110, 110, 120), (ix, int(h * 0.26), int(5 * u), int(h * 0.34)))
        pygame.draw.rect(surf, (170, 220, 250), (ix - int(12 * u), int(h * 0.26), int(30 * u), int(44 * u)))
        drip = int((t * 40) % int(30 * u))
        pygame.draw.rect(surf, (170, 220, 250), (ix + int(1 * u), int(h * 0.26) + int(44 * u) + drip, 3, 5))
        # монитор
        mon = pygame.Rect(int(w * 0.62), int(h * 0.22), int(150 * u), int(90 * u))
        pygame.draw.rect(surf, (20, 24, 30), mon)
        pygame.draw.rect(surf, (90, 96, 110), mon, 3)
        pts = []
        for i in range(mon.width - 12):
            ph = ((i + t * 80) % 60) / 60.0
            yv = -int(30 * u) if 0.40 < ph < 0.46 else (int(14 * u) if 0.46 <= ph < 0.52 else 0)
            pts.append((mon.left + 6 + i, mon.centery + yv))
        if len(pts) > 1:
            pygame.draw.lines(surf, C_OK, False, pts, 2)
        # врач
        doc = get_character_sprite("guest_anton", frame=int(t * 3), scale=s, gender="male")
        dx, dy = int(w * 0.14), int(h * 0.62) - doc.get_height() + int(10 * u)
        surf.blit(doc, (dx, dy))
        if t > 4.6:
            draw_name_tag_above_player(surf, "Dr.", dx + doc.get_width() // 2, dy, f_sm, bubble_text=state.t("hosp_doc"), bubble_col=(40, 120, 90))
        draw_text_block(surf, state.t("hosp_ward"), pygame.Rect(int(w * 0.06), int(h * 0.05), int(w * 0.88), int(h * 0.14)),
                        (30, 60, 70), f_md, min_size=12, shadow=False)
        if t > hs.CHARGE_T:
            fee = hs.paid if hs.charged else HOSPITAL_FEE
            rise = min(1.0, (t - hs.CHARGE_T) / 0.6)
            by = int(h * 0.80 - 20 * rise)
            box = pygame.Rect(int(w * 0.12), by, int(w * 0.76), max(44, int(f_md * 1.8)))
            draw_pixel_box(surf, box, (60, 20, 26), C_RED, 3)
            draw_pixel_text(surf, state.t("hosp_bill", fee=fee), box.centerx, box.centery, C_TEXT, size=f_md,
                            align="center", max_w=box.width - 16)
    blit_fade(surf, w, h, (0, 0, 0), hs.fade_alpha())



# =================================================================== ВЫБОР ИМЕНИ
def draw_name_select_screen(surf, draft_name, w, h, fonts, lang="ru"):
    f_sm, f_md, _ = fonts
    draw_tiled_area(surf, pygame.Rect(0, 0, w, h), get_tile_texture("basement_floor", scale=3))
    blit_fade(surf, w, h, (10, 12, 20), 190)

    box_w = min(int(w * 0.90), 460)
    box_h = min(int(h * 0.80), 580)
    box = pygame.Rect((w - box_w) // 2, (h - box_h) // 2, box_w, box_h)
    draw_pixel_box(surf, box, C_PANEL, C_NEON_CYAN, 2)

    draw_pixel_text(surf, tr(lang, "name_title"), box.centerx, box.top + 26, C_NEON_CYAN, size=f_md, align="center",
                    max_w=box.width - 24)
    draw_pixel_text(surf, tr(lang, "name_prompt"), box.centerx, box.top + 54, C_MUTED, size=f_sm, align="center",
                    max_w=box.width - 24)

    shown_name = draft_name or "Lymo"
    p_spr = get_player_sprite(frame=int(pygame.time.get_ticks() * 0.006), scale=3, player_name=shown_name)
    px = box.centerx
    py = box.top + 114
    draw_name_tag_above_player(surf, shown_name, px, py - p_spr.get_height() // 2, f_sm)
    surf.blit(p_spr, (px - p_spr.get_width() // 2, py - p_spr.get_height() // 2))

    input_r = pygame.Rect(box.left + 16, py + p_spr.get_height() // 2 + 14, box.width - 32, 42)
    draw_pixel_box(surf, input_r, (14, 17, 25), C_NEON_PINK, 2)
    blink = "_" if (pygame.time.get_ticks() // 450) % 2 == 0 else ""
    shown = (draft_name if draft_name else "") + blink
    draw_pixel_text(surf, shown if shown else tr(lang, "name_placeholder"), input_r.centerx, input_r.centery,
                    C_TEXT if draft_name else C_MUTED, size=f_md, align="center", max_w=input_r.width - 16)

    preset_rects = {}
    gap = 6
    cols = 3
    pw = max(60, (box.width - 32 - gap * (cols - 1)) // cols)
    ph = 34
    py_pre = input_r.bottom + 10
    for idx, pname in enumerate(START_NAME_CHOICES):
        c = idx % cols
        r = idx // cols
        pr = pygame.Rect(box.left + 16 + c * (pw + gap), py_pre + r * (ph + gap), pw, ph)
        preset_rects[pname] = pr
        draw_button(surf, pr, pname, f_sm, active=(draft_name == pname))

    ctrl_y = py_pre + (ph + gap) * 2 + 4
    back_r = pygame.Rect(box.left + 16, ctrl_y, (box.width - 40) // 2, 36)
    clear_r = pygame.Rect(back_r.right + 8, ctrl_y, (box.width - 40) // 2, 36)
    draw_button(surf, back_r, tr(lang, "btn_erase"), f_sm)
    draw_button(surf, clear_r, tr(lang, "btn_clear"), f_sm, border=C_RED, text_col=C_RED)
    start_r = pygame.Rect(box.left + 16, box.bottom - 52, box.width - 32, 40)
    draw_button(surf, start_r, tr(lang, "btn_start_game"), f_md, border=C_OK, text_col=C_OK, active=True)
    return {"input_r": input_r, "preset_rects": preset_rects, "back_r": back_r, "clear_r": clear_r, "start_r": start_r}


# =================================================================== МОДАЛКИ
def dim_screen(surf, w, h, alpha=175):
    blit_fade(surf, w, h, (8, 10, 16), alpha)


def get_confirm_rects(w, h):
    bw = min(int(w * 0.90), 460)
    bh = min(int(h * 0.50), 270)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    bwid = (box.width - 48) // 2
    yes_r = pygame.Rect(box.left + 16, box.bottom - 58, bwid, 42)
    no_r = pygame.Rect(yes_r.right + 16, box.bottom - 58, bwid, 42)
    return {"box": box, "yes_r": yes_r, "no_r": no_r}


def draw_confirm_modal(surf, state, kind, w, h, fonts):
    f_sm, f_md, _ = fonts
    dim_screen(surf, w, h, 190)
    r = get_confirm_rects(w, h)
    box = r["box"]
    draw_pixel_box(surf, box, C_PANEL, C_RED, 3)
    draw_pixel_text(surf, state.t(f"confirm_{kind}_title"), box.centerx, box.top + 30, C_RED, size=f_md,
                    align="center", max_w=box.width - 24)
    draw_text_block(surf, state.t(f"confirm_{kind}_text"),
                    pygame.Rect(box.left + 12, box.top + 56, box.width - 24, box.height - 130), C_TEXT, f_sm, min_size=11)
    draw_button(surf, r["yes_r"], state.t("btn_yes"), f_md, border=C_RED, text_col=C_RED, active=True)
    draw_button(surf, r["no_r"], state.t("btn_no"), f_md, border=C_OK, text_col=C_OK)


def get_pause_rects(w, h, can_restart=True):
    bw = min(int(w * 0.90), 440)
    bh_btn = max(38, min(50, int(h * 0.065)))
    gap = 10
    n = 4 if can_restart else 3
    hint_h = 70
    total_h = 56 + n * bh_btn + (n - 1) * gap + hint_h + 20
    bh = min(total_h, h - 16)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    y = box.top + 56
    rects = {"box": box}
    order = ["resume", "settings"] + (["restart"] if can_restart else []) + ["menu"]
    for key in order:
        rects[key] = pygame.Rect(box.left + 18, y, box.width - 36, bh_btn)
        y += bh_btn + gap
    rects["hint"] = pygame.Rect(box.left + 10, box.bottom - hint_h - 8, box.width - 20, hint_h)
    return rects


def draw_pause_modal(surf, state, w, h, fonts, can_restart=True):
    f_sm, f_md, _ = fonts
    dim_screen(surf, w, h, 170)
    r = get_pause_rects(w, h, can_restart)
    box = r["box"]
    draw_pixel_box(surf, box, C_PANEL, C_NEON_CYAN, 3)
    draw_pixel_text(surf, state.t("pause_title"), box.centerx, box.top + 28, C_NEON_CYAN, size=f_md, align="center",
                    max_w=box.width - 24)
    draw_button(surf, r["resume"], state.t("btn_resume"), f_md, border=C_OK, text_col=C_OK, active=True)
    draw_button(surf, r["settings"], state.t("menu_settings"), f_md)
    if can_restart:
        draw_button(surf, r["restart"], state.t("btn_restart_full"), f_md, border=C_RED, text_col=C_RED)
    draw_button(surf, r["menu"], state.t("btn_to_menu"), f_md, border=C_WARN, text_col=C_WARN)
    draw_text_block(surf, state.t("hotkeys_hint"), r["hint"], C_MUTED, int(f_sm * 0.8), min_size=10)
    return r


def get_settings_modal_rects(w, h):
    bw = min(int(w * 0.92), 470)
    pad = 18
    row = 38
    y = 0
    y += 52                       # заголовок
    toggle_y = y; y += row + 10
    music_lbl_y = y; y += 30
    music_bar_y = y; y += 24 + 10
    sfx_lbl_y = y; y += 30
    sfx_bar_y = y; y += 24 + 10
    lang_lbl_y = y; y += 22
    lang_y = y; y += row + 10
    about_y = y; y += row + 8
    hint_y = y; y += 22
    close_y = y; y += row + 14
    bh = min(y, h - 12)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    top = box.top
    gap = 6
    l_cols = len(LANGUAGE_OPTIONS)
    lw = max(68, (box.width - pad * 2 - gap * (l_cols - 1)) // l_cols)
    lang_rects = {opt["code"]: pygame.Rect(box.left + pad + i * (lw + gap), top + lang_y, lw, row)
                  for i, opt in enumerate(LANGUAGE_OPTIONS)}
    return {
        "box": box,
        "toggle_r": pygame.Rect(box.left + pad, top + toggle_y, box.width - pad * 2, row + 4),
        "music_lbl_y": top + music_lbl_y,
        "music_bar": pygame.Rect(box.left + pad, top + music_bar_y, box.width - pad * 2, 24),
        "sfx_lbl_y": top + sfx_lbl_y,
        "sfx_bar": pygame.Rect(box.left + pad, top + sfx_bar_y, box.width - pad * 2, 24),
        "lang_label_y": top + lang_lbl_y,
        "lang_rects": lang_rects,
        "about_r": pygame.Rect(box.left + pad, top + about_y, box.width - pad * 2, row),
        "hint_y": top + hint_y,
        "close_r": pygame.Rect(box.left + pad, top + close_y, box.width - pad * 2, row),
    }


def draw_slider(surf, bar, value, color):
    pygame.draw.rect(surf, (16, 18, 26), bar)
    pygame.draw.rect(surf, C_BORDER, bar, 2)
    fill_w = int((bar.width - 4) * max(0.0, min(1.0, value)))
    if fill_w > 0:
        pygame.draw.rect(surf, color, (bar.left + 2, bar.top + 2, fill_w, bar.height - 4))
    hx = bar.left + 2 + fill_w
    pygame.draw.rect(surf, C_TEXT, (hx - 4, bar.top - 3, 8, bar.height + 6))


def slider_value_from_x(bar, x):
    return max(0.0, min(1.0, (x - bar.left - 2) / float(max(1, bar.width - 4))))


def draw_settings_modal(surf, state, w, h, fonts):
    f_sm, f_md, _ = fonts
    dim_screen(surf, w, h, 175)
    rects = get_settings_modal_rects(w, h)
    box = rects["box"]
    draw_pixel_box(surf, box, C_PANEL, C_NEON_CYAN, 2)
    draw_pixel_text(surf, state.t("settings_title"), box.centerx, box.top + 26, C_NEON_CYAN, size=f_md, align="center",
                    max_w=box.width - 24)

    status_txt = state.t("sound_on") if state.sound_enabled else state.t("sound_off")
    status_col = C_OK if state.sound_enabled else C_RED
    draw_button(surf, rects["toggle_r"], status_txt, f_md, border=status_col, text_col=status_col, active=state.sound_enabled)

    for lbl_key, y_key, bar_key, val, col in (
        ("music_vol", "music_lbl_y", "music_bar", state.music_volume, C_NEON_CYAN),
        ("sfx_vol", "sfx_lbl_y", "sfx_bar", state.sfx_volume, C_NEON_PINK),
    ):
        draw_pixel_text(surf, state.t(lbl_key), box.left + 18, rects[y_key], C_TEXT, size=f_sm, align="left",
                        max_w=box.width // 2)
        draw_pixel_text(surf, f"{int(round(val * 100))}%", box.right - 18, rects[y_key], col, size=f_sm, align="right")
        draw_slider(surf, rects[bar_key], val, col)

    draw_pixel_text(surf, state.t("lang_title"), box.centerx, rects["lang_label_y"] + 8, C_TEXT, size=f_sm, align="center",
                    max_w=box.width - 24)
    for opt in LANGUAGE_OPTIONS:
        code = opt["code"]
        is_sel = state.language == code
        draw_button(surf, rects["lang_rects"][code], opt["label"], f_sm,
                    border=C_NEON_PINK if is_sel else C_BORDER, text_col=C_NEON_PINK if is_sel else C_TEXT, active=is_sel)
    draw_button(surf, rects["about_r"], state.t("btn_about"), f_md, border=C_NEON_CYAN, text_col=C_NEON_CYAN)
    hint_txt = state.t("audio_ready") if MIXER_READY else state.t("audio_missing")
    draw_pixel_text(surf, hint_txt, box.centerx, rects["hint_y"] + 8, C_MUTED, size=int(f_sm * 0.8), align="center",
                    max_w=box.width - 24)
    draw_button(surf, rects["close_r"], state.t("btn_close"), f_sm)
    return rects


def get_about_rects(w, h):
    bw = min(int(w * 0.92), 460)
    bh = min(h - 12, 400)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    return {"box": box, "close_r": pygame.Rect(box.left + 18, box.bottom - 52, box.width - 36, 38)}


def draw_about_modal(surf, state, w, h, fonts):
    f_sm, f_md, f_lg = fonts
    dim_screen(surf, w, h, 200)
    r = get_about_rects(w, h)
    box = r["box"]
    draw_pixel_box(surf, box, C_PANEL, C_NEON_PINK, 3)
    draw_pixel_text(surf, state.t("about_title"), box.centerx, box.top + 24, C_NEON_PINK, size=f_md, align="center",
                    max_w=box.width - 24)
    icon = get_game_icon(min(80, max(48, box.height // 5)))
    surf.blit(icon, (box.centerx - icon.get_width() // 2, box.top + 44))
    y = box.top + 44 + icon.get_height() + 16
    draw_pixel_text(surf, "LYMO: From Room to Moon", box.centerx, y, C_TEXT, size=f_sm, align="center", max_w=box.width - 24)
    y += int(f_sm * 1.4)
    made_sz = fit_font_size_for_box(state.t("about_made"), int(f_md * 1.15), box.width - 24 - 56)
    made_w = text_width(state.t("about_made"), made_sz)
    c_logo = get_logo(44)
    x0 = box.centerx - (44 + 12 + made_w) // 2
    surf.blit(c_logo, (x0, y))
    draw_pixel_text(surf, state.t("about_made"), x0 + 44 + 12, y + (44 - get_pixel_font(made_sz).get_height()) // 2, C_NEON_CYAN, size=made_sz, align="left")
    y += 44 + 14
    draw_text_block(surf, state.t("about_inspired"), pygame.Rect(box.left + 14, y, box.width - 28, max(40, r["close_r"].top - y - 28)),
                    C_MONEY, f_sm, min_size=11)
    draw_pixel_text(surf, state.t("about_version", v=GAME_VERSION) + "  •  " +
                    state.t("about_eggs", n=len(state.eggs_found), total=EGG_TOTAL), box.centerx, r["close_r"].top - 14,
                    C_MUTED, size=int(f_sm * 0.75), align="center", max_w=box.width - 20)
    draw_button(surf, r["close_r"], state.t("btn_close"), f_sm)
    return r


def get_team_rects(w, h):
    bw = min(int(w * 0.92), 470)
    bh = min(h - 12, 420)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    half = (box.width - 36 - 10) // 2
    btn_y = box.top + 180
    return {
        "box": box,
        "hire_r": pygame.Rect(box.left + 18, btn_y, half, 42),
        "fire_r": pygame.Rect(box.left + 18 + half + 10, btn_y, half, 42),
        "close_r": pygame.Rect(box.left + 18, box.bottom - 52, box.width - 36, 38),
        "hint_r": pygame.Rect(box.left + 12, btn_y + 54, box.width - 24, max(40, box.bottom - 60 - (btn_y + 54))),
    }


def draw_team_modal(surf, state, w, h, fonts):
    f_sm, f_md, _ = fonts
    dim_screen(surf, w, h, 175)
    r = get_team_rects(w, h)
    box = r["box"]
    draw_pixel_box(surf, box, C_PANEL, C_NEON_CYAN, 2)
    draw_pixel_text(surf, state.t("team_title"), box.centerx, box.top + 26, C_NEON_CYAN, size=f_md, align="center",
                    max_w=box.width - 24)
    pct = int(round(DEV_SPEED_BONUS * state.devs * 100))
    lines = [
        (state.t("team_count", n=state.devs, max=MAX_DEVS), C_TEXT),
        (state.t("team_bonus", pct=pct), C_MONEY),
        (state.t("team_salary", total=state.dev_salary_total()), C_WARN if state.devs else C_MUTED),
        (state.t("team_next_pay", sec=int(max(0, math.ceil(DEV_PAY_INTERVAL - state.dev_pay_timer)))) if state.devs else "",
         C_MUTED),
    ]
    y = box.top + 58
    for txt, col in lines:
        if txt:
            draw_pixel_text(surf, txt, box.left + 20, y, col, size=f_sm, align="left", max_w=box.width - 40)
        y += int(f_sm * 1.45)
    cost = state.dev_hire_cost()
    can_hire = state.devs < MAX_DEVS and state.money >= cost
    hire_lbl = state.t("team_hire", cost=cost) if state.devs < MAX_DEVS else state.t("team_max")
    draw_button(surf, r["hire_r"], hire_lbl, f_sm, border=C_OK if can_hire else C_WARN, text_col=C_OK if can_hire else C_WARN,
                active=can_hire)
    draw_button(surf, r["fire_r"], state.t("team_fire"), f_sm, border=C_RED if state.devs else C_BORDER,
                text_col=C_RED if state.devs else C_MUTED, disabled=state.devs <= 0)
    draw_text_block(surf, state.t("team_hint") + "\n" + state.t("team_boost_hint"), r["hint_r"], C_MUTED, f_sm, min_size=10)
    draw_button(surf, r["close_r"], state.t("btn_close"), f_sm)
    return r


def get_yt_rects(w, h):
    bw = min(int(w * 0.92), 460)
    bh = min(h - 12, 390)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    return {
        "box": box,
        "sub_r": pygame.Rect(box.left + 18, box.bottom - 104, box.width - 36, 44),
        "close_r": pygame.Rect(box.left + 18, box.bottom - 52, box.width - 36, 38),
    }


def draw_yt_modal(surf, state, w, h, fonts):
    f_sm, f_md, f_lg = fonts
    dim_screen(surf, w, h, 190)
    r = get_yt_rects(w, h)
    box = r["box"]
    draw_pixel_box(surf, box, C_PANEL, (255, 40, 40), 3)
    # значок «play»
    icon = pygame.Rect(0, 0, 96, 68)
    icon.center = (box.centerx, box.top + 56)
    pygame.draw.rect(surf, (255, 0, 0), icon, border_radius=18)
    pygame.draw.polygon(surf, (255, 255, 255), [(icon.centerx - 11, icon.centery - 16), (icon.centerx - 11, icon.centery + 16),
                                                (icon.centerx + 18, icon.centery)])
    y = icon.bottom + 22
    draw_pixel_text(surf, "lymoprototypes", box.centerx, y, C_TEXT, size=int(f_md * 1.1), align="center", max_w=box.width - 24)
    y += int(f_md * 1.1)
    draw_pixel_text(surf, state.t("yt_sub"), box.centerx, y, C_MUTED, size=f_sm, align="center", max_w=box.width - 24)
    y += int(f_sm * 1.4)
    draw_text_block(surf, state.t("yt_hint"), pygame.Rect(box.left + 14, y, box.width - 28, max(40, r["sub_r"].top - y - 8)),
                    C_TEXT, f_sm, min_size=10)
    if state.yt_subscribed:
        draw_button(surf, r["sub_r"], state.t("yt_btn_done"), f_md, border=C_BORDER, text_col=C_MUTED, disabled=True)
    else:
        draw_button(surf, r["sub_r"], state.t("yt_btn"), f_md, border=(255, 40, 40), text_col=(255, 120, 120), active=True)
    draw_button(surf, r["close_r"], state.t("btn_close"), f_sm)
    return r


def get_printer_modal_rects(w, h):
    bw = min(int(w * 0.88), 420)
    bh = min(int(h * 0.42), 310)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    close_r = pygame.Rect(box.right - 38, box.top + 10, 28, 28)
    btn_w = min(max(130, int(box.width * 0.56)), box.width - 36)
    btn_h = max(48, int(box.height * 0.24))
    click_r = pygame.Rect(box.centerx - btn_w // 2, box.centery - btn_h // 2 + 4, btn_w, btn_h)
    return {"box": box, "close_r": close_r, "click_r": click_r, "rate_y": click_r.bottom + 24}


def draw_printer_modal(surf, state, w, h, fonts):
    f_sm, f_md, _ = fonts
    dim_screen(surf, w, h, 175)
    rects = get_printer_modal_rects(w, h)
    box = rects["box"]
    draw_pixel_box(surf, box, C_PANEL, C_RED, 2)
    draw_pixel_text(surf, state.t("printer_title"), box.centerx, box.top + 24, C_TEXT, size=f_md, align="center",
                    max_w=box.width - 64)
    close_r = rects["close_r"]
    draw_pixel_box(surf, close_r, C_RED, (255, 220, 225), 2)
    draw_pixel_text(surf, "X", close_r.centerx, close_r.centery, C_TEXT, size=18, align="center")
    click_r = rects["click_r"]
    draw_pixel_box(surf, click_r, C_RED, (255, 195, 200), 2)
    draw_pixel_text(surf, state.t("printer_click_btn"), click_r.centerx, click_r.centery, C_TEXT, size=f_md,
                    align="center", max_w=click_r.width - 14)
    draw_pixel_text(surf, state.t("printer_rate_hint"), box.centerx, rects["rate_y"], C_MONEY, size=f_sm, align="center",
                    max_w=box.width - 24)
    return rects


def get_guests_modal_rects(w, h):
    bw = min(int(w * 0.90), 440)
    bh = min(int(h * 0.60), 430)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    gap = 8
    gw = max(70, (box.width - 32 - gap * 2) // 3)
    gy = box.top + 76
    guest_rects = {gk: pygame.Rect(box.left + 16 + i * (gw + gap), gy, gw, 42) for i, gk in enumerate(GUEST_KEYS)}
    return {
        "box": box, "gy": gy, "guest_rects": guest_rects,
        "remove_r": pygame.Rect(box.left + 16, gy + 144, box.width - 32, 36),
        "close_r": pygame.Rect(box.left + 16, box.bottom - 48, box.width - 32, 36),
    }


def draw_guests_modal(surf, state, w, h, fonts):
    f_sm, f_md, _ = fonts
    dim_screen(surf, w, h, 175)
    r = get_guests_modal_rects(w, h)
    box = r["box"]
    draw_pixel_box(surf, box, C_PANEL, C_NEON_PINK, 2)
    has_protos = state.has_any_prototypes()
    reward_val = state.get_best_guest_reward()
    draw_pixel_text(surf, state.t("guests_header", reward=reward_val), box.centerx, box.top + 24, C_NEON_PINK, size=f_md,
                    align="center", max_w=box.width - 24)
    if not has_protos:
        info_txt, info_col = state.t("guests_need_proto"), C_RED
    elif state.guest_cooldown > 0.0:
        info_txt, info_col = state.t("guests_limit_cd", sec=int(math.ceil(state.guest_cooldown))), C_WARN
    else:
        info_txt, info_col = state.t("guests_rewards_hint"), C_MONEY
    draw_pixel_text(surf, info_txt, box.centerx, box.top + 50, info_col, size=f_sm, align="center", max_w=box.width - 24)

    can_pick_new = has_protos and (state.guest_cooldown <= 0.0)
    for gkey, gr in r["guest_rects"].items():
        draw_button(surf, gr, get_guest_label(state.language, gkey), f_md, active=(state.active_guest == gkey),
                    disabled=not can_pick_new)
        gspr = get_character_sprite(get_guest_sprite_key(gkey), frame=0, scale=2, gender="male")
        surf.blit(gspr, (gr.centerx - gspr.get_width() // 2, gr.bottom + 4))

    gy = r["gy"]
    draw_pixel_text(surf, state.t("guests_r1"), box.centerx, gy + 82, C_MUTED, size=f_sm, align="center", max_w=box.width - 24)
    draw_pixel_text(surf, state.t("guests_r2"), box.centerx, gy + 102, C_MUTED, size=f_sm, align="center", max_w=box.width - 24)
    pay_rem = max(0, int(math.ceil(GUEST_COOLDOWN_SEC - state.guest_payout_timer)))
    pay_txt = state.t("guests_next_pay", reward=reward_val, sec=pay_rem) if state.active_guest else state.t("guests_inspecting")
    draw_pixel_text(surf, pay_txt, box.centerx, gy + 126, C_MONEY if state.active_guest else C_MUTED, size=f_sm,
                    align="center", max_w=box.width - 24)
    draw_button(surf, r["remove_r"], state.t("btn_remove_guest"), f_sm, border=C_WARN, text_col=C_WARN)
    draw_button(surf, r["close_r"], state.t("btn_close"), f_sm)
    return r


# =================================================================== ОБУЧЕНИЕ И ПОДСКАЗКИ
def draw_highlight(surf, rect):
    pulse = 2 + int((pygame.time.get_ticks() // 250) % 3)
    pygame.draw.rect(surf, C_WARN, rect.inflate(8, 8), pulse)


def draw_tutorial(surf, state, lay, stand_rects, fonts):
    """Возвращает {'next_r','skip_r'} или None."""
    if not state.tutorial_active():
        return None
    f_sm, f_md, _ = fonts
    step = state.tutorial_step
    scene = lay["scene_rect"]

    target = None
    if step == 1:
        target = lay["btn_start_code"]
    elif step == 2:
        target = pygame.Rect(lay["work_panel"].left + 6, lay["work_panel"].top + 36, lay["work_panel"].width - 12, 64)
    elif step == 3:
        target = lay["btn_collect"]
    elif step == 4:
        free = [sr for i, sr in enumerate(stand_rects) if i < len(state.stands["room"]) and state.stands["room"][i] is None]
        target = free[0] if free else None
    if target is not None:
        draw_highlight(surf, target)

    bw = min(scene.width - 16, 560)
    bh = max(88, min(int(scene.height * 0.34), 150))
    box = pygame.Rect(scene.centerx - bw // 2, scene.top + 8, bw, bh)
    panel = pygame.Surface(box.size, pygame.SRCALPHA)
    panel.fill((16, 20, 32, 238))
    surf.blit(panel, box.topleft)
    pygame.draw.rect(surf, C_WARN, box, 2)
    draw_pixel_text(surf, state.t("tut_title", n=step + 1, total=TUTORIAL_STEPS), box.left + 10, box.top + 8, C_WARN,
                    size=int(f_sm * 0.8), align="left", max_w=box.width - 20)
    btn_h = 30
    text_rect = pygame.Rect(box.left + 8, box.top + 28, box.width - 16, box.height - 28 - btn_h - 12)
    draw_text_block(surf, state.t(f"tut_{step + 1}", name=state.player_name), text_rect, C_TEXT, int(f_sm * 0.82), min_size=10,
                    align="left", valign="top")
    skip_r = pygame.Rect(box.left + 8, box.bottom - btn_h - 6, max(90, box.width // 3), btn_h)
    next_r = pygame.Rect(box.right - 8 - max(90, box.width // 3), box.bottom - btn_h - 6, max(90, box.width // 3), btn_h)
    draw_button(surf, skip_r, state.t("btn_skip_tut"), f_sm, border=C_BORDER, text_col=C_MUTED)
    draw_button(surf, next_r, state.t("btn_next"), f_sm, border=C_OK, text_col=C_OK, active=True)
    return {"next_r": next_r, "skip_r": skip_r, "box": box}


def draw_tooltip(surf, text, mouse_pos, bounds, size):
    max_w = min(280, bounds.width - 12)
    lines, sz, lh = layout_text_block(text, size, max_w - 8, 200, min_size=10)
    tw = max(text_width(l, sz) for l in lines) + 12
    th = len(lines) * (lh + 2) + 8
    x = max(bounds.left + 4, min(bounds.right - tw - 4, mouse_pos[0] + 14))
    y = mouse_pos[1] + 18
    if y + th > bounds.bottom - 2:
        y = mouse_pos[1] - th - 10
    y = max(bounds.top + 2, y)
    bg = pygame.Surface((tw, th), pygame.SRCALPHA)
    bg.fill((12, 14, 22, 240))
    surf.blit(bg, (x, y))
    pygame.draw.rect(surf, C_NEON_CYAN, (x, y, tw, th), 1)
    yy = y + 4
    for ln in lines:
        draw_pixel_text(surf, ln, x + 6, yy, C_TEXT, size=sz, align="left", shadow=False)
        yy += lh + 2


# =================================================================== ИНТРО-КАТСЦЕНА / МИНИИГРА
def draw_intro_cutscene_screen(surf, state, w, h, fonts):
    f_sm, f_md, _ = fonts
    cut = state.intro_cutscene
    phase = (pygame.time.get_ticks() // 220) % 2
    draw_tiled_area(surf, pygame.Rect(0, 0, w, h), get_tile_texture("basement_floor", scale=3))
    draw_tiled_area(surf, pygame.Rect(0, 0, w, int(h * 0.42)), get_tile_texture("basement_wall", scale=3))
    desk_r = pygame.Rect(int(w * 0.14), int(h * 0.44), int(w * 0.72), 14)
    draw_pixel_box(surf, desk_r, (42, 36, 64), C_NEON_CYAN, 2)
    spr_scale = 3 if min(w, h) >= 460 else 2
    chair_spr = get_prop_sprite("chair_pc", phase=phase, scale=spr_scale + 1)
    cx, cy = w // 2, int(h * 0.56)
    surf.blit(chair_spr, (cx - chair_spr.get_width() // 2, cy - chair_spr.get_height() // 2))
    p_spr = get_player_sprite(frame=int(cut.elapsed * 8), scale=spr_scale, player_name=state.player_name)
    start_y = cy - chair_spr.get_height() // 2 - 36
    seated_y = cy - chair_spr.get_height() // 2 - 4
    py = int(start_y + (seated_y - start_y) * cut.sit_progress)
    draw_name_tag_above_player(surf, state.player_name, cx, py, f_sm)
    surf.blit(p_spr, (cx - p_spr.get_width() // 2, py))
    draw_pixel_text(surf, state.t("cutscene_line1"), w // 2, desk_r.bottom + 24, C_NEON_CYAN, size=f_md, align="center", max_w=w - 24)
    draw_pixel_text(surf, "LYMO_ORBIT.EXE >> 100 WAVES", w // 2, desk_r.top - 22, C_NEON_PINK, size=f_sm, align="center", max_w=w - 24)
    blit_fade(surf, w, h, (0, 0, 0), cut.get_fade_alpha())


def get_minigame_gameover_rects(w, h):
    bw = min(int(w * 0.90), 430)
    bh = min(int(h * 0.36), 270)
    box = pygame.Rect((w - bw) // 2, (h - bh) // 2, bw, bh)
    btn_gap = 12
    btn_w = max(80, (box.width - 36 - btn_gap) // 2)
    btn_y = box.bottom - 60
    retry_r = pygame.Rect(box.left + 18, btn_y, btn_w, 44)
    room_r = pygame.Rect(retry_r.right + btn_gap, btn_y, btn_w, 44)
    return {"box": box, "retry_r": retry_r, "room_r": room_r}


def draw_minigame_gameover_overlay(surf, state, w, h, fonts):
    f_sm, f_md, f_lg = fonts
    mg = state.minigame
    blit_fade(surf, w, h, (10, 8, 16), 210)
    rects = get_minigame_gameover_rects(w, h)
    box = rects["box"]
    draw_pixel_box(surf, box, C_PANEL, C_RED, 3)
    draw_pixel_text(surf, state.t("game_over_title"), box.centerx, box.top + 38, C_RED, size=f_lg, align="center", max_w=box.width - 24)
    draw_text_block(surf, state.t("minigame_gameover", wave=mg.wave), pygame.Rect(box.left + 8, box.top + 66, box.width - 16, 50),
                    C_WARN, f_sm, min_size=11)
    draw_button(surf, rects["retry_r"], state.t("btn_mg_retry"), f_md, border=C_OK, text_col=C_OK, active=True)
    draw_button(surf, rects["room_r"], state.t("btn_mg_room"), f_sm, border=C_NEON_CYAN, text_col=C_NEON_CYAN, active=True)
    return rects


def get_minigame_exit_rect(w, h):
    return pygame.Rect(w - 102, 16, 82, 34)


def draw_minigame_screen(surf, state, w, h, fonts):
    f_sm, f_md, _ = fonts
    mg = state.minigame
    draw_tiled_area(surf, pygame.Rect(0, 0, w, h), get_tile_texture("void_space", scale=3))
    draw_starfield(surf, w, h, 2.5, 34)

    top_r = pygame.Rect(10, 10, max(120, w - 20), 46)
    draw_pixel_box(surf, top_r, C_PANEL, C_NEON_CYAN, 2)
    exit_btn = get_minigame_exit_rect(w, h)
    draw_button(surf, exit_btn, state.t("mg_exit"), f_sm, border=C_RED, text_col=C_RED)
    avail_w = max(40, exit_btn.left - top_r.left - 24)
    draw_pixel_text(surf, state.t("mg_wave", w=mg.wave, m=mg.max_waves), top_r.left + 12, top_r.centery, C_NEON_CYAN,
                    size=f_md, align="left", max_w=avail_w // 2)
    draw_pixel_text(surf, state.t("mg_1hit"), top_r.left + 12 + avail_w // 2, top_r.centery, C_RED, size=f_sm,
                    align="left", max_w=avail_w // 2 - 8)
    draw_text_block(surf, state.t("minigame_tip"), pygame.Rect(10, top_r.bottom + 4, w - 20, 40), C_TEXT, f_sm, min_size=11)

    spr_scale = 2 if min(w, h) < 460 else (3 if min(w, h) < 880 else 4)
    for hz in mg.hazards:
        hspr = get_prop_sprite(hz["kind"], scale=spr_scale)
        surf.blit(hspr, (int(hz["x"] * w) - hspr.get_width() // 2, int(hz["y"] * h) - hspr.get_height() // 2))
    sx, sy = int(mg.ship_x * w), int(mg.ship_y * h)
    ship_spr = get_ship_sprite(scale=spr_scale + 1)
    surf.blit(ship_spr, (sx - ship_spr.get_width() // 2, sy - ship_spr.get_height() // 2))
    p_spr = get_player_sprite(frame=int(pygame.time.get_ticks() * 0.008), scale=max(2, spr_scale - 1), player_name=state.player_name)
    if state.facing_left:
        p_spr = flipped(p_spr)
    surf.blit(p_spr, (sx - p_spr.get_width() // 2, sy - p_spr.get_height() // 2 + 2))
    if mg.game_over:
        draw_minigame_gameover_overlay(surf, state, w, h, fonts)
    return exit_btn



# =================================================================== ИГРОВОЙ ВИД
def compute_geo(state, lay):
    scene_rect = lay["scene_rect"]
    world = get_active_world_rect(state, scene_rect)
    count = len(state.stands.get(state.location) or [])
    s = choose_sprite_scale(scene_rect, world, count)
    stands = get_stand_rects(state, world, s)
    return {
        "scene": scene_rect, "world": world, "s": s, "stands": stands,
        "npc": get_npc_rect(state, world, s, stands),
        "fridge": get_room_fridge_rect(state, world, s),
        "toilet": get_room_toilet_rect(state, world, s),
        "printer": get_money_printer_rect(state, world, s),
        "pc": get_room_pc_rect(state, world, s),
        "ns": get_nightstand_rect(state, world, s),
        "win": get_room_window_rect(state, world, s),
    }


def get_hover_tip(state, geo, pos):
    if not geo["scene"].collidepoint(pos):
        return None
    if state.location == "room":
        if geo["fridge"].inflate(10, 10).collidepoint(pos):
            return state.t("tip_fridge", cost=state.FOOD_COST)
        if geo["toilet"].inflate(10, 10).collidepoint(pos):
            return state.t("tip_toilet")
        if geo["printer"].inflate(10, 10).collidepoint(pos):
            return state.t("tip_printer")
        if geo["ns"].inflate(6, 6).collidepoint(pos):
            return state.t("tip_nightstand")
        if geo["pc"].inflate(6, 6).collidepoint(pos):
            return state.t("tip_pc")
    if geo["npc"].collidepoint(pos):
        return state.t("tip_npc")
    cur = state.stands.get(state.location) or []
    brk = state.stand_broken.get(state.location) or []
    for idx, sr in enumerate(geo["stands"]):
        if get_stand_visual_rect(sr, geo["s"]).inflate(6, 6).collidepoint(pos):
            g_id = cur[idx] if idx < len(cur) else None
            if g_id in GADGETS:
                cost = int(brk[idx]) if idx < len(brk) else 0
                if cost > 0:
                    return state.t("tip_stand_broken", gadget=GADGETS[g_id]["name"], cost=cost)
                return state.t("tip_stand_gadget", gadget=GADGETS[g_id]["name"], inc=GADGETS[g_id]["income"] * state.mult(), price=state.sell_price(g_id))
            return state.t("tip_stand_empty")
    return None


def player_screen_pos(state, world):
    floor_top = get_floor_top(world)
    floor_h = max(32, world.bottom - floor_top - 12)
    return (int(world.left + state.px_norm * world.width), int(floor_top + state.py_norm * floor_h), floor_top, floor_h)


def draw_game_view(screen, state, app, lay, geo, fonts, w, h, mouse_pos, modal_open):
    f_sm, f_md, f_lg = fonts
    scene_rect, world, s = geo["scene"], geo["world"], geo["s"]
    stand_rects, npc_rect = geo["stands"], geo["npc"]
    k = s / 3.0
    screen.fill(C_BG_DARK)

    # ---- верхняя панель
    top_bar = lay["top_bar"]
    draw_pixel_box(screen, top_bar, C_PANEL, C_BORDER, 2)
    per_sec = state.t("per_sec")
    m_txt = f"${state.money:,.1f}"
    i_txt = f"+${state.total_income_per_sec():,.1f}{per_sec}"
    n_txt = f"{state.t('lbl_food')}:{int(state.hunger)}% {state.t('lbl_toilet')}:{int(state.bladder)}%"
    col_w = max(40, (top_bar.width - 28) // 3)
    n_col = C_RED if (state.hunger <= 20 or state.bladder >= 90) else (C_WARN if (state.hunger <= 40 or state.bladder >= 75) else C_NEON_PINK)
    draw_pixel_text(screen, m_txt, top_bar.left + 10, top_bar.centery - f_md // 2, C_MONEY, size=f_md, max_w=col_w)
    draw_pixel_text(screen, i_txt, top_bar.centerx, top_bar.centery, C_NEON_CYAN, size=f_sm, align="center", max_w=col_w)
    draw_pixel_text(screen, n_txt, top_bar.right - 10, top_bar.centery - f_sm // 2, n_col, size=f_sm, align="right", max_w=col_w)

    # ---- локации и пауза
    for loc_meta in LOCATIONS:
        lid = loc_meta["id"]
        r = lay["loc_buttons"][lid]
        is_cur = state.location == lid
        loc_lbl = get_location_label(state.language, lid)
        if lid in state.unlocked_locs:
            lbl, bcol = loc_lbl, (C_NEON_CYAN if is_cur else C_BORDER)
        else:
            lbl, bcol = f"{loc_lbl} ${loc_meta['unlock_cost']}", C_WARN
        draw_button(screen, r, lbl, f_sm, border=bcol, active=is_cur)
    draw_button(screen, lay["btn_pause"], "II " + state.t("btn_pause"), f_sm, border=C_NEON_PINK, text_col=C_NEON_PINK)

    # ---- сцена
    screen.set_clip(scene_rect)
    draw_scene_background(screen, state, scene_rect, world, s)
    cur_stands = state.stands.get(state.location) or []
    cur_broken = state.stand_broken.get(state.location) or []
    px, py, floor_top, floor_h = player_screen_pos(state, world)
    p_spr = get_player_sprite(frame=int(state.walk_anim), scale=s, player_name=state.player_name)
    if state.facing_left:
        p_spr = flipped(p_spr)
    half = 8 * s

    drawables = []
    for idx, sr in enumerate(stand_rects):
        drawables.append((sr.centery + half, 0, idx))
    drawables.append((npc_rect.bottom, 1, None))
    drawables.append((py + half, 2, None))
    gx = gy = 0
    g_spr = None
    if state.active_guest:
        g_moving = (not state.guest_leaving_empty) and (state.guest_target_norm is not None) and (state.guest_inspect_timer <= 0.0)
        g_frame = int(state.guest_walk_anim) if g_moving else int(pygame.time.get_ticks() * 0.004)
        g_spr = get_character_sprite(get_guest_sprite_key(state.active_guest), frame=g_frame, scale=s, gender="male")
        if state.guest_facing_left:
            g_spr = flipped(g_spr)
        gx = int(world.left + state.guest_x_norm * world.width)
        gy = int(floor_top + state.guest_y_norm * floor_h)
        drawables.append((gy + half, 3, None))
    drawables.sort(key=lambda d: (d[0], d[1]))

    for _, kind, idx in drawables:
        if kind == 0:
            sr = stand_rects[idx]
            g_id = cur_stands[idx] if idx < len(cur_stands) else None
            screen.blit(get_stand_sprite(occupied=(g_id is not None), scale=s), (sr.left, sr.centery + 2))
            if g_id in GADGETS:
                gspr = get_gadget_sprite(g_id, scale=s)
                screen.blit(gspr, (sr.centerx - gspr.get_width() // 2, sr.centery - gspr.get_height() // 2 - 4))
        elif kind == 1:
            npc_spr = get_character_sprite("npc", frame=int(pygame.time.get_ticks() * 0.004), scale=s, gender="male")
            screen.blit(npc_spr, npc_rect.topleft)
        elif kind == 2:
            screen.blit(p_spr, (px - p_spr.get_width() // 2, py - p_spr.get_height() // 2))
        else:
            screen.blit(g_spr, (gx - g_spr.get_width() // 2, gy - g_spr.get_height() // 2))

    # подписи стендов и подсказка «+»
    has_inv = sum(state.inventory.values()) > 0
    blink_on = (pygame.time.get_ticks() // 400) % 2 == 0
    lab_sz = max(14, int(15 * max(1.0, k)))
    for idx, sr in enumerate(stand_rects):
        g_id = cur_stands[idx] if idx < len(cur_stands) else None
        b_cost = int(cur_broken[idx]) if idx < len(cur_broken) else 0
        if g_id in GADGETS:
            if b_cost > 0:
                draw_pixel_text(screen, state.t("broken_tag", cost=b_cost), sr.centerx, sr.bottom + 4 * s // 2 + 2, C_RED,
                                size=lab_sz, align="center", max_w=max(60, int(sr.width * 1.6)))
            else:
                inc_val = GADGETS[g_id]["income"] * state.mult()
                draw_pixel_text(screen, f"+{inc_val:.1f}$", sr.centerx, sr.bottom + 4 * s // 2 + 2, C_MONEY, size=lab_sz,
                                align="center", max_w=max(50, int(sr.width * 1.4)))
            xr = get_remove_cross_rect(sr)
            draw_pixel_box(screen, xr, C_RED, (255, 220, 225), 1)
            draw_pixel_text(screen, "X", xr.centerx, xr.centery, C_TEXT, size=16, align="center")
        elif has_inv and blink_on:
            draw_pixel_text(screen, "+", sr.centerx, sr.centery, C_OK, size=int(26 * max(1.0, k)), align="center")

    # плашки: NPC, гость, игрок
    npc_bubble = state.npc_bubble_text if state.npc_bubble_timer > 0.0 else ""
    draw_name_tag_above_player(screen, state.t("npc_tag"), npc_rect.centerx, npc_rect.top, f_sm, bubble_text=npc_bubble,
                               bubble_col=C_NEON_CYAN)
    if state.active_guest and g_spr is not None:
        gname = get_guest_label(state.language, state.active_guest)
        if state.guest_inspect_timer > 0.0 and state.guest_inspecting_gadget in GADGETS:
            g_short = gadget_short(state.language, state.guest_inspecting_gadget)
            g_rew = GADGETS[state.guest_inspecting_gadget]["guest_reward"] * state.mult()
            tag_lbl = f"{gname} [{g_short} +{g_rew:.0f}$]"
        else:
            tag_lbl = gname
        bubble = state.guest_bubble_text if state.guest_bubble_timer > 0.0 else ""
        draw_name_tag_above_player(screen, tag_lbl, gx, gy - g_spr.get_height() // 2, f_sm, bubble_text=bubble)
    # пасхалка с тумбочкой: летящее лезвие
    if state.egg_playing():
        T = state.egg["t"]
        ns, win = geo["ns"], geo["win"]
        bl = get_blade_sprite(s)
        sx_, sy_ = ns.centerx, ns.top + 2 * s
        if 1.0 <= T < 2.2:
            screen.blit(bl, (sx_ - bl.get_width() // 2, sy_ - 8 * s))
        elif 2.2 <= T < 3.4:
            u = (T - 2.2) / 1.2
            ex_, ey_ = win.centerx, win.centery
            bx = sx_ + (ex_ - sx_) * u
            by = sy_ + (ey_ - sy_) * u - 4 * 40 * k * u * (1 - u)
            rb = pygame.transform.rotate(bl, -T * 520)
            screen.blit(rb, (int(bx) - rb.get_width() // 2, int(by) - rb.get_height() // 2))
        elif T >= 3.4 and (int(T * 10) % 2 == 0):
            for dx_, dy_ in ((-10, 0), (10, 0), (0, -10), (0, 10), (-6, -6), (6, 6)):
                pygame.draw.rect(screen, (255, 255, 255), (win.centerx + int(dx_ * k) - 1, win.centery + int(dy_ * k) - 1, 3, 3))
    p_bubble = state.egg_player_line() or (state.t("discomfort_tag") if state.bladder >= 100.0 else "")
    draw_name_tag_above_player(screen, state.player_name, px, py - p_spr.get_height() // 2, f_sm, bubble_text=p_bubble)

    # предупреждение о скорой
    if state.hunger <= 0.0 and state.starve_timer > 0.0 and (pygame.time.get_ticks() // 350) % 2 == 0:
        rem = int(max(0, math.ceil(HOSPITAL_STARVE_SEC - state.starve_timer)))
        draw_pixel_text(screen, state.t("hosp_banner", sec=rem), scene_rect.centerx, scene_rect.bottom - 18, C_RED,
                        size=f_md, align="center", max_w=scene_rect.width - 16)
    screen.set_clip(None)
    draw_pixel_box(screen, scene_rect, None, C_BORDER, 2)

    # ---- рабочая панель
    work_panel = lay["work_panel"]
    draw_pixel_box(screen, work_panel, C_PANEL, C_BORDER, 2)
    sel_g = GADGETS[state.selected_gadget]
    inv_cnt = state.inventory[state.selected_gadget]
    inv_total = sum(state.inventory.values())
    craft_here = state.can_craft_here(state.selected_gadget)
    req_loc_name = get_location_label(state.language, sel_g["loc"])
    max_txt_w = max(40, work_panel.width - 24)
    hdr_txt = f"{sel_g['name']} [{req_loc_name}] | {state.t('inv_short')}:{inv_cnt} ({state.t('inv_all')} {inv_total})"
    draw_pixel_text(screen, hdr_txt, work_panel.left + 12, work_panel.top + 14, C_TEXT if craft_here else C_WARN,
                    size=f_sm, max_w=max_txt_w)

    w_state = state.work["state"]
    bar_rect = pygame.Rect(work_panel.left + 12, work_panel.top + 72, max_txt_w, 16)
    draw_pixel_box(screen, bar_rect, (16, 18, 26), C_BORDER, 2)
    sec_sfx = per_sec[-1:]
    if w_state in ("coding", "printing") and state.work["gadget_id"] in GADGETS:
        wg = GADGETS[state.work["gadget_id"]]
        prog = min(1.0, state.work["elapsed"] / max(0.01, state.work["total"]))
        rem = max(0.0, state.work["total"] - state.work["elapsed"])
        stage_txt = state.t("stage_code") if w_state == "coding" else state.t("stage_print")
        col = C_NEON_CYAN if w_state == "coding" else C_NEON_PINK
        pygame.draw.rect(screen, col, (bar_rect.left + 2, bar_rect.top + 2, int((bar_rect.width - 4) * prog), bar_rect.height - 4))
        spd = (1.0 + 0.12 * state.rebirths) * state.needs_speed_factor() * state.dev_speed_factor()
        slow = state.needs_speed_factor() < 0.99
        tags = (" " + state.t("tag_slow") if slow else "") + (f" x{spd:.1f}" if abs(spd - 1.0) > 0.04 else "")
        st_txt = f"{stage_txt}{tags}: {wg['name']} ({rem:.1f}{sec_sfx})"
        draw_pixel_text(screen, st_txt, work_panel.left + 12, work_panel.top + 42, C_WARN if slow else C_TEXT, size=f_sm, max_w=max_txt_w)
        if w_state == "coding":
            line_idx = int(state.work["elapsed"] * 2) % len(wg["code_lines"])
            draw_pixel_text(screen, f"> {wg['code_lines'][line_idx]}", work_panel.left + 12, bar_rect.bottom + 10, C_OK, size=f_sm, max_w=max_txt_w)
    elif w_state == "ready" and state.work["gadget_id"] in GADGETS:
        wg = GADGETS[state.work["gadget_id"]]
        pygame.draw.rect(screen, C_OK, bar_rect.inflate(-4, -4))
        draw_pixel_text(screen, f"{state.t('stage_ready')}: {wg['name']}", work_panel.left + 12, work_panel.top + 42, C_OK, size=f_sm, max_w=max_txt_w)
    else:
        info_line = state.t("info_line", part=sel_g["part_name"], cost=sel_g["part_cost"], code=int(sel_g["code_time"]), **{"print": int(sel_g["print_time"])})
        draw_pixel_text(screen, info_line, work_panel.left + 12, work_panel.top + 42, C_MUTED, size=f_sm, max_w=max_txt_w)
        if craft_here:
            inc_line = f"+{sel_g['income'] * state.mult():.1f}${per_sec} {state.t('on_stand_suffix')}"
            draw_pixel_text(screen, inc_line, work_panel.left + 12, bar_rect.bottom + 10, C_MONEY, size=f_sm, max_w=max_txt_w)
        else:
            draw_pixel_text(screen, state.t("only_in_loc", loc=req_loc_name), work_panel.left + 12, bar_rect.bottom + 10, C_WARN, size=f_sm, max_w=max_txt_w)

    can_start = (w_state is None) and state.can_afford_part(state.selected_gadget)
    draw_button(screen, lay["btn_start_code"], state.t("btn_code", cost=sel_g["part_cost"]), f_sm,
                border=C_OK if can_start else C_BORDER, text_col=C_OK if can_start else C_MUTED, disabled=not craft_here)
    ready = w_state == "ready"
    draw_button(screen, lay["btn_collect"], state.t("btn_to_inv_ready") if ready else state.t("btn_to_inv"), f_sm,
                border=C_NEON_CYAN if ready else C_BORDER, text_col=C_NEON_CYAN if ready else C_MUTED, active=ready)
    if inv_cnt > 0:
        draw_button(screen, lay["btn_sell"], state.t("btn_sell", price=state.sell_price(state.selected_gadget)), f_sm,
                    border=C_MONEY, text_col=C_MONEY, active=True)
    else:
        draw_button(screen, lay["btn_sell"], state.t("btn_sell_none"), f_sm, text_col=C_MUTED, disabled=True)
    b_cost = state.boost_cost()
    if b_cost > 0:
        can_b = state.money >= b_cost
        draw_button(screen, lay["btn_boost"], state.t("btn_boost", cost=b_cost), f_sm, border=C_WARN if can_b else C_BORDER,
                    text_col=C_WARN if can_b else C_MUTED, active=can_b)
    else:
        draw_button(screen, lay["btn_boost"], state.t("btn_boost_none"), f_sm, text_col=C_MUTED, disabled=True)
    rep_cost = state.get_next_repair_prompt()
    if rep_cost > 0:
        can_rep = state.money >= rep_cost
        draw_button(screen, lay["btn_repair"], state.t("btn_repair", cost=rep_cost), f_sm,
                    border=C_RED if can_rep else C_WARN, text_col=C_RED if can_rep else C_WARN, active=can_rep)
    else:
        draw_button(screen, lay["btn_repair"], state.t("btn_no_repair"), f_sm, text_col=C_MUTED, disabled=True)

    for g_id, gr in lay["gadget_buttons"].items():
        g = GADGETS[g_id]
        is_local = g["loc"] == state.location
        is_sel = state.selected_gadget == g_id
        tcol = C_TEXT if is_local else C_MUTED
        if is_sel and not is_local:
            tcol = C_WARN
        draw_button(screen, gr, f"{gadget_short(state.language, g_id)} [{state.inventory[g_id]}]", f_sm,
                    active=is_sel, disabled=not is_local, text_col=tcol)

    # ---- нижний ряд
    has_protos = state.has_any_prototypes()
    if state.guest_cooldown > 0.0:
        guest_lbl = state.t("guest_tag_cd", sec=int(math.ceil(state.guest_cooldown)))
    elif state.active_guest:
        guest_lbl = state.t("guest_tag_short", guest=get_guest_label(state.language, state.active_guest))
    else:
        guest_lbl = state.t("btn_guests")
    draw_button(screen, lay["btn_guests"], guest_lbl, f_sm,
                border=C_NEON_PINK if state.active_guest else (C_BORDER if has_protos else (60, 65, 82)),
                text_col=C_NEON_PINK if state.active_guest else (C_TEXT if has_protos else C_MUTED),
                active=bool(state.active_guest), disabled=not has_protos and not state.active_guest)
    draw_button(screen, lay["btn_team"], state.t("btn_team", n=state.devs, max=MAX_DEVS), f_sm,
                border=C_OK if state.devs else C_BORDER, text_col=C_OK if state.devs else C_TEXT, active=state.team_menu_open)
    draw_button(screen, lay["btn_settings"], state.t("btn_settings"), f_sm,
                border=C_NEON_CYAN if state.sound_enabled else C_BORDER, text_col=C_NEON_CYAN if state.sound_enabled else C_TEXT,
                active=state.settings_menu_open)
    if state.rebirthed_once:
        tag = " [100/100]" if state.minigame.completed_100 else f" [W:{state.minigame.wave}/100]"
        draw_button(screen, lay["btn_action_bottom"], f"{state.t('minigame_btn')}{tag}", f_sm, border=C_NEON_CYAN,
                    text_col=C_NEON_CYAN, active=True)
    else:
        reb_ready = state.can_rebirth()
        reb_lbl = state.t("rebirth_ready_btn", mult=state.mult() + 0.85) if reb_ready else state.t("rebirth_locked_btn")
        draw_button(screen, lay["btn_action_bottom"], reb_lbl, f_sm, border=C_NEON_PINK if reb_ready else C_BORDER,
                    text_col=C_NEON_PINK if reb_ready else C_MUTED, active=reb_ready)

    # ---- тост
    if state.toast_timer > 0:
        tr_ = lay["toast_rect"]
        draw_pixel_box(screen, tr_, C_PANEL_HI, C_BORDER, 2)
        draw_text_block(screen, state.toast, tr_.inflate(-6, -4), C_TEXT, f_sm, min_size=10)

    # ---- обучение и подсказки при наведении
    app.tut_rects = draw_tutorial(screen, state, lay, stand_rects, fonts) if not modal_open else None
    if not modal_open and not state.paused:
        tip = get_hover_tip(state, geo, mouse_pos)
        if tip:
            draw_tooltip(screen, tip, mouse_pos, pygame.Rect(0, 0, w, h), int(f_sm * 0.8))

    if state.game_won:
        blit_fade(screen, w, h, (10, 12, 20), 220)
        box = pygame.Rect(int(w * 0.08), int(h * 0.28), int(w * 0.84), int(h * 0.34))
        draw_pixel_box(screen, box, C_PANEL, C_NEON_CYAN, 3)
        draw_pixel_text(screen, state.t("win_title"), box.centerx, box.top + int(box.height * 0.18), C_NEON_CYAN, size=f_lg, align="center", max_w=box.width - 24)
        draw_pixel_text(screen, state.t("win_subtitle"), box.centerx, box.top + int(box.height * 0.42), C_MONEY, size=f_sm, align="center", max_w=box.width - 24)
        restart_btn = pygame.Rect(box.left + 20, box.top + int(box.height * 0.64), box.width - 40, 42)
        draw_button(screen, restart_btn, state.t("btn_restart_full"), f_md, border=C_NEON_PINK, text_col=C_NEON_PINK, active=True)



# =================================================================== ПРИЛОЖЕНИЕ / СЦЕНЫ
class App:
    def __init__(self):
        self.scene = "loading"       # loading | menu | name | splash | game
        self.loading = LoadingScreen()
        self.splash = StartSplash()
        self.draft_name = ""
        self.confirm = None          # None | "new" | "restart"
        self.about_open = False
        self.drag = None             # "music" | "sfx"
        self.tut_rects = None
        self.fullscreen = False
        self.windowed_size = (INIT_W, INIT_H)


def get_win_restart_rect(w, h):
    box = pygame.Rect(int(w * 0.08), int(h * 0.28), int(w * 0.84), int(h * 0.34))
    return pygame.Rect(box.left + 20, box.top + int(box.height * 0.64), box.width - 40, 42)


def toggle_fullscreen(app):
    global screen
    try:
        if not app.fullscreen:
            app.windowed_size = screen.get_size()
            screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            screen = pygame.display.set_mode(app.windowed_size, pygame.RESIZABLE)
        app.fullscreen = not app.fullscreen
    except pygame.error:
        pass


def begin_new_game(state, app):
    state.reset_all(keep_rebirths=False, delete_save=True, keep_name=False, keep_language=True)
    state.name_chosen = False
    state.save_game()
    app.draft_name = ""
    app.scene = "name"


def desired_music(state, app):
    if app.scene in ("loading", "menu", "name", "splash"):
        return "menu"
    if state.hospital.active:
        return None
    if state.intro_cutscene.active or state.minigame.active or state.minigame.game_over:
        return "space"
    return "game"


def set_paused(state, flag):
    if state.paused != flag:
        state.paused = flag
        play_sfx("pause_on" if flag else "pause_off")


def quit_game(state):
    state.save_game()
    pygame.quit()
    sys.exit()


def any_modal_open(state, app):
    return bool(app.confirm or app.about_open or state.settings_menu_open or state.team_menu_open
                or state.guests_menu_open or state.printer_menu_open or state.yt_menu_open or state.paused)


def handle_settings_click(state, app, pos, w, h):
    """Клик внутри окна настроек. Возвращает True если обработан."""
    r = get_settings_modal_rects(w, h)
    if r["toggle_r"].collidepoint(pos):
        state.toggle_sound()
    elif r["music_bar"].inflate(0, 16).collidepoint(pos):
        app.drag = "music"
        state.set_music_volume(slider_value_from_x(r["music_bar"], pos[0]))
    elif r["sfx_bar"].inflate(0, 16).collidepoint(pos):
        app.drag = "sfx"
        state.set_sfx_volume(slider_value_from_x(r["sfx_bar"], pos[0]))
    elif r["about_r"].collidepoint(pos):
        app.about_open = True
        play_sfx("ui_click")
    else:
        for code, lr in r["lang_rects"].items():
            if lr.collidepoint(pos):
                state.set_language(code)
                return True
        if r["close_r"].collidepoint(pos) or not r["box"].collidepoint(pos):
            state.settings_menu_open = False
            state.save_game()
            play_sfx("ui_click")
    return True


def handle_settings_drag(state, app, pos, w, h):
    if app.drag:
        r = get_settings_modal_rects(w, h)
        if app.drag == "music":
            state.set_music_volume(slider_value_from_x(r["music_bar"], pos[0]))
        else:
            state.set_sfx_volume(slider_value_from_x(r["sfx_bar"], pos[0]))


def handle_shared_modals(event, state, app, w, h):
    """Окна, общие для меню и игры: подтверждение, «Об игре», настройки. True — событие поглощено."""
    if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and app.drag:
        app.drag = None
        play_sfx("ui_click")
        state.save_game()
        return True
    if event.type == pygame.MOUSEMOTION and app.drag:
        handle_settings_drag(state, app, event.pos, w, h)
        return True
    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
        if app.confirm:
            app.confirm = None
            return True
        if app.about_open:
            app.about_open = False
            return True
        if state.settings_menu_open:
            state.settings_menu_open = False
            state.save_game()
            return True
        return False
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        pos = event.pos
        if app.confirm:
            r = get_confirm_rects(w, h)
            kind = app.confirm
            if r["yes_r"].collidepoint(pos):
                app.confirm = None
                if kind == "new":
                    begin_new_game(state, app)
                elif kind == "restart":
                    state.paused = False
                    state.restart_from_beginning(on_reset=lambda: (setattr(app, "scene", "name"), setattr(app, "draft_name", "")))
                play_sfx("ui_click")
            elif r["no_r"].collidepoint(pos) or not r["box"].collidepoint(pos):
                app.confirm = None
                play_sfx("ui_click")
            return True
        if app.about_open:
            r = get_about_rects(w, h)
            if r["close_r"].collidepoint(pos) or not r["box"].collidepoint(pos):
                app.about_open = False
                play_sfx("ui_click")
            return True
        if state.settings_menu_open:
            return handle_settings_click(state, app, pos, w, h)
    if app.confirm or app.about_open or state.settings_menu_open:
        return event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.KEYDOWN)
    return False


def handle_menu_event(event, state, app, w, h):
    if handle_shared_modals(event, state, app, w, h):
        return
    if event.type == pygame.KEYDOWN:
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if state.name_chosen:
                enter_game_from_menu(state, app)
            elif True:
                begin_new_game(state, app)
        elif event.key == pygame.K_ESCAPE:
            quit_game(state)
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        r = get_menu_rects(w, h)
        pos = event.pos
        if r["continue"].collidepoint(pos) and state.name_chosen:
            enter_game_from_menu(state, app)
        elif r["new"].collidepoint(pos):
            play_sfx("ui_click")
            if state.name_chosen:
                app.confirm = "new"
            else:
                begin_new_game(state, app)
        elif r["settings"].collidepoint(pos):
            play_sfx("ui_click")
            state.settings_menu_open = True
        elif r["about"].collidepoint(pos):
            play_sfx("ui_click")
            app.about_open = True
        elif r["quit"].collidepoint(pos):
            quit_game(state)


def enter_game_from_menu(state, app):
    play_sfx("ui_click")
    state.paused = False
    state.transition.trigger(color=C_NEON_CYAN, label=state.player_name, duration=0.40)
    state.notify(state.t("save_loaded_toast"), duration=3.0)
    app.scene = "game"


def handle_name_event(event, state, app, w, h, name_ui):
    if handle_shared_modals(event, state, app, w, h):
        return
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE:
            app.scene = "menu"
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            start_after_name(state, app)
        elif event.key == pygame.K_BACKSPACE:
            if app.draft_name:
                app.draft_name = app.draft_name[:-1]
                play_sfx("ui_click")
        elif (not IS_ANDROID) and event.unicode and event.unicode.isprintable() and len(app.draft_name) < 16:
            app.draft_name += event.unicode
            play_sfx("ui_click")
    elif IS_ANDROID and event.type == pygame.TEXTINPUT:
        for ch in event.text:
            if ch.isprintable() and len(app.draft_name) < 16:
                app.draft_name += ch
        play_sfx("ui_click")
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and name_ui is not None:
        pos = event.pos
        if name_ui["start_r"].collidepoint(pos):
            start_after_name(state, app)
        elif name_ui["back_r"].collidepoint(pos):
            if app.draft_name:
                app.draft_name = app.draft_name[:-1]
                play_sfx("ui_click")
        elif name_ui["clear_r"].collidepoint(pos):
            app.draft_name = ""
            play_sfx("ui_click")
        else:
            for pname, pr in name_ui["preset_rects"].items():
                if pr.collidepoint(pos):
                    app.draft_name = pname
                    play_sfx("ui_click")
                    break


def start_after_name(state, app):
    play_sfx("ui_click")
    state.confirm_player_name(app.draft_name)
    app.scene = "splash"
    app.splash.start()


def handle_game_event(event, state, app, lay, geo, w, h):
    if state.hospital.active:
        return
    if handle_shared_modals(event, state, app, w, h):
        return

    # ---- клавиатура
    if event.type == pygame.KEYDOWN:
        key = event.key
        other_modal = state.team_menu_open or state.guests_menu_open or state.printer_menu_open or state.yt_menu_open
        if key == pygame.K_ESCAPE:
            if other_modal:
                state.team_menu_open = state.guests_menu_open = state.printer_menu_open = state.yt_menu_open = False
                play_sfx("ui_click")
            else:
                set_paused(state, not state.paused)
            return
        if key == pygame.K_p and not other_modal:
            set_paused(state, not state.paused)
            return
        if state.paused or other_modal or state.game_won:
            return
        in_mg = state.minigame.active or state.minigame.game_over or state.intro_cutscene.active
        if in_mg:
            return
        gids = list(GADGETS.keys())
        if pygame.K_1 <= key <= pygame.K_6 and key - pygame.K_1 < len(gids):
            g_id = gids[key - pygame.K_1]
            state.selected_gadget = g_id
            play_sfx("ui_click")
            if GADGETS[g_id]["loc"] != state.location:
                state.notify(state.t("select_wrong_loc", gadget=GADGETS[g_id]["name"],
                                     loc=get_location_label(state.language, GADGETS[g_id]["loc"])))
        elif key == pygame.K_c:
            state.start_coding(state.selected_gadget)
        elif key == pygame.K_e:
            state.collect_work_to_inventory()
        elif key == pygame.K_v:
            state.sell_from_inventory()
        elif key == pygame.K_b:
            state.boost_work()
        elif key == pygame.K_r:
            state.repair_current_location_issue()
        elif key == pygame.K_g:
            if state.has_any_prototypes():
                state.guests_menu_open = True
                play_sfx("ui_click")
            else:
                play_sfx("ui_warn")
                state.notify(state.t("need_proto_guest"))
        elif key == pygame.K_t:
            state.team_menu_open = True
            play_sfx("ui_click")
        elif key == pygame.K_m:
            state.toggle_sound()
        return

    # ---- минигра
    if state.intro_cutscene.active:
        return
    if state.minigame.game_over or state.minigame.active:
        if state.paused:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                handle_pause_click(event.pos, state, app, w, h, can_restart=False)
            return
        if state.minigame.game_over:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                go = get_minigame_gameover_rects(w, h)
                if go["retry_r"].collidepoint(event.pos):
                    state.retry_minigame_from_wave_one()
                elif go["room_r"].collidepoint(event.pos):
                    state.return_minigame_to_room()
            return
        mg = state.minigame
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if get_minigame_exit_rect(w, h).collidepoint(event.pos):
                mg.active = False
                mg.hazards = []
                mg.last_pointer = None
                play_sfx("ui_click")
                state.notify(state.t("minigame_exit"))
                state.save_game()
            else:
                mg.last_pointer = event.pos
        elif event.type == pygame.MOUSEMOTION and (event.buttons[0] or pygame.mouse.get_pressed()[0]):
            if mg.last_pointer is not None:
                mg.apply_drag(event.pos[0] - mg.last_pointer[0], event.pos[1] - mg.last_pointer[1], w, h)
            mg.last_pointer = event.pos
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            mg.last_pointer = None
        return

    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
        if not any_modal_open(state, app) and not state.game_won:
            for idx, sr in enumerate(geo["stands"]):
                if get_stand_visual_rect(sr, geo["s"]).inflate(6, 6).collidepoint(event.pos):
                    state.sell_from_stand(idx)
                    break
        return
    if not (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
        return
    pos = event.pos

    # ---- пауза
    if state.paused:
        handle_pause_click(pos, state, app, w, h, can_restart=True)
        return

    # ---- окна
    if state.printer_menu_open:
        r = get_printer_modal_rects(w, h)
        if r["close_r"].collidepoint(pos) or not r["box"].collidepoint(pos):
            state.printer_menu_open = False
            play_sfx("ui_click")
        elif r["click_r"].collidepoint(pos):
            state.click_money_printer()
        return
    if state.team_menu_open:
        r = get_team_rects(w, h)
        if r["hire_r"].collidepoint(pos):
            state.hire_dev()
        elif r["fire_r"].collidepoint(pos):
            state.fire_dev()
        elif r["close_r"].collidepoint(pos) or not r["box"].collidepoint(pos):
            state.team_menu_open = False
            play_sfx("ui_click")
        return
    if state.yt_menu_open:
        r = get_yt_rects(w, h)
        if r["sub_r"].collidepoint(pos):
            state.yt_subscribe()
        elif r["close_r"].collidepoint(pos) or not r["box"].collidepoint(pos):
            state.yt_menu_open = False
            play_sfx("ui_click")
        return
    if state.guests_menu_open:
        r = get_guests_modal_rects(w, h)
        for gkey, gr in r["guest_rects"].items():
            if gr.collidepoint(pos):
                state.set_guest(gkey)
                return
        if r["remove_r"].collidepoint(pos):
            state.set_guest(None)
        elif r["close_r"].collidepoint(pos) or not r["box"].collidepoint(pos):
            state.guests_menu_open = False
            play_sfx("ui_click")
        return
    if state.game_won:
        if get_win_restart_rect(w, h).collidepoint(pos):
            state.restart_from_beginning(on_reset=lambda: (setattr(app, "scene", "name"), setattr(app, "draft_name", "")))
        return

    # ---- обучение
    tr_ = app.tut_rects
    if tr_ and state.tutorial_active():
        if tr_["next_r"].collidepoint(pos):
            state.tutorial_advance()
            return
        if tr_["skip_r"].collidepoint(pos):
            state.tutorial_skip()
            return

    # ---- игровое поле
    if lay["btn_pause"].collidepoint(pos):
        set_paused(state, True)
        return
    if state.location == "room":
        if geo["fridge"].inflate(10, 10).collidepoint(pos):
            state.target_norm = (0.18, 0.42)
            state.use_fridge()
            return
        if geo["toilet"].inflate(10, 10).collidepoint(pos):
            state.target_norm = (0.18, 0.80)
            state.use_toilet()
            return
        if geo["printer"].inflate(10, 10).collidepoint(pos):
            state.open_money_printer()
            return
        if geo["pc"].inflate(6, 6).collidepoint(pos):
            state.open_yt()
            return
        if geo["ns"].inflate(6, 6).collidepoint(pos):
            wd = geo["world"]
            ft = get_floor_top(wd)
            fh = max(32, wd.bottom - ft - 12)
            nx = max(0.10, min(0.90, (geo["ns"].centerx - wd.left) / float(max(1, wd.width))))
            ny = max(0.18, min(0.88, (geo["ns"].bottom + 8 - ft) / float(fh)))
            state.start_blade_egg((nx, ny))
            return

    cur_stands = state.stands.get(state.location) or []
    for idx, sr in enumerate(geo["stands"]):
        if idx < len(cur_stands) and cur_stands[idx] is not None and get_remove_cross_rect(sr).collidepoint(pos):
            state.remove_from_stand(idx)
            return
    for loc_id, r in lay["loc_buttons"].items():
        if r.collidepoint(pos):
            state.switch_location(loc_id)
            return
    for idx, sr in enumerate(geo["stands"]):
        if sr.collidepoint(pos):
            state.place_on_stand(idx)
            return
    if geo["npc"].collidepoint(pos):
        play_sfx("ui_click")
        state.npc_say(state.npc_pick_line())
        state.npc_next_comment = random.uniform(14.0, 24.0)
        return
    world = geo["world"]
    if world.collidepoint(pos):
        floor_top = get_floor_top(world)
        nx = (pos[0] - world.left) / max(1, world.width)
        ny = (pos[1] - floor_top) / max(1, world.bottom - floor_top)
        state.target_norm = (max(0.10, min(0.90, nx)), max(0.18, min(0.88, ny)))
        return
    if lay["btn_start_code"].collidepoint(pos):
        state.start_coding(state.selected_gadget)
        return
    if lay["btn_collect"].collidepoint(pos):
        state.collect_work_to_inventory()
        return
    if lay["btn_sell"].collidepoint(pos):
        state.sell_from_inventory()
        return
    if lay["btn_boost"].collidepoint(pos):
        state.boost_work()
        return
    if lay["btn_repair"].collidepoint(pos):
        state.repair_current_location_issue()
        return
    for g_id, gr in lay["gadget_buttons"].items():
        if gr.collidepoint(pos):
            state.selected_gadget = g_id
            play_sfx("ui_click")
            if GADGETS[g_id]["loc"] != state.location:
                state.notify(state.t("select_wrong_loc", gadget=GADGETS[g_id]["name"],
                                     loc=get_location_label(state.language, GADGETS[g_id]["loc"])))
            return
    if lay["btn_guests"].collidepoint(pos):
        if not state.has_any_prototypes():
            play_sfx("ui_warn")
            state.notify(state.t("need_proto_guest"))
        else:
            state.guests_menu_open = True
            play_sfx("ui_click")
        return
    if lay["btn_team"].collidepoint(pos):
        state.team_menu_open = True
        play_sfx("ui_click")
        return
    if lay["btn_settings"].collidepoint(pos):
        state.settings_menu_open = True
        play_sfx("ui_click")
        return
    if lay["btn_action_bottom"].collidepoint(pos):
        if state.rebirthed_once:
            state.launch_minigame_with_cutscene()
        else:
            state.do_rebirth()


def handle_pause_click(pos, state, app, w, h, can_restart):
    r = get_pause_rects(w, h, can_restart)
    if r["resume"].collidepoint(pos) or not r["box"].collidepoint(pos):
        set_paused(state, False)
    elif r["settings"].collidepoint(pos):
        play_sfx("ui_click")
        state.settings_menu_open = True
    elif can_restart and r["restart"].collidepoint(pos):
        play_sfx("ui_click")
        app.confirm = "restart"
    elif r["menu"].collidepoint(pos):
        play_sfx("ui_click")
        state.save_game()
        state.paused = False
        state.settings_menu_open = False
        app.scene = "menu"


# =================================================================== ГЛАВНЫЙ ЦИКЛ
def main():
    global screen
    state = GameState()
    app = App()
    android_text_input_active = False
    focus_lost = getattr(pygame, "WINDOWFOCUSLOST", None)
    legacy_resize = int(pygame.version.ver.split(".")[0]) < 2

    while True:
        surf = pygame.display.get_surface()
        if surf is not None:
            screen = surf
        w, h = screen.get_size()
        scale_f = min(w / 540.0, h / 960.0)
        fonts = get_fonts(scale_f)
        dt = clock.tick(FPS) / 1000.0
        mouse_pos = pygame.mouse.get_pos()

        MUSIC.poll()
        MUSIC.set_track(desired_music(state, app))

        lay = compute_layout(w, h)
        geo = compute_geo(state, lay)
        if IS_ANDROID:
            want_ime = (app.scene == "name") and not (state.settings_menu_open or app.about_open or app.confirm)
            if want_ime != android_text_input_active:
                android_text_input_active = want_ime
                try:
                    if want_ime:
                        pygame.key.start_text_input()
                    else:
                        pygame.key.stop_text_input()
                except pygame.error:
                    pass
        name_ui = None
        if app.scene == "name":
            # координаты нужны обработчику событий до отрисовки
            name_ui = draw_name_select_screen(screen, app.draft_name, w, h, fonts, lang=state.language)

        # ----- события
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                quit_game(state)
            if event.type == pygame.VIDEORESIZE:
                if legacy_resize:
                    screen = pygame.display.set_mode((max(360, event.w), max(480, event.h)), pygame.RESIZABLE)
                continue
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F11 and not IS_ANDROID:
                toggle_fullscreen(app)
                continue
            if (focus_lost is not None and event.type == focus_lost) or \
                    (event.type == getattr(pygame, "APP_WILLENTERBACKGROUND", -1)):
                state.save_game()
                if app.scene == "game" and state.name_chosen and not state.hospital.active:
                    set_paused(state, True)
                continue
            if event.type == pygame.KEYDOWN and event.key == getattr(pygame, "K_AC_BACK", -1):
                event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0)
            if app.scene == "loading":
                continue
            if app.scene == "game" and state.transition.active:
                continue
            if app.scene == "menu":
                handle_menu_event(event, state, app, w, h)
            elif app.scene == "name":
                handle_name_event(event, state, app, w, h, name_ui)
            elif app.scene == "splash":
                if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                    app.splash.skip()
            elif app.scene == "game":
                handle_game_event(event, state, app, lay, geo, w, h)

        # ----- обновление
        if app.scene == "loading":
            app.loading.update(dt)
            if app.loading.finished:
                app.scene = "menu"
        elif app.scene == "splash":
            def _after_splash():
                app.scene = "game"
                state.notify(state.t("name_greet", name=state.player_name), duration=3.5)
            app.splash.update(dt, _after_splash)
        elif app.scene == "game":
            if state.transition.active:
                state.transition.update(min(dt, 0.1))
            if not state.paused:
                mx = my = 0.0
                keys = pygame.key.get_pressed()
                if state.name_chosen and not any_modal_open(state, app) and not state.hospital.active:
                    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                        mx -= 1.0
                    if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                        mx += 1.0
                    if keys[pygame.K_UP] or keys[pygame.K_w]:
                        my -= 1.0
                    if keys[pygame.K_DOWN] or keys[pygame.K_s]:
                        my += 1.0
                mg = state.minigame
                if state.name_chosen and mg.active and not mg.game_over and not state.intro_cutscene.active \
                        and not any_modal_open(state, app) and (mx != 0.0 or my != 0.0):
                    ln = math.hypot(mx, my)
                    mg.apply_drag((mx / ln) * 0.72 * dt * w, (my / ln) * 0.72 * dt * h, w, h)
                    mx = my = 0.0
                state.update(dt, (mx, my))
        else:
            if state.toast_timer > 0:
                state.toast_timer = max(0.0, state.toast_timer - dt)

        # ----- отрисовка
        if app.scene == "loading":
            draw_loading_screen(screen, state, app.loading, w, h, fonts)
        elif app.scene == "menu":
            draw_menu_screen(screen, state, app, w, h, fonts)
        elif app.scene == "name":
            pass  # уже нарисовано выше (нужны прямоугольники для событий)
        elif app.scene == "splash":
            draw_splash_screen(screen, state, app.splash, w, h, fonts)
        else:
            in_main = True
            if state.hospital.active:
                draw_hospital_screen(screen, state, w, h, fonts)
                in_main = False
            elif state.intro_cutscene.active:
                draw_intro_cutscene_screen(screen, state, w, h, fonts)
                in_main = False
            elif state.minigame.active or state.minigame.game_over:
                draw_minigame_screen(screen, state, w, h, fonts)
                in_main = False
            if in_main:
                draw_game_view(screen, state, app, lay, geo, fonts, w, h, mouse_pos, any_modal_open(state, app))
                if state.printer_menu_open:
                    draw_printer_modal(screen, state, w, h, fonts)
                if state.guests_menu_open:
                    draw_guests_modal(screen, state, w, h, fonts)
                if state.team_menu_open:
                    draw_team_modal(screen, state, w, h, fonts)
                if state.yt_menu_open:
                    draw_yt_modal(screen, state, w, h, fonts)
            if state.paused:
                draw_pause_modal(screen, state, w, h, fonts, can_restart=in_main)

        if app.scene in ("menu", "game", "name"):
            if state.settings_menu_open:
                draw_settings_modal(screen, state, w, h, fonts)
            if app.about_open:
                draw_about_modal(screen, state, w, h, fonts)
            if app.confirm:
                draw_confirm_modal(screen, state, app.confirm, w, h, fonts)
        draw_transition_overlay(screen, state.transition, w, h, fonts)
        pygame.display.flip()


if __name__ == "__main__":
    main()
