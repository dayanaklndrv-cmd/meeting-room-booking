import asyncio
import random
from datetime import date

import httpx


class CalendarClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.cache: dict[date, bool] = {}
        self.lock = asyncio.Lock()

    async def is_working_day(self, day: date) -> tuple[bool, bool]:
        async with self.lock:
            if day in self.cache:
                return self.cache[day], False

            for attempt in range(3):
                try:
                    response = await self.client.get(day.strftime("%Y%m%d"))

                    if response.status_code == 200:
                        value = response.text.strip()

                        if value in {"0", "1"}:
                            working = value == "0"
                            self.cache[day] = working
                            return working, False

                        break

                    if response.status_code < 500:
                        break

                except (
                    httpx.TimeoutException,
                    httpx.NetworkError,
                    httpx.RemoteProtocolError,
                ):
                    pass

                if attempt < 2:
                    await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.1))

            return day.weekday() < 5, True
