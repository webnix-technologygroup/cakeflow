import asyncio
import logging
import os
import re
from datetime import date, datetime, timedelta

import httpx
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
API = os.getenv("BACKEND_URL", "http://backend:8000/api").rstrip("/")
MANAGER = os.getenv("TELEGRAM_MANAGER_USERNAME", "cake_manager")
BOT_MODE = os.getenv("BOT_MODE", "polling").strip().lower()
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/telegram/webhook").strip() or "/telegram/webhook"
if not WEBHOOK_PATH.startswith("/"):
    WEBHOOK_PATH = "/" + WEBHOOK_PATH
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
PAYMENT_CARD = os.getenv("DEMO_PAYMENT_CARD", "4444 1111 2222 3333")
PAYMENT_RECIPIENT = os.getenv("DEMO_PAYMENT_RECIPIENT", "WEBNIX CakeFlow Demo")
PAYMENT_BANK = os.getenv("DEMO_PAYMENT_BANK", "Demo Bank")

STATUS = {
    "NEW": ("Новая заявка", "🪄"),
    "WAITING_CONFIRMATION": ("Ждёт подтверждения", "⏳"),
    "CONFIRMED": ("Подтверждена", "✅"),
    "WAITING_PREPAYMENT": ("Ожидает предоплаты", "💳"),
    "PAID": ("Оплачена", "🧾"),
    "IN_PROGRESS": ("Готовим", "👩‍🍳"),
    "READY": ("Готова", "🎀"),
    "IN_DELIVERY": ("В пути", "🚕"),
    "COMPLETED": ("Завершена", "💚"),
    "CANCELLED": ("Отменена", "⚪️"),
}
CONTACT_LABEL = {"TELEGRAM": "Telegram", "PHONE": "Телефон", "WHATSAPP": "WhatsApp"}
DELIVERY_LABEL = {"DELIVERY": "Доставка", "PICKUP": "Самовывоз"}
PAYMENT_LABEL = {"CASH": "Наличными при получении", "CARD": "Картой при получении"}


class Flow(StatesGroup):
    category = State()
    product = State()
    weight = State()
    filling = State()
    design = State()
    photos = State()
    required_date = State()
    delivery = State()
    address = State()
    phone = State()
    contact = State()
    payment_method = State()
    confirm = State()
    repeat_confirm = State()


STEPS = {
    Flow.category: (1, "Категория"),
    Flow.product: (2, "Изделие"),
    Flow.weight: (3, "Вес"),
    Flow.filling: (4, "Начинка"),
    Flow.design: (5, "Оформление"),
    Flow.photos: (6, "Референсы"),
    Flow.required_date: (7, "Дата"),
    Flow.delivery: (8, "Получение"),
    Flow.address: (9, "Адрес"),
    Flow.phone: (10, "Контакты"),
    Flow.contact: (11, "Связь"),
    Flow.payment_method: (12, "Оплата"),
    Flow.confirm: (13, "Проверка"),
}


def progress(state_cls, hint=""):
    number, title = STEPS[state_cls]
    bar = "●" * number + "○" * (13 - number)
    tail = f"\n\n<i>{hint}</i>" if hint else ""
    return f"<b>Шаг {number} из 13 · {title}</b>\n<code>{bar}</code>{tail}"


def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✨ Оформить заказ")],
            [KeyboardButton(text="🍰 Каталог"), KeyboardButton(text="📦 Мои заказы")],
            [KeyboardButton(text="🔁 Повторить заказ"), KeyboardButton(text="💬 Менеджер")],
            [KeyboardButton(text="☰ Ещё")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие…",
    )


def inline(rows):
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=text, callback_data=data) for text, data in row] for row in rows]
    )


def flow_keyboard(items, cols=1, back=None):
    rows = [items[i : i + cols] for i in range(0, len(items), cols)]
    controls = []
    if back:
        controls.append(("← Назад", back))
    controls.append(("Отменить", "flow:cancel_confirm"))
    rows.append(controls)
    return inline(rows)


def more_menu():
    return inline(
        [
            [("❓ Помощь и FAQ", "nav:help")],
            [("⚙️ Настройки", "nav:settings"), ("ℹ️ О сервисе", "nav:about")],
            [("💬 Написать менеджеру", "nav:manager")],
        ]
    )


async def api(method, path, **kwargs):
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.request(method, API + path, **kwargs)
        response.raise_for_status()
        return response.json()


