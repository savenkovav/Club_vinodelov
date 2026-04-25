from decimal import Decimal

from sqlalchemy import select

from bot.models import CartItem, Product, User
from bot.services import (
    add_to_cart,
    change_cart_item_quantity,
    create_order_from_cart,
    get_cart_with_products,
    get_order_items,
    get_or_create_user,
)


async def _seed_product(session_factory, title: str, retail: str = "1200.00", club: str = "950.00") -> Product:
    async with session_factory() as session:
        product = Product(
            title=title,
            description="test",
            volume="0.75 л",
            retail_price=Decimal(retail),
            club_price=Decimal(club),
            display_order=1,
            is_active=True,
        )
        session.add(product)
        await session.commit()
        await session.refresh(product)
        return product


async def test_get_or_create_user_updates_username(session_factory):
    created = await get_or_create_user(session_factory, telegram_id=111, username="first")
    assert created.telegram_id == 111
    assert created.username == "first"
    assert created.status == "new"

    updated = await get_or_create_user(session_factory, telegram_id=111, username="second")
    assert updated.id == created.id
    assert updated.username == "second"


async def test_cart_quantity_changes(session_factory):
    user = await get_or_create_user(session_factory, telegram_id=222, username="cart_user")
    product = await _seed_product(session_factory, "Cabernet")

    await add_to_cart(session_factory, user.id, product.id)
    await add_to_cart(session_factory, user.id, product.id)
    await change_cart_item_quantity(session_factory, user.id, product.id, -1)

    rows = await get_cart_with_products(session_factory, user.id)
    assert len(rows) == 1
    item, row_product = rows[0]
    assert row_product.id == product.id
    assert item.quantity == 1


async def test_create_order_from_cart_moves_items(session_factory):
    user = await get_or_create_user(session_factory, telegram_id=333, username="buyer")
    product = await _seed_product(session_factory, "Merlot", retail="1500.00", club="1200.00")

    await add_to_cart(session_factory, user.id, product.id)
    await add_to_cart(session_factory, user.id, product.id)

    order = await create_order_from_cart(
        session_factory=session_factory,
        user=user,
        customer_name="Test Buyer",
        phone="+79990001122",
        city="Moscow",
        delivery_method="самовывоз",
        comment="call me",
    )
    assert order is not None
    assert Decimal(order.total_amount) == Decimal("2400.00")

    order_items = await get_order_items(session_factory, order.id)
    assert len(order_items) == 1
    assert order_items[0].title == "Merlot"
    assert order_items[0].quantity == 2
    assert Decimal(order_items[0].line_total) == Decimal("2400.00")

    async with session_factory() as session:
        cart_rows = await session.execute(select(CartItem).where(CartItem.user_id == user.id))
        assert cart_rows.scalars().all() == []
        db_order = await session.execute(select(User).where(User.id == user.id))
        assert db_order.scalar_one().telegram_id == 333
