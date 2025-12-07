import asyncio


async def handle(body):
    delay = body.get('delay', 1)
    message = body.get('message', 'Processing...')

    await asyncio.sleep(delay)

    return {
        "message": message,
        "delay": delay,
        "status": "completed"
    }
