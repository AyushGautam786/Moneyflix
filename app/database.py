import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "moneyflix"

class Database:
    client: AsyncIOMotorClient = None

db = Database()

def get_db():
    return db.client[DB_NAME]

async def connect_to_mongo():
    try:
        db.client = AsyncIOMotorClient(MONGO_URI)
        # Create indexes
        database = db.client[DB_NAME]
        await database.news_sentiment_store.create_index([("headline", 1)], unique=True)
        await database.news_sentiment_store.create_index([("ticker", 1), ("timestamp", -1)])
        await database.tracked_tickers.create_index([("ticker", 1)], unique=True)
        print("Connected to MongoDB successfully.")
    except Exception as e:
        print(f"Error connecting to MongoDB: {e}")

async def close_mongo_connection():
    if db.client:
        db.client.close()
        print("Closed MongoDB connection.")