async def safe_catalog(message):
    wait = await message.answer("⏳ Загружаем свежий каталог…")
    try:
        data = await api("GET", "/catalog")
        await wait.delete()
        return data
    except (httpx.HTTPError, KeyError):
        await wait.edit_text(
            "<b>Не удалось открыть каталог</b>\n\nПроверьте подключение и попробуйте ещё раз через минуту.",
            parse_mode="HTML",
            reply_markup=inline([[("Повторить", "nav:catalog")], [("Менеджер", "nav:manager")]]),
        )
        return None


async def home(message, first=False):
    name = message.from_user.first_name if message.from_user else ""
    title = f"<b>Добро пожаловать, {name}! ✨</b>" if first else "<b>Главное меню</b>"
    await message.answer(
        f"{title}\n\n"
        "CakeFlow помогает заказать десерт без долгой переписки. "
        "Выберите изделие, начинку и оформление — мы сохраним заявку и покажем её статус.\n\n"
        "<b>Что можно сделать:</b>\n"
        "• оформить индивидуальный заказ за 3–5 минут;\n"
        "• посмотреть актуальный каталог и цены;\n"
        "• проверить готовность или повторить прошлый заказ.\n\n"
        "Начните с кнопки <b>«✨ Оформить заказ»</b>.\n\n<code>Создано WEBNIX Technology Group</code>",
        parse_mode="HTML",
        reply_markup=main_menu(),
    )


async def cancel_flow(obj, state, confirmed=False):
    target = obj.message if isinstance(obj, CallbackQuery) else obj
    if not confirmed:
        await target.answer(
            "<b>Отменить оформление?</b>\n\nВведённые данные не сохранятся.",
            parse_mode="HTML",
            reply_markup=inline([[("Да, отменить", "flow:cancel")], [("Продолжить", "flow:continue")]]),
        )
        if isinstance(obj, CallbackQuery):
            await obj.answer()
        return
    await state.clear()
    await target.answer("Оформление отменено. Вы вернулись в главное меню.", reply_markup=main_menu())
    if isinstance(obj, CallbackQuery):
        await obj.answer("Отменено")


dp = Dispatcher()


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    await home(message, first=True)


@dp.message(Command("menu"))
async def menu_command(message: Message, state: FSMContext):
    await state.clear()
    await home(message)


@dp.message(Command("help"))
@dp.message(F.text == "☰ Ещё")
async def more(message: Message):
    await message.answer(
        "<b>Полезные разделы</b>\n\nПодсказки по заказу, настройки уведомлений и информация о CakeFlow.",
        parse_mode="HTML",
        reply_markup=more_menu(),
    )


@dp.callback_query(F.data == "flow:cancel_confirm")
async def cancel_confirm(callback: CallbackQuery, state: FSMContext):
    await cancel_flow(callback, state)


@dp.callback_query(F.data == "flow:cancel")
async def cancel_yes(callback: CallbackQuery, state: FSMContext):
    await cancel_flow(callback, state, confirmed=True)


@dp.callback_query(F.data == "flow:continue")
async def continue_flow(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer("Продолжаем")


@dp.callback_query(F.data == "nav:help")
async def help_callback(callback: CallbackQuery):
    await callback.message.edit_text(
        "<b>Помощь и частые вопросы</b>\n\n"
        "<b>Как считается цена?</b>\nПредварительно — по весу, базовой цене и выбранной начинке. Менеджер подтвердит итог после согласования декора.\n\n"
        "<b>Можно изменить заказ?</b>\nДа. Напишите менеджеру и укажите номер заказа.\n\n"
        "<b>Какие фото подходят?</b>\nДо 5 изображений с примерами цвета, формы или декора.\n\n"
        "<b>Как узнать статус?</b>\nОткройте «📦 Мои заказы». При изменении статуса бот также пришлёт уведомление.\n\n"
        "<b>Примеры описания:</b>\n"
        "• «Молочный торт, минималистичные ромашки, надпись “18”»;\n"
        "• «Космическая тема в сине-серебряной гамме».",
        parse_mode="HTML",
        reply_markup=inline([[("← К разделам", "nav:more")], [("Написать менеджеру", "nav:manager")]]),
    )
    await callback.answer()


@dp.callback_query(F.data == "nav:settings")
async def settings_callback(callback: CallbackQuery):
    await callback.message.edit_text(
        "<b>Настройки</b>\n\n"
        "🔔 <b>Статусы заказов</b> — бот присылает важные изменения автоматически.\n"
        "📱 <b>Контакт</b> — номер можно обновить при следующем заказе.\n"
        "🌐 <b>Язык</b> — русский.\n\n"
        "Чтобы отключить уведомления, используйте настройки чата Telegram. Мы не отправляем рекламные рассылки.",
        parse_mode="HTML",
        reply_markup=inline([[("← К разделам", "nav:more")]]),
    )
    await callback.answer()


@dp.callback_query(F.data == "nav:about")
async def about_callback(callback: CallbackQuery):
    await callback.message.edit_text(
        "<b>О CakeFlow</b>\n\n"
        "Цифровой помощник небольшой кондитерской. Мы собрали каталог, оформление заявки и статусы в одном аккуратном сценарии.\n\n"
        "Версия 1.1 · Ваши данные используются только для обработки заказа.",
        parse_mode="HTML",
        reply_markup=inline([[("← К разделам", "nav:more")]]),
    )
    await callback.answer()


@dp.callback_query(F.data == "nav:more")
async def more_callback(callback: CallbackQuery):
    await callback.message.edit_text("<b>Полезные разделы</b>\n\nВыберите, что хотите узнать.", parse_mode="HTML", reply_markup=more_menu())
    await callback.answer()


@dp.message(F.text == "💬 Менеджер")
@dp.callback_query(F.data == "nav:manager")
async def manager_handler(event):
    message = event.message if isinstance(event, CallbackQuery) else event
    await message.answer(
        "<b>Связь с менеджером</b>\n\n"
        "Напишите, если нужно изменить заказ, уточнить сложный декор или согласовать срочную дату. "
        "Чтобы мы ответили быстрее, приложите номер заказа.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Открыть чат в Telegram ↗", url="https://t.me/" + MANAGER)]]
        ),
    )
    if isinstance(event, CallbackQuery):
        await event.answer()


