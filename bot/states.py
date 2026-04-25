from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    waiting_city = State()
    waiting_basis = State()
    waiting_comment = State()


class OrderStates(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    waiting_city = State()
    waiting_delivery = State()
    waiting_comment = State()


class AdminProductStates(StatesGroup):
    waiting_title = State()
    waiting_description = State()
    waiting_volume = State()
    waiting_retail_price = State()
    waiting_club_price = State()
    waiting_order = State()
    waiting_photo = State()
    waiting_price_update = State()
    waiting_description_update = State()
    waiting_volume_update = State()
    waiting_order_update = State()
    waiting_photo_update = State()
