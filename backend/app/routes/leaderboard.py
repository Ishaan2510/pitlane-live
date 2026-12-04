from flask import Blueprint, jsonify
from app.models import db, User, Prediction, RacePrediction
from sqlalchemy import func, inspect

bp = Blueprint('leaderboard', __name__, url_prefix='/api')

_has_race_predictions = False


def race_predictions_ready():
    """Whether the race_predictions table exists (migrations/002_race_predictions.py creates it
    in production). Once it does, the answer is kept and the catalogue is not asked again."""
    global _has_race_predictions
    if not _has_race_predictions:
        _has_race_predictions = inspect(db.engine).has_table(RacePrediction.__tablename__)
    return _has_race_predictions


@bp.route('/leaderboard', methods=['GET'])
def get_leaderboard():
    """The fan league: users with at least one scored prediction, best total first.

    A scored prediction is a live pit call marked correct or wrong, or a race prediction
    with status 'scored'. predictionsCount is live pit calls plus race predictions made.
    """
    pit_calls = dict(
        db.session.query(Prediction.user_id, func.count(Prediction.id))
        .filter(Prediction.mode == 'live')
        .group_by(Prediction.user_id)
    )
    scored = {uid for (uid,) in db.session.query(Prediction.user_id)
              .filter(Prediction.status.in_(('correct', 'wrong'))).distinct()}
    race_calls = {}
    if race_predictions_ready():
        race_calls = dict(
            db.session.query(RacePrediction.user_id, func.count(RacePrediction.id))
            .group_by(RacePrediction.user_id)
        )
        scored |= {uid for (uid,) in db.session.query(RacePrediction.user_id)
                   .filter(RacePrediction.status == 'scored').distinct()}

    users = (User.query.filter(User.id.in_(scored))
             .order_by(User.total_score.desc(), User.username).limit(100).all()) if scored else []

    return jsonify([
        {
            'rank':             rank,
            'username':         user.username,
            'totalPoints':      user.total_score,
            'accuracy':         round(user.accuracy_rate, 1),
            'predictionsCount': pit_calls.get(user.id, 0) + race_calls.get(user.id, 0),
        }
        for rank, user in enumerate(users, start=1)
    ])