@dp.message(F.text.in_({"✨ Оформить заказ", "🍰 Каталог"}))
async def begin(message: Message, state: FSMContext):
    catalog = await safe_catalog(message)
    if not catalog:
        return
    if message.text == "🍰 Каталог":
        active = [c for c in catalog["categories"] if c["is_active"]]
        await message.answer(
            "<b>Каталог десертов</b>\n\nВыберите категорию — покажем состав и ориентировочную цену. Финальную стоимость подтвердит менеджер после обсуждения декора.",
            parse_mode="HTML",
            reply_markup=inline([[(f"{c['name']} · {len([p for p in c['products'] if p['is_active']])}", f"catalog:{c['id']}")] for c in active]),
        )
        return
    await state.clear()
    await state.update_data(catalog=catalog, files=[])
    await state.set_state(Flow.category)
    await message.answer(
        progress(Flow.category, "Сначала определимся с типом десерта.") + "\n\n<b>Что будем готовить?</b>",
        parse_mode="HTML",
        reply_markup=flow_keyboard([(c["name"], f"cat:{c['id']}") for c in catalog["categories"] if c["is_active"]]),
    )


@dp.callback_query(F.data.startswith("catalog:"), F.data != "catalog:order")
async def catalog_category(callback: CallbackQuery):
    catalog = await safe_catalog(callback.message)
    if not catalog:
        return
    cid = int(callback.data.split(":")[1])
    category = next(c for c in catalog["categories"] if c["id"] == cid)
    products = [p for p in category["products"] if p["is_active"]]
    text = [f"<b>{category['name']}</b>", category.get("description") or "Десерты на заказ.", ""]
    for product in products:
        text.append(f"<b>{product['name']}</b> · от {product['base_price']} ₴/кг\n{product.get('description') or 'Описание уточнит менеджер.'}")
    await callback.message.answer("\n\n".join(text), parse_mode="HTML", reply_markup=inline([[('✨ Заказать', 'catalog:order')]]))
    await callback.answer()


@dp.callback_query(F.data == "catalog:order")
async def catalog_order(callback: CallbackQuery, state: FSMContext):
    catalog = await safe_catalog(callback.message)
    if catalog:
        await state.clear()
        await state.update_data(catalog=catalog, files=[])
        await state.set_state(Flow.category)
        await callback.message.answer(progress(Flow.category, "Сначала определимся с типом десерта.") + "\n\n<b>Что будем готовить?</b>", parse_mode="HTML", reply_markup=flow_keyboard([(c["name"], f"cat:{c['id']}") for c in catalog["categories"] if c["is_active"]]))
    await callback.answer()


@dp.callback_query(Flow.category, F.data.startswith("cat:"))
async def choose_category(callback: CallbackQuery, state: FSMContext):
    cid = int(callback.data.split(":")[1])
    data = await state.get_data()
    category = next(x for x in data["catalog"]["categories"] if x["id"] == cid)
    await state.update_data(category_id=cid, category_name=category["name"])
    await state.set_state(Flow.product)
    products = [p for p in category["products"] if p["is_active"]]
    await callback.message.edit_text(
        progress(Flow.product, "Цена указана за 1 кг до учёта начинки.") + f"\n\n<b>{category['name']}</b>\nВыберите изделие:",
        parse_mode="HTML",
        reply_markup=flow_keyboard([(f"{p['name']} · {p['base_price']} ₴", f"prod:{p['id']}") for p in products], back="back:category"),
    )
    await callback.answer()


