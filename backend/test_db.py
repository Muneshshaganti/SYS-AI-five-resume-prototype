from app.db.session import engine

try:
    with engine.connect() as connection:
        print("PostgreSQL connection successful!")
except Exception as error:
    print("Database connection failed:", error)