import asyncio
import os
import sys
import json
import logging
from langchain_groq import ChatGroq
from langchain.agents import create_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import StructuredTool
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
import dotenv
dotenv.load_dotenv()
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Configure logging
logging.basicConfig(
    level=logging.INFO,  # Changed to INFO to reduce verbosity
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('agent_debug.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Suppress verbose debug logs from third-party libraries
logging.getLogger("groq").setLevel(logging.INFO)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("asyncio").setLevel(logging.WARNING)

# Define Server Parameters
server_params = StdioServerParameters(
    command=sys.executable,
    args=["main.py"],
    env=os.environ.copy()
)

class HotelMCPBridge:
    """
    A helper class that holds the MCP session and defines
    functions that map directly to LangChain tools.
    """
    def __init__(self, session: ClientSession):
        self.session = session

    # Tool Wrappers
    async def list_hotels(self):
        """List all available hotels."""
        result = await self.session.call_tool("list_hotels", arguments={})
        return result.content[0].text

    async def create_hotel(self, name: str, city: str = None, country: str = None):
        result = await self.session.call_tool("create_hotel", arguments={"name": name, "city": city, "country": country})
        return result.content[0].text

    async def add_room_type(self, hotel_id: int, name: str, capacity: int, base_price: float):
        # Maps to 'add_room_type' in tools.py (NOT create_room_type)
        result = await self.session.call_tool("add_room_type", arguments={"hotel_id": hotel_id, "name": name, "capacity": capacity, "base_price": base_price})
        return result.content[0].text

    async def add_room(self, hotel_id: int, room_type_id: int, room_number: str, floor: int = None):
        # Maps to 'add_room' in tools.py (NOT create_room)
        result = await self.session.call_tool("add_room", arguments={"hotel_id": hotel_id, "room_type_id": room_type_id, "room_number": room_number, "floor": floor})
        return result.content[0].text

    async def register_guest(self, full_name: str, email: str = None, phone: str = None):
        # Maps to 'register_guest' in tools.py (NOT create_guest)
        result = await self.session.call_tool("register_guest", arguments={"full_name": full_name, "email": email, "phone": phone})
        return result.content[0].text

    async def check_room_availability(self, hotel_id: int, check_in: str, check_out: str, room_type_id: int = None):
        # Maps to 'check_room_availability' in tools.py (NOT get_available_rooms)
        result = await self.session.call_tool("check_room_availability", arguments={"hotel_id": hotel_id, "check_in": check_in, "check_out": check_out, "room_type_id": room_type_id})
        return result.content[0].text

    async def create_booking(self, hotel_id: int, guest_id: int, check_in: str, check_out: str):
        result = await self.session.call_tool("create_booking", arguments={"hotel_id": hotel_id, "guest_id": guest_id, "check_in": check_in, "check_out": check_out})
        return result.content[0].text


async def run_agent():
    logger.info("Starting agent initialization...")
    # 2. Start the MCP Connection
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            logger.info("Initializing MCP session...")
            await session.initialize()
            logger.info("MCP session initialized successfully")

            # 3. Initialize the Bridge
            bridge = HotelMCPBridge(session)
            logger.info("HotelMCPBridge initialized")

            # 4. Create LangChain Tools
            logger.info("Creating LangChain tools...")
            tools = [
                StructuredTool.from_function(coroutine=bridge.list_hotels, name="list_hotels", description="List all hotels"),
                StructuredTool.from_function(coroutine=bridge.create_hotel, name="create_hotel", description="Create hotel"),
                StructuredTool.from_function(coroutine=bridge.add_room_type, name="add_room_type", description="Add room type"),
                StructuredTool.from_function(coroutine=bridge.add_room, name="add_room", description="Add room"),
                StructuredTool.from_function(coroutine=bridge.register_guest, name="register_guest", description="Register guest"),
                StructuredTool.from_function(coroutine=bridge.check_room_availability, name="check_room_availability", description="Check availability"),
                StructuredTool.from_function(coroutine=bridge.create_booking, name="create_booking", description="Create booking")
            ]
            logger.info(f"Created {len(tools)} tools: {[tool.name for tool in tools]}")

            # 5. Setup the Agent (Groq)
            logger.info("Initializing LLM (ChatGroq)...")
            api_key = os.getenv("GROQ_API_KEY")
            if not api_key:
                logger.error("GROQ_API_KEY not found in environment variables")
                raise ValueError("GROQ_API_KEY environment variable is required")

            llm = ChatGroq(
                model="llama-3.1-8b-instant",
                temperature=0.7,  # Slightly higher for more natural conversations
                api_key=api_key
            )
            logger.info("LLM initialized successfully")

            system_prompt = "You are a helpful and friendly hotel management assistant. You help users create hotels, manage room types, check availability, make bookings, and register guests. Use the available tools when needed. Be conversational and ask clarifying questions if needed."
            logger.info(f"System prompt set")

            logger.info("Creating agent...")
            agent = create_agent(model=llm, tools=tools, system_prompt=system_prompt, checkpointer=InMemorySaver())
            logger.info("Agent created successfully")

            # 6. Interactive Chat Loop
            await chat_loop(agent)


async def chat_loop(agent):
    """Interactive chat loop for continuous conversation with the agent."""
    print("\n" + "="*80)
    print("🏨 Hotel Management AI Assistant")
    print("="*80)
    print("\nWelcome! I'm your hotel management assistant. I can help you:")
    print("  • Create and manage hotels")
    print("  • Add room types and rooms")
    print("  • Check availability and make bookings")
    print("  • Register guests")
    print("\nType 'exit' or 'quit' to end the conversation.")
    print("Type 'clear' to reset conversation history.")
    print("="*80 + "\n")



    while True:
        try:
            user_input = input("You: ").strip()
            if user_input.lower() in {"exit", "quit"}:
                print("Goodbye!")
                break
            logger.info(f"User input: {user_input}")
            response = await agent.ainvoke({'messages': [HumanMessage(content=user_input)]}, {'configurable' : {'thread_id': "1"}})
            print(f"Assistant: {response['messages'][-1].content}\n")
        except Exception as e:
            logger.error(f"Error during chat loop: {str(e)}", exc_info=True)
            print(f"An error occurred: {str(e)}\n")

if __name__ == "__main__":
    logger.info("="*80)
    logger.info("Starting LangChain Agent with Hotel MCP Tools")
    logger.info("="*80)
    try:
        asyncio.run(run_agent())
    except Exception as e:
        logger.error(f"Fatal error in main: {str(e)}", exc_info=True)
        raise
    finally:
        logger.info("="*80)
        logger.info("Agent execution finished")
        logger.info("="*80)