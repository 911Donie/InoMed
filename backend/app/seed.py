"""Adds the invented demo accounts and data: python -m app.seed

Safe to run again. It is a separate command because the app itself starts empty.
"""
from app.core.config import get_settings
from app.database.session import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.services.seed_care_loop import seed_care_loop_data
from app.services.seed_demo import seed_demo_data
from app.services.seed_features import seed_feature_data


def main() -> None:
    if get_settings().APP_ENV != "development":
        raise SystemExit("Demo accounts share a public password, so they are only added when APP_ENV=development.")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_demo_data(db)
        seed_feature_data(db)
        seed_care_loop_data(db)
    print("Demo data is ready.")


if __name__ == "__main__":
    main()
