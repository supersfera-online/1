import asyncio
import json

from fastmcp import Client


async def test():
    url = input("Enter server URL (e.g. http://localhost:8080/sse): ").strip()
    if not url:
        url = "http://localhost:8080/sse"

    async with Client(url) as client:
        tools = await client.list_tools()
        print(f"Available tools: {[t.name for t in tools]}")

        result = await client.call_tool(
            "supersphere_plan",
            {
                "actions": [
                    {
                        "name": "boil_water",
                        "preconditions": ["have_kettle", "have_water"],
                        "effects": ["water_hot"],
                        "complexity": 2,
                    },
                    {
                        "name": "add_tea",
                        "preconditions": ["water_hot", "have_tea_bag"],
                        "effects": ["tea_ready"],
                        "complexity": 1,
                    },
                    {
                        "name": "get_kettle",
                        "preconditions": [],
                        "effects": ["have_kettle"],
                        "complexity": 0.1,
                    },
                    {
                        "name": "fill_water",
                        "preconditions": ["have_kettle"],
                        "effects": ["have_water"],
                        "complexity": 0.5,
                    },
                    {
                        "name": "get_tea_bag",
                        "preconditions": [],
                        "effects": ["have_tea_bag"],
                        "complexity": 0.1,
                    },
                ],
                "goals": ["tea_ready"],
                "initial_state": [],
            },
        )
        print(json.dumps(json.loads(result.text), indent=2))


if __name__ == "__main__":
    asyncio.run(test())
