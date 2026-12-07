from pymongo import AsyncMongoClient, ReturnDocument


class SessionStore:
    def __init__(self, uri: str, database: str) -> None:
        self.client = AsyncMongoClient(uri, tz_aware=True, timeoutMS=3000, serverSelectionTimeoutMS=2000)
        self.sessions = self.client[database].sessions

    async def ping(self) -> None:
        await self.client.admin.command("ping")

    async def create(self, session: dict) -> None:
        await self.sessions.insert_one(session)

    async def get(self, session_id: str) -> dict | None:
        return await self.sessions.find_one({"_id": session_id})

    async def update(self, session_id: str, changes: dict, match: dict | None = None) -> dict | None:
        return await self.sessions.find_one_and_update(
            {"_id": session_id, **(match or {})}, changes, return_document=ReturnDocument.AFTER,
        )

    async def close(self) -> None:
        await self.client.close()
