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
