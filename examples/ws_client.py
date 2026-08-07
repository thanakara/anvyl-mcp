import json
import asyncio

import websockets


async def main():
    uri = "ws://127.0.0.1:8000/ws"

    async with websockets.connect(uri) as ws:
        # 1. initialize
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {},
                }
            )
        )
        print("initialize →", json.loads(await ws.recv()))

        # 2. notifications/initialized  — no response
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                }
            )
        )

        # 3. tools/list
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/list",
                }
            )
        )
        print("tools/list →", json.loads(await ws.recv()))

        # 4. tools/call
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "shell",
                        "arguments": {
                            "command": "echo FOO",
                        },
                    },
                }
            )
        )
        print("tools/call →", json.loads(await ws.recv()))


if __name__ == "__main__":
    asyncio.run(main())
