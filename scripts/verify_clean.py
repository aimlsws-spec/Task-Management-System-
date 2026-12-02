import sys
sys.path.insert(0, ".")
from app.core.config import get_settings
from app.core.db import make_engine
from sqlalchemy import text

e = make_engine(get_settings().database_url)
with e.connect() as c:
    print("=== Roles ===")
    for row in c.execute(text("SELECT code, name, `rank` FROM `roles`")):
        print(row)
    print("\n=== Counts ===")
    print("users      :", c.execute(text("SELECT COUNT(*) FROM users")).scalar())
    print("employees  :", c.execute(text("SELECT COUNT(*) FROM employees")).scalar())
    print("departments:", c.execute(text("SELECT COUNT(*) FROM departments")).scalar())
    print("permissions:", c.execute(text("SELECT COUNT(*) FROM permissions")).scalar())
