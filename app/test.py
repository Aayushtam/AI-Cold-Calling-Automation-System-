from app.db import SessionLocal
from app.models import Hotel

db = SessionLocal()
print(db.query(Hotel).all())
db.close()
