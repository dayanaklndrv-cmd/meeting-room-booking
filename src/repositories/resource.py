from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.resource import Resource


class ResourceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(
        self,
        resource_id: int,
        *,
        lock: bool = False,
    ) -> Resource | None:
        if lock:
            return await self.session.scalar(
                select(Resource).where(Resource.id == resource_id).with_for_update()
            )
        return await self.session.get(
            Resource,
            resource_id,
        )

    async def create(
        self,
        *,
        name: str,
        capacity: int,
        is_active: bool = True,
    ) -> Resource:
        resource = Resource(
            name=name,
            capacity=capacity,
            is_active=is_active,
        )

        self.session.add(resource)

        await self.session.flush()

        return resource

    async def list_resources(
        self,
        *,
        limit: int,
        offset: int,
        is_active: bool | None = None,
    ) -> list[Resource]:
        statement = select(Resource)

        if is_active is not None:
            statement = statement.where(Resource.is_active == is_active)

        statement = statement.order_by(Resource.id.asc()).limit(limit).offset(offset)

        result = await self.session.execute(statement)

        return list(result.scalars().all())

    async def count_resources(
        self,
        *,
        is_active: bool | None = None,
    ) -> int:
        statement = select(func.count()).select_from(Resource)

        if is_active is not None:
            statement = statement.where(Resource.is_active == is_active)

        result = await self.session.execute(statement)

        return result.scalar_one()
