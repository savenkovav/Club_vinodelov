from decimal import Decimal
from typing import Iterable

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.models import CartItem, Order, OrderItem, Product, User


async def get_or_create_user(
    session_factory: async_sessionmaker[AsyncSession],
    telegram_id: int,
    username: str | None,
) -> User:
    async with session_factory() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user:
            user.username = username
            await session.commit()
            return user
        user = User(telegram_id=telegram_id, username=username, status="new")
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def get_active_products(session_factory: async_sessionmaker[AsyncSession]) -> list[Product]:
    async with session_factory() as session:
        result = await session.execute(
            select(Product).where(Product.is_active.is_(True)).order_by(Product.display_order.asc(), Product.id.asc())
        )
        return list(result.scalars().all())


async def get_product(session_factory: async_sessionmaker[AsyncSession], product_id: int) -> Product | None:
    async with session_factory() as session:
        result = await session.execute(select(Product).where(Product.id == product_id))
        return result.scalar_one_or_none()


async def add_to_cart(session_factory: async_sessionmaker[AsyncSession], user_id: int, product_id: int) -> None:
    async with session_factory() as session:
        result = await session.execute(
            select(CartItem).where(CartItem.user_id == user_id, CartItem.product_id == product_id)
        )
        item = result.scalar_one_or_none()
        if item:
            item.quantity += 1
        else:
            session.add(CartItem(user_id=user_id, product_id=product_id, quantity=1))
        await session.commit()


async def change_cart_item_quantity(
    session_factory: async_sessionmaker[AsyncSession],
    user_id: int,
    product_id: int,
    delta: int,
) -> None:
    async with session_factory() as session:
        result = await session.execute(
            select(CartItem).where(CartItem.user_id == user_id, CartItem.product_id == product_id)
        )
        item = result.scalar_one_or_none()
        if not item:
            return
        item.quantity += delta
        if item.quantity <= 0:
            await session.delete(item)
        await session.commit()


async def remove_cart_item(session_factory: async_sessionmaker[AsyncSession], user_id: int, product_id: int) -> None:
    async with session_factory() as session:
        result = await session.execute(
            select(CartItem).where(CartItem.user_id == user_id, CartItem.product_id == product_id)
        )
        item = result.scalar_one_or_none()
        if item:
            await session.delete(item)
            await session.commit()


async def clear_cart(session_factory: async_sessionmaker[AsyncSession], user_id: int) -> None:
    async with session_factory() as session:
        await session.execute(delete(CartItem).where(CartItem.user_id == user_id))
        await session.commit()


async def get_cart_with_products(
    session_factory: async_sessionmaker[AsyncSession],
    user_id: int,
) -> list[tuple[CartItem, Product]]:
    async with session_factory() as session:
        result = await session.execute(
            select(CartItem, Product).join(Product, Product.id == CartItem.product_id).where(CartItem.user_id == user_id)
        )
        return list(result.all())


def calculate_total(items: Iterable[tuple[CartItem, Product]]) -> Decimal:
    total = Decimal("0.00")
    for cart_item, product in items:
        total += Decimal(product.club_price) * cart_item.quantity
    return total


async def create_order_from_cart(
    session_factory: async_sessionmaker[AsyncSession],
    user: User,
    customer_name: str,
    phone: str,
    city: str,
    delivery_method: str,
    comment: str | None,
) -> Order | None:
    async with session_factory() as session:
        result = await session.execute(
            select(CartItem, Product).join(Product, Product.id == CartItem.product_id).where(CartItem.user_id == user.id)
        )
        rows = list(result.all())
        if not rows:
            return None

        total = Decimal("0.00")
        order = Order(
            user_id=user.id,
            customer_name=customer_name,
            phone=phone,
            city=city,
            delivery_method=delivery_method,
            comment=comment,
            total_amount=Decimal("0.00"),
        )
        session.add(order)
        await session.flush()

        for cart_item, product in rows:
            line_total = Decimal(product.club_price) * cart_item.quantity
            total += line_total
            session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    title=product.title,
                    quantity=cart_item.quantity,
                    retail_price=product.retail_price,
                    club_price=product.club_price,
                    line_total=line_total,
                )
            )
            await session.delete(cart_item)

        order.total_amount = total
        await session.commit()
        await session.refresh(order)
        return order


async def get_order_items(session_factory: async_sessionmaker[AsyncSession], order_id: int) -> list[OrderItem]:
    async with session_factory() as session:
        result = await session.execute(
            select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id.asc())
        )
        return list(result.scalars().all())
