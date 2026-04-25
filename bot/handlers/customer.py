from decimal import Decimal

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.keyboards import (
    cart_controls_keyboard,
    cart_item_keyboard,
    main_menu_keyboard,
    order_delivery_keyboard,
    product_card_keyboard,
    registration_basis_keyboard,
    start_keyboard,
)
from bot.models import User
from bot.services import (
    add_to_cart,
    calculate_total,
    change_cart_item_quantity,
    clear_cart,
    create_order_from_cart,
    get_active_products,
    get_cart_with_products,
    get_order_items,
    get_or_create_user,
    get_product,
    remove_cart_item,
)
from bot.states import OrderStates, RegistrationStates

customer_router = Router()


def _club_intro() -> str:
    return (
        "Добро пожаловать в клуб винодельни.\n\n"
        "Вступление возможно при личном знакомстве с сотрудником винодельни "
        "или после посещения винодельни. Заявки проходят ручную модерацию."
    )


@customer_router.message(F.text == "/start")
async def start_handler(message: Message, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, message.from_user.id, message.from_user.username)
    if user.is_blocked:
        await message.answer("Ваш доступ заблокирован. Для уточнений свяжитесь с администратором.")
        return
    if user.status == "approved":
        await message.answer("Вы уже участник клуба. Доступно меню:", reply_markup=main_menu_keyboard())
        return
    if user.status == "pending":
        await message.answer("Ваша заявка уже отправлена и ожидает проверки администратором.")
        return
    await message.answer(_club_intro(), reply_markup=start_keyboard())


@customer_router.callback_query(F.data == "apply:start")
async def registration_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(RegistrationStates.waiting_name)
    await callback.message.answer("Введите ваше имя:")
    await callback.answer()


@customer_router.message(RegistrationStates.waiting_name)
async def registration_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text.strip())
    await state.set_state(RegistrationStates.waiting_phone)
    await message.answer("Введите телефон:")


@customer_router.message(RegistrationStates.waiting_phone)
async def registration_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await state.set_state(RegistrationStates.waiting_city)
    await message.answer("Введите город / населенный пункт:")


@customer_router.message(RegistrationStates.waiting_city)
async def registration_city(message: Message, state: FSMContext):
    await state.update_data(city=message.text.strip())
    await state.set_state(RegistrationStates.waiting_basis)
    await message.answer("Выберите основание вступления:", reply_markup=registration_basis_keyboard())


@customer_router.callback_query(RegistrationStates.waiting_basis, F.data.startswith("basis:"))
async def registration_basis(callback: CallbackQuery, state: FSMContext):
    basis = "лично знаком с сотрудником" if callback.data == "basis:personal" else "посещал винодельню"
    await state.update_data(join_basis=basis)
    await state.set_state(RegistrationStates.waiting_comment)
    await callback.message.answer("Комментарий (необязательно). Напишите текст или '-' чтобы пропустить.")
    await callback.answer()


@customer_router.message(RegistrationStates.waiting_comment)
async def registration_comment(
    message: Message,
    state: FSMContext,
    session_factory: async_sessionmaker,
    admin_ids: list[int],
):
    data = await state.get_data()
    comment = message.text.strip()
    if comment == "-":
        comment = None

    async with session_factory() as session:
        result = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = result.scalar_one()
        user.full_name = data["full_name"]
        user.phone = data["phone"]
        user.city = data["city"]
        user.join_basis = data["join_basis"]
        user.comment = comment
        user.status = "pending"
        await session.commit()

    for admin_id in admin_ids:
        await message.bot.send_message(
            admin_id,
            (
                "Новая заявка в клуб:\n"
                f"Имя: {data['full_name']}\n"
                f"Телефон: {data['phone']}\n"
                f"Город: {data['city']}\n"
                f"Основание: {data['join_basis']}\n"
                f"Комментарий: {comment or '-'}\n"
                f"Username: @{message.from_user.username or '-'}\n"
                f"Telegram ID: {message.from_user.id}"
            ),
        )

    await state.clear()
    await message.answer("Заявка отправлена. После ручной проверки вы получите доступ к каталогу.")


