import redis.asyncio as redis

class RedisClient():
    def __init__(self, host: str = "localhost", port:int = 6379, db: int = 0) -> None:
        self._pool = redis.ConnectionPool(
            host=host,
            port=int(port),
            db = db,            
            decode_responses=True,
            max_connections = 20
        )
        self.client = redis.Redis(connection_pool=self._pool)

    async def get_redis(self) -> redis.Redis:
        return self.client

    async def close(self) -> None:
        await self.client.close()
        await self._pool.disconnect()