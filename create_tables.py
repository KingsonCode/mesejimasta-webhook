import app.models.license  # noqa
import app.models.license_device  # noqa
import app.models.trial  # noqa
import app.models.user  # noqa
from app.db.base import Base
from app.db.session import engine

Base.metadata.create_all(bind=engine)
print("create_all done")