@customer_router.callback_query(F.data == "menu:catalog")
async def show_catalog(callback: CallbackQuery, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    if user.status != "approved" or user.is_blocked:
        await callback.answer("Доступ к каталогу только после одобрения заявки.", show_alert=True)
        return
    products = await get_active_products(session_factory)
    if not products:
        await callback.message.answer("Каталог временно пуст.")
        await callback.answer()
        return
    for product in products:
        text = (
            f"{product.title}\n"
            f"{product.description or '-'}\n"
            f"Объем: {product.volume or '-'}\n"
            f"Розница: {Decimal(product.retail_price):.2f} ₽\n"
            f"Клубная цена: {Decimal(product.club_price):.2f} ₽"
        )
        if product.photo_file_id:
            await callback.message.answer_photo(
                product.photo_file_id,
                caption=text,
                reply_markup=product_card_keyboard(product.id),
            )
        else:
            await callback.message.answer(text, reply_markup=product_card_keyboard(product.id))
    await callback.answer()


@customer_router.callback_query(F.data.startswith("cart:add:"))
async def cart_add(callback: CallbackQuery, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    if user.status != "approved" or user.is_blocked:
        await callback.answer("Нет доступа.", show_alert=True)
        return
    product_id = int(callback.data.split(":")[2])
    product = await get_product(session_factory, product_id)
    if not product or not product.is_active:
        await callback.answer("Товар недоступен.", show_alert=True)
        return
    await add_to_cart(session_factory, user.id, product_id)
    await callback.answer("Добавлено в корзину")


async def _render_cart(message: Message, session_factory: async_sessionmaker, user_id: int):
    rows = await get_cart_with_products(session_factory, user_id)
    if not rows:
        await message.answer("Корзина пуста.", reply_markup=main_menu_keyboard())
        return
    total = calculate_total(rows)
    await message.answer("Ваша корзина:")
    for item, product in rows:
        line_total = Decimal(product.club_price) * item.quantity
        text = (
            f"{product.title}\n"
            f"Кол-во: {item.quantity}\n"
            f"Розница: {Decimal(product.retail_price):.2f} ₽\n"
            f"Клубная: {Decimal(product.club_price):.2f} ₽\n"
            f"Сумма: {line_total:.2f} ₽"
        )
        await message.answer(text, reply_markup=cart_item_keyboard(product.id))
    await message.answer(f"Итог: {total:.2f} ₽", reply_markup=cart_controls_keyboard())


@customer_router.callback_query(F.data == "menu:cart")
async def show_cart(callback: CallbackQuery, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    if user.status != "approved" or user.is_blocked:
        await callback.answer("Нет доступа.", show_alert=True)
        return
    await _render_cart(callback.message, session_factory, user.id)
    await callback.answer()


@customer_router.callback_query(F.data.startswith("cart:inc:"))
async def cart_inc(callback: CallbackQuery, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    product_id = int(callback.data.split(":")[2])
    await change_cart_item_quantity(session_factory, user.id, product_id, 1)
    await callback.answer("Количество увеличено")


@customer_router.callback_query(F.data.startswith("cart:dec:"))
async def cart_dec(callback: CallbackQuery, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    product_id = int(callback.data.split(":")[2])
    await change_cart_item_quantity(session_factory, user.id, product_id, -1)
    await callback.answer("Количество уменьшено")


@customer_router.callback_query(F.data.startswith("cart:del:"))
async def cart_del(callback: CallbackQuery, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    product_id = int(callback.data.split(":")[2])
    await remove_cart_item(session_factory, user.id, product_id)
    await callback.answer("Позиция удалена")


@customer_router.callback_query(F.data == "cart:clear")
async def cart_clear(callback: CallbackQuery, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    await clear_cart(session_factory, user.id)
    await callback.answer("Корзина очищена")
    await callback.message.answer("Корзина очищена.", reply_markup=main_menu_keyboard())


@customer_router.callback_query(F.data == "menu:checkout")
async def checkout_start(callback: CallbackQuery, state: FSMContext, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, callback.from_user.id, callback.from_user.username)
    if user.status != "approved" or user.is_blocked:
        await callback.answer("Нет доступа.", show_alert=True)
        return
    await state.set_state(OrderStates.waiting_name)
    await callback.message.answer(f"Имя для заказа [{user.full_name or ''}]:")
    await callback.answer()


@customer_router.message(OrderStates.waiting_name)
async def checkout_name(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, message.from_user.id, message.from_user.username)
    value = message.text.strip() or user.full_name
    await state.update_data(name=value)
    await state.set_state(OrderStates.waiting_phone)
    await message.answer(f"Телефон [{user.phone or ''}]:")


@customer_router.message(OrderStates.waiting_phone)
async def checkout_phone(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, message.from_user.id, message.from_user.username)
    value = message.text.strip() or user.phone
    await state.update_data(phone=value)
    await state.set_state(OrderStates.waiting_city)
    await message.answer(f"Город [{user.city or ''}]:")


@customer_router.message(OrderStates.waiting_city)
async def checkout_city(message: Message, state: FSMContext, session_factory: async_sessionmaker):
    user = await get_or_create_user(session_factory, message.from_user.id, message.from_user.username)
    value = message.text.strip() or user.city
    await state.update_data(city=value)
    await state.set_state(OrderStates.waiting_delivery)
    await message.answer("Способ получения:", reply_markup=order_delivery_keyboard())


@customer_router.callback_query(OrderStates.waiting_delivery, F.data.startswith("delivery:"))
async def checkout_delivery(callback: CallbackQuery, state: FSMContext):
    delivery = "самовывоз" if callback.data == "delivery:pickup" else "доставка"
    await state.update_data(delivery=delivery)
    await state.set_state(OrderStates.waiting_comment)
    await callback.message.answer("Комментарий к заказу (или '-' чтобы пропустить):")
    await callback.answer()


@customer_router.message(OrderStates.waiting_comment)
async def checkout_comment(
    message: Message,
    state: FSMContext,
    session_factory: async_sessionmaker,
    manager_ids: list[int],
):
    data = await state.get_data()
    comment = message.text.strip()
    if comment == "-":
        comment = None
    user = await get_or_create_user(session_factory, message.from_user.id, message.from_user.username)
    order = await create_order_from_cart(
        session_factory=session_factory,
        user=user,
        customer_name=data["name"],
        phone=data["phone"],
        city=data["city"],
        delivery_method=data["delivery"],
        comment=comment,
    )
    if not order:
        await message.answer("Корзина пуста. Добавьте товары перед оформлением.")
        await state.clear()
        return

    order_items = await get_order_items(session_factory, order.id)
    items_lines: list[str] = []
    for idx, item in enumerate(order_items, start=1):
        items_lines.append(
            (
                f"{idx}) {item.title}\n"
                f"   Кол-во: {item.quantity}\n"
                f"   Розница: {Decimal(item.retail_price):.2f} ₽\n"
                f"   Клубная: {Decimal(item.club_price):.2f} ₽\n"
                f"   Сумма позиции: {Decimal(item.line_total):.2f} ₽"
            )
        )
    composition_text = "\n\n".join(items_lines) if items_lines else "Нет позиций"

    for manager_id in manager_ids:
        await message.bot.send_message(
            manager_id,
            (
                f"Новый заказ №{order.id}\n"
                f"Дата: {order.created_at:%Y-%m-%d %H:%M}\n"
                f"Имя: {order.customer_name}\n"
                f"Телефон: {order.phone}\n"
                f"Username: @{message.from_user.username or '-'}\n"
                f"Telegram ID: {message.from_user.id}\n"
                f"Город: {order.city}\n"
                f"Получение: {order.delivery_method}\n"
                f"Комментарий: {order.comment or '-'}\n"
                f"Состав заказа:\n{composition_text}\n\n"
                f"Итоговая сумма: {Decimal(order.total_amount):.2f} ₽"
            ),
        )
    await message.answer("Заказ принят. Менеджер свяжется с вами для уточнений.", reply_markup=main_menu_keyboard())
    await state.clear()
