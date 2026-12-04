"""
Creates the race_predictions table (post-qualifying race predictions, app.models.RacePrediction).
Production was created before that model existed, and db.create_all() is never run against it,
so the table is missing there: race predictions cannot be saved or scored, and the fan league
leaderboard returned 500. Safe to re-run: an existing table is left as it is.

From Git Bash:
    cd backend
    DATABASE_URL='postgresql://...' python migrations/002_race_predictions.py
(or put DATABASE_URL in backend/.env and just run python migrations/002_race_predictions.py)
"""
import os
import sys

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from app.models import RacePrediction  # noqa: E402  (the table definition only; no app is started)


def main():
    load_dotenv()
    url = os.getenv('DATABASE_URL')
    if not url:
        sys.exit('DATABASE_URL is not set')

    engine = create_engine(url)
    existed = inspect(engine).has_table('race_predictions')
    RacePrediction.__table__.create(engine, checkfirst=True)
    columns = [c['name'] for c in inspect(engine).get_columns('race_predictions')]
    print(f"race_predictions: {'already present' if existed else 'created'} ({', '.join(columns)})")


if __name__ == '__main__':
    main()
