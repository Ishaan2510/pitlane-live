from app.config import Config


def _app():
    Config.SQLALCHEMY_DATABASE_URI = 'sqlite://'
    from app import create_app
    return create_app()


def test_fan_league_lists_only_users_with_a_scored_prediction():
    app = _app()
    from app.models import db, Prediction, RacePrediction, User
    with app.app_context():
        db.create_all()
        pit = User(username='pitcaller', email='p@x', password_hash='x', total_score=40, accuracy_rate=50)
        racer = User(username='racer', email='r@x', password_hash='x', total_score=90)
        idle = User(username='idle', email='i@x', password_hash='x')
        waiting = User(username='waiting', email='w@x', password_hash='x')
        db.session.add_all([pit, racer, idle, waiting])
        db.session.flush()
        db.session.add_all([
            Prediction(user_id=pit.id, mode='live', driver_name='VER', action='stay_out',
                       predicted_lap=1, confidence=50, status='correct'),
            RacePrediction(user_id=racer.id, year=2026, round_num=1, predicted_order=['VER'], status='scored'),
            RacePrediction(user_id=racer.id, year=2026, round_num=2, predicted_order=['VER'], status='pending'),
            RacePrediction(user_id=waiting.id, year=2026, round_num=2, predicted_order=['VER'], status='pending'),
        ])
        db.session.commit()

    board = app.test_client().get('/api/leaderboard').json
    assert [(u['rank'], u['username'], u['predictionsCount']) for u in board] == [(1, 'racer', 2), (2, 'pitcaller', 1)]


def test_fan_league_is_empty_before_anything_is_scored():
    app = _app()
    from app.models import db, User
    with app.app_context():
        db.create_all()
        db.session.add(User(username='new', email='n@x', password_hash='x'))
        db.session.commit()
    assert app.test_client().get('/api/leaderboard').json == []


# Production's tables as information_schema.columns listed them on 4 Dec 2026: no race_predictions.
PRODUCTION_SCHEMA = [
    """CREATE TABLE users (id INTEGER PRIMARY KEY, username VARCHAR NOT NULL, email VARCHAR NOT NULL,
       password_hash VARCHAR NOT NULL, total_score INTEGER, accuracy_rate DOUBLE PRECISION,
       created_at TIMESTAMP)""",
    """CREATE TABLE predictions (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, race_id INTEGER,
       driver_name VARCHAR NOT NULL, action VARCHAR NOT NULL, predicted_lap INTEGER NOT NULL,
       confidence INTEGER NOT NULL, status VARCHAR, points_earned INTEGER, created_at TIMESTAMP,
       year INTEGER, round_num INTEGER, mode VARCHAR DEFAULT 'sim')""",
    """CREATE TABLE user_scores (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, race_id INTEGER NOT NULL,
       points_earned INTEGER, accuracy DOUBLE PRECISION, rank INTEGER)""",
]


def _production_db(path):
    import sqlite3
    con = sqlite3.connect(path)
    for ddl in PRODUCTION_SCHEMA:
        con.execute(ddl)
    con.execute("INSERT INTO users VALUES (1, 'pitcaller', 'p@x', 'x', 40, 50.0, NULL)")
    con.execute("INSERT INTO users VALUES (2, 'idle', 'i@x', 'x', NULL, NULL, NULL)")
    con.execute("INSERT INTO predictions (user_id, driver_name, action, predicted_lap, confidence, status, mode) "
                "VALUES (1, 'VER', 'stay_out', 1, 50, 'correct', 'live')")
    con.commit()
    con.close()


def test_fan_league_runs_on_the_production_schema(tmp_path, monkeypatch):
    from app.routes import leaderboard
    monkeypatch.setattr(leaderboard, '_has_race_predictions', False)
    db_file = tmp_path / 'prod.db'
    _production_db(db_file)
    Config.SQLALCHEMY_DATABASE_URI = f'sqlite:///{db_file.as_posix()}'
    from app import create_app
    app = create_app()
    board = app.test_client().get('/api/leaderboard')
    assert board.status_code == 200
    assert [(u['username'], u['predictionsCount']) for u in board.json] == [('pitcaller', 1)]


def test_migration_002_creates_race_predictions_and_can_rerun(tmp_path, monkeypatch, capsys):
    import importlib.util
    from pathlib import Path
    from sqlalchemy import create_engine, inspect
    db_file = tmp_path / 'prod.db'
    _production_db(db_file)
    url = f'sqlite:///{db_file.as_posix()}'
    monkeypatch.setenv('DATABASE_URL', url)
    spec = importlib.util.spec_from_file_location(
        'm002', Path(__file__).parent.parent / 'migrations' / '002_race_predictions.py')
    m002 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m002)
    m002.main()
    m002.main()
    out = capsys.readouterr().out
    assert 'created' in out and 'already present' in out
    assert inspect(create_engine(url)).has_table('race_predictions')
