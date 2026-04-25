from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def start_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Подать заявку в клуб", callback_data="apply:start")
    return kb.as_markup()


def registration_basis_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Лично знаком с сотрудником", callback_data="basis:personal")
    kb.button(text="Посещал винодельню", callback_data="basis:visited")
    return kb.adjust(1).as_markup()


def main_menu_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Каталог", callback_data="menu:catalog")
    kb.button(text="Корзина", callback_data="menu:cart")
    kb.button(text="Оформить заказ", callback_data="menu:checkout")
    return kb.adjust(1).as_markup()


def product_card_keyboard(product_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Добавить в корзину", callback_data=f"cart:add:{product_id}")
    kb.button(text="Назад в каталог", callback_data="menu:catalog")
    return kb.adjust(1).as_markup()


def cart_item_keyboard(product_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="➖", callback_data=f"cart:dec:{product_id}")
    kb.button(text="➕", callback_data=f"cart:inc:{product_id}")
    kb.button(text="Удалить", callback_data=f"cart:del:{product_id}")
    return kb.adjust(3).as_markup()


def cart_controls_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Очистить корзину", callback_data="cart:clear")
    kb.button(text="Оформить заказ", callback_data="menu:checkout")
    kb.button(text="Каталог", callback_data="menu:catalog")
    return kb.adjust(1).as_markup()


def admin_application_keyboard(user_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Одобрить", callback_data=f"admin:app:approve:{user_id}")
    kb.button(text="Отклонить", callback_data=f"admin:app:reject:{user_id}")
    kb.button(text="Блокировать", callback_data=f"admin:app:block:{user_id}")
    return kb.adjust(3).as_markup()


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Новые заявки", callback_data="admin:list:applications")
    kb.button(text="Заказы", callback_data="admin:list:orders")
    kb.button(text="Добавить товар", callback_data="admin:product:add")
    kb.button(text="Товары", callback_data="admin:list:products")
    return kb.adjust(1).as_markup()


def admin_product_keyboard(product_id: int, is_active: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Цена", callback_data=f"admin:product:price:{product_id}")
    kb.button(text="Описание", callback_data=f"admin:product:edit:description:{product_id}")
    kb.button(text="Объем", callback_data=f"admin:product:edit:volume:{product_id}")
    kb.button(text="Порядок", callback_data=f"admin:product:edit:order:{product_id}")
    kb.button(text="Фото", callback_data=f"admin:product:edit:photo:{product_id}")
    if is_active:
        kb.button(text="Скрыть", callback_data=f"admin:product:hide:{product_id}")
    else:
        kb.button(text="Вернуть", callback_data=f"admin:product:show:{product_id}")
    return kb.adjust(2, 2, 2).as_markup()


def order_delivery_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="Самовывоз", callback_data="delivery:pickup")
    kb.button(text="Доставка", callback_data="delivery:delivery")
    return kb.adjust(1).as_markup()
