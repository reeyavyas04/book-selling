from app import app, db
from sqlalchemy import text  # Import text function

with app.app_context():
    db.session.execute(text("ALTER TABLE book ADD COLUMN category TEXT;"))
    db.session.commit()

print("Column 'category' added successfully.")