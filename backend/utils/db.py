import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient, ASCENDING, DESCENDING
from config import Config
import certifi

# One connection for the whole app (singleton pattern)
try:
    try:
        client = MongoClient(Config.MONGODB_URI, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=10000)
        client.admin.command("ping")
    except Exception:
        # Fallback to system CA bundle if certifi triggers an OpenSSL/TLS alert on newer Python runtimes
        client = MongoClient(Config.MONGODB_URI, serverSelectionTimeoutMS=10000)
        client.admin.command("ping")
    db = client[Config.DB_NAME]
    print(f"[INFO] Connected to MongoDB: {Config.DB_NAME}")
except Exception as e:
    if str(Config.FLASK_ENV).lower() == "production":
        raise RuntimeError(f"MongoDB connection failed in production: {e}") from e
    import mongomock
    print(f"[WARN] MongoDB Atlas connection failed ({e}). Falling back to in-memory mongomock.")
    client = mongomock.MongoClient()
    db = client[Config.DB_NAME]

# Core & Legacy Collections (preserved for backward compatibility)
companies_collection = db["companies"]
jobs_collection = db["jobs"]
candidates_collection = db["candidates"]
pipeline_collection = db["pipeline"]
otp_collection = db["otps"]

# Extended SaaS Collections
organizations_collection = db["organizations"]
users_collection = db["users"]
applications_collection = db["applications"]
resumes_collection = db["resumes"]
interviews_collection = db["interviews"]
interview_feedback_collection = db["interview_feedback"]
email_logs_collection = db["email_logs"]
agent_executions_collection = db["agent_executions"]
audit_logs_collection = db["audit_logs"]
notifications_collection = db["notifications"]

# Indexes
try:
    companies_collection.create_index([("email", ASCENDING)], unique=True)
    organizations_collection.create_index([("slug", ASCENDING)], unique=True)
    users_collection.create_index([("email", ASCENDING)], unique=True)
    users_collection.create_index([("org_id", ASCENDING)])

    jobs_collection.create_index([("company_id", ASCENDING)])
    jobs_collection.create_index([("org_id", ASCENDING), ("status", ASCENDING)])

    candidates_collection.create_index([("company_id", ASCENDING)])
    candidates_collection.create_index([("job_id", ASCENDING)])
    candidates_collection.create_index([("candidate_email", ASCENDING)])

    resumes_collection.create_index([("org_id", ASCENDING), ("file_hash", ASCENDING)])
    applications_collection.create_index([("org_id", ASCENDING), ("job_id", ASCENDING)])
    applications_collection.create_index([("org_id", ASCENDING), ("stage", ASCENDING)])
    applications_collection.create_index([("candidate_id", ASCENDING)])

    interviews_collection.create_index([("org_id", ASCENDING), ("scheduled_at", ASCENDING)])
    interview_feedback_collection.create_index([("interview_id", ASCENDING)])
    email_logs_collection.create_index([("org_id", ASCENDING), ("sent_at", DESCENDING)])
    agent_executions_collection.create_index([("thread_id", ASCENDING), ("created_at", DESCENDING)])
    audit_logs_collection.create_index([("org_id", ASCENDING), ("timestamp", DESCENDING)])
    notifications_collection.create_index([("user_id", ASCENDING), ("is_read", ASCENDING)])

    otp_collection.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
except Exception as e:
    print(f"[WARN] MongoDB index creation skipped (connection error): {e}")

if __name__ == "__main__":
    try:
        client.admin.command("ping")
        print("MongoDB connected successfully!")
        print(f"  Database    : {Config.DB_NAME}")
        print(f"  Collections : {db.list_collection_names()}")
    except Exception as e:
        print(f"Connection failed: {e}")
