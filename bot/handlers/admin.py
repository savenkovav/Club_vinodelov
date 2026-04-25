from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.keyboards import admin_application_keyboard, admin_menu_keyboard, admin_product_keyboard
from bot.models import Order, Product, User
from bot.states import AdminProductStates

admin_router = Router()


def _is_admin(user_id: int, admin_ids: list[int]) -> bool:
    return user_id in admin_ids


@admin_router.message(F.text == "/admin")
async def admin_menu(message: Message, admin_ids: list[int]):
    if not _is_admin(message.from_user.id, admin_ids):
        return
    await message.answer("Админ-меню", reply_markup=admin_menu_keyboard())


@admin_router.callback_query(F.data == "admin:list:applications")
async def admin_list_applications(
    callback: CallbackQuery,
    session_factory: async_sessionmaker,
    admin_ids: list[int],
):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    async with session_factory() as session:
        result = await session.execute(select(User).where(User.status == "pending").order_by(User.created_at.asc()))
        users = list(result.scalars().all())
    if not users:
        await callback.message.answer("Новых заявок нет.")
    for user in users:
        await callback.message.answer(
            (
                f"Заявка #{user.id}\n"
                f"Имя: {user.full_name or '-'}\n"
                f"Телефон: {user.phone or '-'}\n"
                f"Город: {user.city or '-'}\n"
                f"Основание: {user.join_basis or '-'}\n"
                f"Комментарий: {user.comment or '-'}\n"
                f"Username: @{user.username or '-'}\n"
                f"Telegram ID: {user.telegram_id}"
            ),
            reply_markup=admin_application_keyboard(user.id),
        )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("admin:app:"))
async def admin_application_action(
    callback: CallbackQuery,
    session_factory: async_sessionmaker,
    admin_ids: list[int],
):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, _, action, user_id_s = callback.data.split(":")
    user_id = int(user_id_s)
    async with session_factory() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            await callback.answer("Заявка не найдена", show_alert=True)
            return
        if action == "approve":
            user.status = "approved"
            user.is_blocked = False
            text = "Ваша заявка одобрена. Добро пожаловать в клуб!"
            status_text = "одобрена"
        elif action == "reject":
            user.status = "rejected"
            text = "Ваша заявка отклонена."
            status_text = "отклонена"
        else:
            user.is_blocked = True
            user.status = "blocked"
            text = "Ваш аккаунт заблокирован."
            status_text = "заблокирована"
        await session.commit()
    await callback.bot.send_message(user.telegram_id, text)
    await callback.message.answer(f"Заявка пользователя {status_text}.")
    await callback.answer()


@admin_router.callback_query(F.data == "admin:list:orders")
async def admin_list_orders(callback: CallbackQuery, session_factory: async_sessionmaker, admin_ids: list[int]):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    async with session_factory() as session:
        result = await session.execute(select(Order).order_by(Order.created_at.desc()).limit(20))
        orders = list(result.scalars().all())
    if not orders:
        await callback.message.answer("Заказов пока нет.")
    for order in orders:
        await callback.message.answer(
            (
                f"Заказ №{order.id}\n"
                f"Дата: {order.created_at:%Y-%m-%d %H:%M}\n"
                f"Имя: {order.customer_name}\n"
                f"Телефон: {order.phone}\n"
                f"Город: {order.city}\n"
                f"Получение: {order.delivery_method}\n"
                f"Комментарий: {order.comment or '-'}\n"
                f"Сумма: {Decimal(order.total_amount):.2f} ₽"
            )
        )
    await callback.answer()


@admin_router.callback_query(F.data == "admin:product:add")
async def admin_product_add_start(callback: CallbackQuery, state: FSMContext, admin_ids: list[int]):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    await state.set_state(AdminProductStates.waiting_title)
    await callback.message.answer("Название товара:")
    await callback.answer()


@admin_router.message(AdminProductStates.waiting_title)
async def admin_product_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AdminProductStates.waiting_description)
    await message.answer("Краткое описание (или '-'):")


