import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient, ASCENDING
from config import Config
import certifi

# One connection for the whole app (singleton pattern)
client = MongoClient(Config.MONGODB_URI, tlsCAFile=certifi.where())
db = client[Config.DB_NAME]

# Collections
companies_collection = db["companies"]
jobs_collection = db["jobs"]
candidates_collection = db["candidates"]
pipeline_collection = db["pipeline"]
otp_collection = db["otps"]

# Indexes
companies_collection.create_index([("email", ASCENDING)], unique=True)
jobs_collection.create_index([("company_id", ASCENDING)])
candidates_collection.create_index([("company_id", ASCENDING)])
candidates_collection.create_index([("job_id", ASCENDING)])
otp_collection.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

# Test block -- runs only when you do: python utils/db.py
if __name__ == "__main__":
    try:
        client.admin.command("ping")
        print("MongoDB connected successfully!")
        print(f"  Database    : {Config.DB_NAME}")
        print(f"  Collections : {db.list_collection_names()}")
    except Exception as e:
        print(f"Connection failed: {e}")