@dp.callback_query(Flow.product, F.data == "back:category")
async def back_category(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.set_state(Flow.category)
    await callback.message.edit_text(progress(Flow.category) + "\n\n<b>Что будем готовить?</b>", parse_mode="HTML", reply_markup=flow_keyboard([(c["name"], f"cat:{c['id']}") for c in data["catalog"]["categories"] if c["is_active"]]))
    await callback.answer()


@dp.callback_query(Flow.product, F.data.startswith("prod:"))
async def choose_product(callback: CallbackQuery, state: FSMContext):
    pid = int(callback.data.split(":")[1])
    data = await state.get_data()
    products = sum([x["products"] for x in data["catalog"]["categories"]], [])
    product = next(x for x in products if x["id"] == pid)
    await state.update_data(product_id=pid, product_name=product["name"])
    await state.set_state(Flow.weight)
    await callback.message.edit_text(
        progress(Flow.weight, "Обычно на одного гостя рассчитывают 150–200 г.") + "\n\n<b>Какой вес нужен?</b>\nВведите число, например <code>2.5</code>.",
        parse_mode="HTML",
        reply_markup=flow_keyboard([("1 кг", "weight:1"), ("1.5 кг", "weight:1.5"), ("2 кг", "weight:2")], cols=3, back="back:product"),
    )
    await callback.answer()


@dp.callback_query(Flow.weight, F.data.startswith("weight:"))
async def quick_weight(callback: CallbackQuery, state: FSMContext):
    await accept_weight(callback.message, state, float(callback.data.split(":")[1]))
    await callback.answer()


@dp.message(Flow.weight)
async def weight(message: Message, state: FSMContext):
    try:
        value = float((message.text or "").replace(",", "."))
        if not 0.3 <= value <= 100:
            raise ValueError
    except ValueError:
        await message.answer("<b>Не получилось распознать вес</b>\nВведите число от 0.3 до 100, например <code>2.5</code>.", parse_mode="HTML")
        return
    await accept_weight(message, state, value)


async def accept_weight(message: Message, state: FSMContext, value):
    data = await state.get_data()
    await state.update_data(weight=value)
    await state.set_state(Flow.filling)
    await message.answer(
        progress(Flow.filling, "Доплата также считается за килограмм.") + "\n\n<b>Выберите начинку</b>",
        parse_mode="HTML",
        reply_markup=flow_keyboard([(f"{x['name']} · +{x['additional_price']} ₴", f"fill:{x['id']}") for x in data["catalog"]["fillings"] if x["is_active"]], back="back:weight"),
    )


@dp.callback_query(Flow.filling, F.data.startswith("fill:"))
async def filling(callback: CallbackQuery, state: FSMContext):
    fid = int(callback.data.split(":")[1])
    data = await state.get_data()
    item = next(x for x in data["catalog"]["fillings"] if x["id"] == fid)
    await state.update_data(filling_id=fid, filling_name=item["name"])
    await state.set_state(Flow.design)
    await callback.message.edit_text(
        progress(Flow.design, "Можно указать цвета, тему, надпись и детали.") + "\n\n<b>Опишите оформление</b>\nНапример: <i>«минимализм, молочный цвет, маленькие ромашки и надпись “С днём рождения!”»</i>",
        parse_mode="HTML",
        reply_markup=flow_keyboard([], back="back:filling"),
    )
    await callback.answer()


@dp.message(Flow.design)
async def design(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if len(text) < 3:
        await message.answer("Добавьте чуть больше деталей — хотя бы 3 символа. Например, цвет или тему оформления.")
        return
    await state.update_data(design_description=text)
    await state.set_state(Flow.photos)
    await message.answer(
        progress(Flow.photos, "Фото необязательны. Можно добавить до 5 референсов.") + "\n\n<b>Есть примеры оформления?</b>\nОтправляйте изображения по одному, затем нажмите «Продолжить».",
        parse_mode="HTML",
        reply_markup=flow_keyboard([("Продолжить без фото", "photos:done")], back="back:design"),
    )


@dp.message(Flow.photos, F.photo)
async def photo(message: Message, state: FSMContext):
    data = await state.get_data()
    files = data.get("files", [])
    if len(files) >= 5:
        await message.answer("Лимит — 5 фотографий. Нажмите «Продолжить», чтобы перейти дальше.", reply_markup=flow_keyboard([("Продолжить", "photos:done")]))
        return
    files.append(message.photo[-1].file_id)
    await state.update_data(files=files)
    await message.answer(f"<b>Фото добавлено · {len(files)}/5</b>\nМожно прислать ещё или продолжить.", parse_mode="HTML", reply_markup=flow_keyboard([("Продолжить", "photos:done")]))


@dp.callback_query(Flow.photos, F.data == "photos:done")
async def photos_done(callback: CallbackQuery, state: FSMContext):
    await ask_date(callback.message, state)
    await callback.answer()


async def ask_date(message, state):
    await state.set_state(Flow.required_date)
    tomorrow = date.today() + timedelta(days=1)
    week = date.today() + timedelta(days=7)
    await message.answer(
        progress(Flow.required_date, "Выберите быстрый вариант или введите ДД.ММ.ГГГГ.") + "\n\n<b>Когда заказ должен быть готов?</b>",
        parse_mode="HTML",
        reply_markup=flow_keyboard([(f"Завтра · {tomorrow:%d.%m}", f"date:{tomorrow.isoformat()}"), (f"Через неделю · {week:%d.%m}", f"date:{week.isoformat()}")]),
    )


@dp.callback_query(Flow.required_date, F.data.startswith("date:"))
async def quick_date(callback: CallbackQuery, state: FSMContext):
    await accept_date(callback.message, state, date.fromisoformat(callback.data.split(":", 1)[1]))
    await callback.answer()


@dp.message(Flow.required_date)
async def ready_date(message: Message, state: FSMContext):
    try:
        selected = datetime.strptime(message.text or "", "%d.%m.%Y").date()
        if selected < date.today():
            raise ValueError
    except ValueError:
        await message.answer("<b>Проверьте дату</b>\nНужна сегодняшняя или будущая дата в формате <code>ДД.ММ.ГГГГ</code>.", parse_mode="HTML")
        return
    await accept_date(message, state, selected)


async def accept_date(message, state, selected):
    await state.update_data(required_date=selected.isoformat())
    await state.set_state(Flow.delivery)
    await message.answer(progress(Flow.delivery) + "\n\n<b>Как удобнее получить заказ?</b>", parse_mode="HTML", reply_markup=flow_keyboard([("🚚 Доставка", "delivery:DELIVERY"), ("🏠 Самовывоз", "delivery:PICKUP")], cols=2))


@dp.callback_query(Flow.delivery, F.data.startswith("delivery:"))
async def delivery(callback: CallbackQuery, state: FSMContext):
    kind = callback.data.split(":")[1]
    await state.update_data(delivery_type=kind)
    if kind == "DELIVERY":
        await state.set_state(Flow.address)
        await callback.message.edit_text(progress(Flow.address, "Укажите город, улицу, дом и квартиру/офис.") + "\n\n<b>Куда доставить заказ?</b>", parse_mode="HTML", reply_markup=flow_keyboard([], back="back:delivery"))
    else:
        await ask_phone(callback.message, state)
    await callback.answer()


@dp.message(Flow.address)
async def address(message: Message, state: FSMContext):
    value = (message.text or "").strip()
    if len(value) < 5:
        await message.answer("Адрес выглядит слишком коротким. Добавьте улицу и номер дома.")
        return
    await state.update_data(delivery_address=value)
    await ask_phone(message, state)


async def ask_phone(message, state):
    await state.set_state(Flow.phone)
    await message.answer(
        progress(Flow.phone, "Номер нужен только для связи по заказу.") + "\n\n<b>Оставьте контактный номер</b>\nНажмите кнопку или введите вручную.",
        parse_mode="HTML",
        reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📱 Поделиться номером", request_contact=True)], [KeyboardButton(text="Отменить оформление")]], resize_keyboard=True, one_time_keyboard=True),
    )


@dp.message(Flow.phone)
async def phone(message: Message, state: FSMContext):
    if message.text == "Отменить оформление":
        await cancel_flow(message, state)
        return
    value = message.contact.phone_number if message.contact else (message.text or "").strip()
    if len(value) < 7:
        await message.answer("Не удалось распознать номер. Введите его вместе с кодом страны, например <code>+380 00 000 00 00</code>.", parse_mode="HTML")
        return
    await state.update_data(phone=value)
    await state.set_state(Flow.contact)
    await message.answer(progress(Flow.contact) + "\n\n<b>Как с вами лучше связаться?</b>", parse_mode="HTML", reply_markup=flow_keyboard([("Telegram", "contact:TELEGRAM"), ("Телефон", "contact:PHONE"), ("WhatsApp", "contact:WHATSAPP")]))


@dp.callback_query(Flow.contact, F.data.startswith("contact:"))
async def contact(callback: CallbackQuery, state: FSMContext):
    await state.update_data(contact_method=callback.data.split(":")[1])
    await state.set_state(Flow.payment_method)
    await callback.message.edit_text(
        progress(Flow.payment_method, "Выберите, как оплатите остаток. Предоплата 30% вносится картой в любом случае.")
        + "\n\n<b>Как оплатить оставшиеся 70%?</b>\n"
        + "После создания заказа мы покажем демо-реквизиты для обязательной предоплаты.",
        parse_mode="HTML",
        reply_markup=flow_keyboard([("💵 Наличными при получении", "paymethod:CASH"), ("💳 Картой при получении", "paymethod:CARD")]),
    )
    await callback.answer()


@dp.callback_query(Flow.payment_method, F.data.startswith("paymethod:"))
async def payment_method(callback: CallbackQuery, state: FSMContext):
    await state.update_data(payment_method=callback.data.split(":")[1])
    await preview(callback.message, state)
    await callback.answer()


async def preview(message, state):
    data = await state.get_data()
    await state.set_state(Flow.confirm)
    formatted_date = datetime.fromisoformat(data["required_date"]).strftime("%d.%m.%Y")
    text = (
        progress(Flow.confirm, "Проверьте детали перед отправкой менеджеру.")
        + "\n\n<b>Ваш заказ</b>\n"
        + f"🍰 {data['product_name']} · {data['weight']} кг\n"
        + f"🍓 {data['filling_name']}\n"
        + f"🎨 {data['design_description']}\n"
        + f"📅 {formatted_date}\n"
        + f"📍 {DELIVERY_LABEL[data['delivery_type']]}"
        + (f" · {data.get('delivery_address')}" if data['delivery_type'] == 'DELIVERY' else "")
        + f"\n📞 {data['phone']} · {CONTACT_LABEL[data['contact_method']]}\n"
        + f"🖼 Референсов: {len(data.get('files', []))}\n"
        + f"💳 Остаток: {PAYMENT_LABEL[data['payment_method']]}\n"
        + "🔐 Предоплата: 30% картой\n\n"
        + "После отправки менеджер проверит детали и подтвердит финальную стоимость."
    )
    await message.answer(text, parse_mode="HTML", reply_markup=flow_keyboard([("✅ Отправить заказ", "confirm"), ("↻ Заполнить заново", "restart")]))


@dp.callback_query(Flow.confirm, F.data == "restart")
async def restart(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("Начнём заново — так вы точно ничего не пропустите.", reply_markup=main_menu())
    await callback.answer()


@dp.callback_query(Flow.confirm, F.data == "confirm")
async def confirm(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user = callback.from_user
    payload = {
        "customer": {"telegram_id": user.id, "telegram_username": user.username, "first_name": user.first_name, "last_name": user.last_name, "phone": data["phone"]},
        "product_id": data["product_id"], "filling_id": data["filling_id"], "weight": data["weight"], "quantity": 1,
        "design_description": data["design_description"], "required_date": data["required_date"], "delivery_type": data["delivery_type"],
        "delivery_address": data.get("delivery_address"), "contact_method": data["contact_method"], "payment_method": data["payment_method"], "telegram_file_ids": data.get("files", []),
    }
    wait = await callback.message.answer("⏳ Создаём заказ и рассчитываем стоимость…")
    try:
        result = await api("POST", "/orders", json=payload)
    except httpx.HTTPError:
        await wait.edit_text("<b>Заказ пока не отправлен</b>\n\nСервис не ответил. Данные остались в форме — нажмите «Попробовать снова».", parse_mode="HTML", reply_markup=inline([[('Попробовать снова', 'confirm')], [('Менеджер', 'nav:manager')]]))
        await callback.answer("Не удалось отправить", show_alert=True)
        return
    await wait.delete()
    await state.clear()
    await callback.message.answer(
        f"<b>Заказ принят! 🎉</b>\n\nНомер: <code>{result['public_number']}</code>\n"
        f"Стоимость: <b>{result['calculated_price']} ₴</b>\n"
        f"Обязательная предоплата 30%: <b>{result['prepayment_amount']} ₴</b>\n"
        f"Остаток: <b>{PAYMENT_LABEL[data['payment_method']]}</b>\n\n"
        f"<b>Демо-реквизиты для предоплаты</b>\n"
        f"Банк: {PAYMENT_BANK}\nКарта: <code>{PAYMENT_CARD}</code>\nПолучатель: {PAYMENT_RECIPIENT}\n\n"
        "Это демонстрационные реквизиты — реальные деньги не переводите. После демо-оплаты нажмите кнопку ниже.",
        parse_mode="HTML",
        reply_markup=inline([[('✅ Я внёс предоплату', f"payment:claim:{result['id']}")]]),
    )
    await callback.message.answer("Главное меню остаётся доступным ниже.", reply_markup=main_menu())
    await callback.answer("Заказ создан")


@dp.callback_query(F.data.startswith("payment:claim:"))
async def claim_payment(callback: CallbackQuery):
    order_id = int(callback.data.rsplit(":", 1)[1])
    try:
        result = await api("POST", f"/orders/{order_id}/payment/claim", params={"telegram_id": callback.from_user.id})
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 403:
            await callback.answer("Это не ваш заказ", show_alert=True)
        else:
            await callback.answer("Не удалось отправить подтверждение. Попробуйте ещё раз.", show_alert=True)
        return
    if result.get("state") == "confirmed":
        await callback.answer("Предоплата уже подтверждена", show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=inline([[('⏳ Проверяется менеджером', 'payment:waiting')]]))
    await callback.message.answer("<b>Спасибо, отметка об оплате отправлена</b>\n\nМенеджер проверит демо-предоплату. После подтверждения бот сообщит, что заказ передан в производство.", parse_mode="HTML")
    await callback.answer("Отправлено менеджеру")


@dp.callback_query(F.data == "payment:waiting")
async def payment_waiting(callback: CallbackQuery):
    await callback.answer("Предоплата ожидает проверки менеджером", show_alert=True)


@dp.message(F.text == "📦 Мои заказы")
async def my_orders(message: Message):
    wait = await message.answer("⏳ Ищем ваши заказы…")
    try:
        rows = await api("GET", f"/orders/customer/{message.from_user.id}")
    except httpx.HTTPError:
        await wait.edit_text("<b>Не удалось загрузить заказы</b>\nПопробуйте ещё раз или напишите менеджеру.", parse_mode="HTML", reply_markup=inline([[('Повторить', 'nav:orders')], [('Менеджер', 'nav:manager')]]))
        return
    await wait.delete()
    if not rows:
        await message.answer("<b>Здесь пока пусто</b>\n\nПосле оформления здесь появятся номер, дата готовности и текущий статус.", parse_mode="HTML", reply_markup=inline([[('✨ Оформить первый заказ', 'catalog:order')], [('Посмотреть каталог', 'nav:catalog')]]))
        return
    await message.answer(f"<b>Ваши заказы · {len(rows)}</b>\nНиже — последние заявки и их актуальные статусы.", parse_mode="HTML")
    for order in rows[:10]:
        title, icon = STATUS.get(order["status"], (order["status"], "•"))
        amount = order.get("final_price") or order.get("calculated_price")
        payment_text = "Предоплата подтверждена" if order.get("payment_confirmed_at") else ("Проверяется менеджером" if order.get("payment_claimed_at") else f"Нужно внести {order.get('prepayment_amount')} ₴")
        keyboard = None
        if not order.get("payment_claimed_at") and not order.get("payment_confirmed_at"):
            keyboard = inline([[('✅ Я внёс предоплату', f"payment:claim:{order['id']}")]])
        await message.answer(
            f"<b>{icon} {order['public_number']}</b>\n{title}\n\n🍰 {order['product']['name']} · {order['weight']} кг\n📅 Готовность: {order['required_date']}\n💰 {amount} ₴\n💳 {payment_text}",
            parse_mode="HTML",
            reply_markup=keyboard,
        )


@dp.callback_query(F.data == "nav:orders")
async def orders_callback(callback: CallbackQuery):
    await my_orders(callback.message)
    await callback.answer()


@dp.callback_query(F.data == "nav:catalog")
async def catalog_callback(callback: CallbackQuery, state: FSMContext):
    catalog = await safe_catalog(callback.message)
    if catalog:
        active = [c for c in catalog["categories"] if c["is_active"]]
        await callback.message.answer("<b>Каталог десертов</b>\n\nВыберите категорию — покажем состав и ориентировочную цену.", parse_mode="HTML", reply_markup=inline([[(f"{c['name']} · {len([p for p in c['products'] if p['is_active']])}", f"catalog:{c['id']}")] for c in active]))
    await callback.answer()


@dp.message(F.text == "🔁 Повторить заказ")
async def repeat(message: Message, state: FSMContext):
    wait = await message.answer("⏳ Загружаем последний заказ…")
    try:
        rows = await api("GET", f"/orders/customer/{message.from_user.id}")
    except httpx.HTTPError:
        await wait.edit_text("Не удалось загрузить историю. Попробуйте ещё раз позже.")
        return
    await wait.delete()
    if not rows:
        await message.answer("<b>Пока нечего повторять</b>\nСначала оформите первый заказ — следующий можно будет собрать в пару нажатий.", parse_mode="HTML", reply_markup=inline([[('✨ Оформить заказ', 'catalog:order')]]))
        return
    order = rows[0]
    catalog = await api("GET", "/catalog")
    await state.update_data(catalog=catalog, files=[], repeat_order=order)
    await state.set_state(Flow.repeat_confirm)
    await message.answer(
        f"<b>Повторить {order['public_number']}?</b>\n\n🍰 {order['product']['name']} · {order['weight']} кг\n🍓 {order['filling']['name']}\n🎨 {order['design_description']}\n\nМы перенесём детали, а новую дату вы выберете заново.",
        parse_mode="HTML",
        reply_markup=inline([[('Да, повторить', 'repeat:yes')], [('Отмена', 'repeat:no')]]),
    )


@dp.callback_query(Flow.repeat_confirm, F.data == "repeat:no")
async def repeat_no(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Повтор отменён. Ничего не изменилось.")
    await callback.answer()


@dp.callback_query(Flow.repeat_confirm, F.data == "repeat:yes")
async def repeat_yes(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    order = data["repeat_order"]
    await state.update_data(product_id=order["product"]["id"], product_name=order["product"]["name"], filling_id=order["filling"]["id"], filling_name=order["filling"]["name"], weight=float(order["weight"]), design_description=order["design_description"], delivery_type=order["delivery_type"], delivery_address=order.get("delivery_address"), phone=order["customer"].get("phone") or "", contact_method=order["contact_method"], payment_method=order.get("payment_method", "CASH"))
    await ask_date(callback.message, state)
    await callback.answer()



async def configure_bot(bot: Bot):
    await bot.set_my_description(
        "CakeFlow — заказы десертов, каталог и статусы в одном месте. "
        "Создано компанией WEBNIX Technology Group."
    )
    await bot.set_my_short_description(
        "Кондитерская в Telegram · by WEBNIX Technology Group"
    )
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Открыть CakeFlow"),
            BotCommand(command="menu", description="Главное меню"),
            BotCommand(command="help", description="Помощь и FAQ"),
        ]
    )


async def polling_main():
    logging.basicConfig(level=logging.INFO)
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is empty")

    bot = Bot(TOKEN)
    await bot.delete_webhook(drop_pending_updates=False)
    await configure_bot(bot)
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


async def webhook_startup(bot: Bot, **_: object):
    base_url = (
        os.getenv("WEBHOOK_BASE_URL", "").strip()
        or os.getenv("RENDER_EXTERNAL_URL", "").strip()
    ).rstrip("/")
    if not base_url:
        raise RuntimeError(
            "WEBHOOK_BASE_URL is empty and RENDER_EXTERNAL_URL is unavailable"
        )
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", WEBHOOK_SECRET):
        raise RuntimeError(
            "WEBHOOK_SECRET must contain 1-256 letters, numbers, underscores, or hyphens"
        )

    await configure_bot(bot)
    webhook_url = f"{base_url}{WEBHOOK_PATH}"
    await bot.set_webhook(
        webhook_url,
        secret_token=WEBHOOK_SECRET,
        allowed_updates=dp.resolve_used_update_types(),
        drop_pending_updates=False,
    )
    logging.info("Telegram webhook configured: %s", webhook_url)


async def webhook_shutdown(bot: Bot, **_: object):
    # Do not delete the webhook here: during a zero-downtime deploy, the old
    # instance can shut down after the new instance has already configured it.
    await bot.session.close()


async def health(_: web.Request):
    return web.json_response({"status": "ok", "service": "cakeflow-bot"})


def webhook_main():
    logging.basicConfig(level=logging.INFO)
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is empty")
    if not WEBHOOK_SECRET:
        raise RuntimeError("WEBHOOK_SECRET is empty")

    bot = Bot(TOKEN)
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)

    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=WEBHOOK_SECRET,
    ).register(app, path=WEBHOOK_PATH)

    dp.startup.register(webhook_startup)
    dp.shutdown.register(webhook_shutdown)
    setup_application(app, dp, bot=bot)

    port = int(os.getenv("PORT", "8080"))
    web.run_app(app, host="0.0.0.0", port=port)


def main():
    if BOT_MODE == "webhook":
        webhook_main()
        return
    if BOT_MODE == "polling":
        asyncio.run(polling_main())
        return
    raise RuntimeError("BOT_MODE must be either 'polling' or 'webhook'")


if __name__ == "__main__":
    main()