@admin_router.message(AdminProductStates.waiting_description)
async def admin_product_description(message: Message, state: FSMContext):
    value = message.text.strip()
    await state.update_data(description=None if value == "-" else value)
    await state.set_state(AdminProductStates.waiting_volume)
    await message.answer("Объем (например, 0.75 л):")


@admin_router.message(AdminProductStates.waiting_volume)
async def admin_product_volume(message: Message, state: FSMContext):
    await state.update_data(volume=message.text.strip())
    await state.set_state(AdminProductStates.waiting_retail_price)
    await message.answer("Розничная цена:")


@admin_router.message(AdminProductStates.waiting_retail_price)
async def admin_product_retail(message: Message, state: FSMContext):
    try:
        value = Decimal(message.text.strip().replace(",", "."))
    except InvalidOperation:
        await message.answer("Введите корректную цену.")
        return
    await state.update_data(retail_price=value)
    await state.set_state(AdminProductStates.waiting_club_price)
    await message.answer("Клубная цена:")


@admin_router.message(AdminProductStates.waiting_club_price)
async def admin_product_club(message: Message, state: FSMContext):
    try:
        value = Decimal(message.text.strip().replace(",", "."))
    except InvalidOperation:
        await message.answer("Введите корректную цену.")
        return
    await state.update_data(club_price=value)
    await state.set_state(AdminProductStates.waiting_order)
    await message.answer("Порядок отображения (число):")


@admin_router.message(AdminProductStates.waiting_order)
async def admin_product_order(message: Message, state: FSMContext):
    try:
        order = int(message.text.strip())
    except ValueError:
        await message.answer("Введите целое число.")
        return
    await state.update_data(display_order=order)
    await state.set_state(AdminProductStates.waiting_photo)
    await message.answer("Фото товара (или '-' без фото):")


@admin_router.message(AdminProductStates.waiting_photo)
async def admin_product_finish(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    data = await state.get_data()
    photo_file_id = None
    if message.photo:
        photo_file_id = message.photo[-1].file_id
    elif message.text and message.text.strip() != "-":
        await message.answer("Отправьте фото или '-'")
        return
    async with session_factory() as session:
        session.add(
            Product(
                title=data["title"],
                description=data["description"],
                volume=data["volume"],
                retail_price=data["retail_price"],
                club_price=data["club_price"],
                display_order=data["display_order"],
                photo_file_id=photo_file_id,
                is_active=True,
            )
        )
        await session.commit()
    await state.clear()
    await message.answer("Товар добавлен.")


@admin_router.callback_query(F.data == "admin:list:products")
async def admin_list_products(callback: CallbackQuery, session_factory: async_sessionmaker, admin_ids: list[int]):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    async with session_factory() as session:
        result = await session.execute(select(Product).order_by(Product.display_order.asc(), Product.id.asc()))
        products = list(result.scalars().all())
    if not products:
        await callback.message.answer("Товаров пока нет.")
    for product in products:
        await callback.message.answer(
            (
                f"#{product.id} {product.title}\n"
                f"Розница: {Decimal(product.retail_price):.2f} ₽\n"
                f"Клубная: {Decimal(product.club_price):.2f} ₽\n"
                f"Порядок: {product.display_order}\n"
                f"Статус: {'активен' if product.is_active else 'скрыт'}"
            ),
            reply_markup=admin_product_keyboard(product.id, product.is_active),
        )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("admin:product:hide:"))
async def admin_hide_product(callback: CallbackQuery, session_factory: async_sessionmaker, admin_ids: list[int]):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    product_id = int(callback.data.split(":")[3])
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await callback.answer("Товар не найден", show_alert=True)
            return
        product.is_active = False
        await session.commit()
    await callback.answer("Товар скрыт")


@admin_router.callback_query(F.data.startswith("admin:product:price:"))
async def admin_price_start(callback: CallbackQuery, state: FSMContext, admin_ids: list[int]):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    product_id = int(callback.data.split(":")[3])
    await state.set_state(AdminProductStates.waiting_price_update)
    await state.update_data(product_id=product_id)
    await callback.message.answer("Введите две цены через пробел: розничная клубная (например: 1500 1200)")
    await callback.answer()


