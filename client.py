import asyncio
import os
import sys
import json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Define how to launch your server
server_params = StdioServerParameters(
    command=sys.executable,
    args=["main.py"],
    env=os.environ.copy()
)

async def run_booking_scenario():
    # connect to the server via stdio
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            # 1. Initialize
            await session.initialize()

            # 2. List Available Tools
            tools = await session.list_tools()
            print(f"Connected! Found {len(tools.tools)} tools: {[t.name for t in tools.tools]}\n")

            # --- SCENARIO START ---

            print("--- 1. Creating Hotel ---")
            result = await session.call_tool("create_hotel", arguments={
                "name": "Grand MCP Hotel",
                "city": "Tech City",
                "country": "PyLand"
            })
            # Debug: Print the result structure
            print(f"Result: {result}")
            print(f"Content: {result.content}")
            print(f"Content[0]: {result.content[0]}")
            print(f"Content[0].text: {repr(result.content[0].text)}")
            # FIX: Parse JSON string into a dictionary
            data = json.loads(result.content[0].text)
            hotel_id = data['hotel_id']
            print(f"Created Hotel ID: {hotel_id}")

            print("\n--- 2. Adding Room Type ---")
            result = await session.call_tool("add_room_type", arguments={
                "hotel_id": hotel_id,
                "name": "Deluxe Suite",
                "capacity": 2,
                "base_price": 150.00
            })
            data = json.loads(result.content[0].text)
            room_type_id = data['room_type_id']
            print(f"Created Room Type ID: {room_type_id}")

            print("\n--- 3. Adding Room ---")
            result = await session.call_tool("add_room", arguments={
                "hotel_id": hotel_id,
                "room_type_id": room_type_id,
                "room_number": "101",
                "floor": 1
            })
            data = json.loads(result.content[0].text)
            room_id = data['room_id']
            print(f"Created Room ID: {room_id}")

            print("\n--- 4. Registering Guest ---")
            result = await session.call_tool("register_guest", arguments={
                "full_name": "Alice Developer",
                "email": "alice@example.com",
                "phone": "555-0199"
            })
            data = json.loads(result.content[0].text)
            guest_id = data['guest_id']
            print(f"Registered Guest ID: {guest_id}")

            print("\n--- 5. Checking Availability ---")
            check_in = "2025-06-01"
            check_out = "2025-06-05"
            result = await session.call_tool("check_room_availability", arguments={
                "hotel_id": hotel_id,
                "check_in": check_in,
                "check_out": check_out
            })
            data = json.loads(result.content[0].text)
            available = data['available_rooms']
            print(f"Available Rooms: {len(available)} found.")

            print("\n--- 6. Creating Booking ---")
            result = await session.call_tool("create_booking", arguments={
                "hotel_id": hotel_id,
                "guest_id": guest_id,
                "check_in": check_in,
                "check_out": check_out
            })
            booking_data = json.loads(result.content[0].text)
            print(f"Booking Successful! Details: {booking_data}")

            # --- SCENARIO END ---

if __name__ == "__main__":
    # Run the async function
    asyncio.run(run_booking_scenario())