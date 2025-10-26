from sqlalchemy import create_engine, text

# connection bila password (run locally)
engine = create_engine("postgresql+psycopg://postgres@localhost:5432/postgres")

with engine.begin() as conn:
    conn.execute(text("ALTER USER postgres WITH PASSWORD 'PasswordMpyaYako@2025?';"))
    print("? Password updated successfully")