@admin_router.message(AdminProductStates.waiting_price_update)
async def admin_price_finish(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    parts = message.text.strip().replace(",", ".").split()
    if len(parts) != 2:
        await message.answer("Нужно ввести две цены через пробел.")
        return
    try:
        retail = Decimal(parts[0])
        club = Decimal(parts[1])
    except InvalidOperation:
        await message.answer("Цены должны быть числами.")
        return
    data = await state.get_data()
    product_id = int(data["product_id"])
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await message.answer("Товар не найден.")
            await state.clear()
            return
        product.retail_price = retail
        product.club_price = club
        await session.commit()
    await state.clear()
    await message.answer("Цены обновлены.")


@admin_router.callback_query(F.data.startswith("admin:product:edit:"))
async def admin_edit_product_start(callback: CallbackQuery, state: FSMContext, admin_ids: list[int]):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    _, _, _, field, product_id_raw = callback.data.split(":")
    product_id = int(product_id_raw)
    await state.update_data(product_id=product_id)

    if field == "description":
        await state.set_state(AdminProductStates.waiting_description_update)
        await callback.message.answer("Введите новое описание товара (или '-' чтобы очистить):")
    elif field == "volume":
        await state.set_state(AdminProductStates.waiting_volume_update)
        await callback.message.answer("Введите новый объем товара (например, 0.75 л):")
    elif field == "order":
        await state.set_state(AdminProductStates.waiting_order_update)
        await callback.message.answer("Введите новый порядок отображения (целое число):")
    elif field == "photo":
        await state.set_state(AdminProductStates.waiting_photo_update)
        await callback.message.answer("Отправьте новое фото товара (или '-' чтобы удалить фото):")
    else:
        await callback.answer("Неизвестное поле", show_alert=True)
        return
    await callback.answer()


@admin_router.message(AdminProductStates.waiting_description_update)
async def admin_edit_description_finish(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    value = message.text.strip()
    description = None if value == "-" else value
    data = await state.get_data()
    product_id = int(data["product_id"])
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await message.answer("Товар не найден.")
            await state.clear()
            return
        product.description = description
        await session.commit()
    await state.clear()
    await message.answer("Описание обновлено.")


@admin_router.message(AdminProductStates.waiting_volume_update)
async def admin_edit_volume_finish(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    volume = message.text.strip()
    if not volume:
        await message.answer("Объем не должен быть пустым.")
        return
    data = await state.get_data()
    product_id = int(data["product_id"])
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await message.answer("Товар не найден.")
            await state.clear()
            return
        product.volume = volume
        await session.commit()
    await state.clear()
    await message.answer("Объем обновлен.")


@admin_router.message(AdminProductStates.waiting_order_update)
async def admin_edit_order_finish(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    try:
        display_order = int(message.text.strip())
    except ValueError:
        await message.answer("Введите целое число.")
        return
    data = await state.get_data()
    product_id = int(data["product_id"])
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await message.answer("Товар не найден.")
            await state.clear()
            return
        product.display_order = display_order
        await session.commit()
    await state.clear()
    await message.answer("Порядок отображения обновлен.")


@admin_router.message(AdminProductStates.waiting_photo_update)
async def admin_edit_photo_finish(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    if message.photo:
        photo_file_id = message.photo[-1].file_id
    elif message.text and message.text.strip() == "-":
        photo_file_id = None
    else:
        await message.answer("Отправьте фото или '-' чтобы удалить текущее фото.")
        return

    data = await state.get_data()
    product_id = int(data["product_id"])
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await message.answer("Товар не найден.")
            await state.clear()
            return
        product.photo_file_id = photo_file_id
        await session.commit()
    await state.clear()
    await message.answer("Фото обновлено.")


@admin_router.callback_query(F.data.startswith("admin:product:show:"))
async def admin_show_product(callback: CallbackQuery, session_factory: async_sessionmaker, admin_ids: list[int]):
    if not _is_admin(callback.from_user.id, admin_ids):
        await callback.answer("Нет доступа", show_alert=True)
        return
    product_id = int(callback.data.split(":")[3])
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            await callback.answer("Товар не найден", show_alert=True)
            return
        product.is_active = True
        await session.commit()
    await callback.answer("Товар возвращен в каталог")
