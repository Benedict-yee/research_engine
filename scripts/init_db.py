import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
load_dotenv()

from app.database import init_db

if __name__ == "__main__":
    asyncio.run(init_db())
    print("Database initialized successfully.")
