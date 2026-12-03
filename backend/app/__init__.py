from flask import Flask
from flask_cors import CORS
from app.config import Config
from app.models import db

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Enable CORS for frontend (allowlist via CORS_ORIGINS)
    cors_origins = app.config.get('CORS_ORIGINS') or []
    CORS(
        app,
        resources={r"/api/*": {
            "origins": cors_origins or [],
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization", "X-Admin-Key"],
        }},
        supports_credentials=False
    )
    
    # Initialize database
    db.init_app(app)

    from app.routes.users import limiter
    limiter.init_app(app)

    @app.errorhandler(429)
    def rate_limited(e):
        from flask import jsonify
        return jsonify({'error': 'Too many attempts. Try again in a minute.'}), 429

    # Register blueprints
    from app.routes import races, predictions, leaderboard, users, replay, schedule, scoring, news, drivers, race_predictions
    app.register_blueprint(races.bp)
    app.register_blueprint(predictions.bp)
    app.register_blueprint(leaderboard.bp)
    app.register_blueprint(users.bp)
    app.register_blueprint(replay.bp)
    app.register_blueprint(schedule.bp)
    app.register_blueprint(scoring.bp)
    app.register_blueprint(news.bp)
    app.register_blueprint(drivers.bp)
    app.register_blueprint(race_predictions.bp)
    
    # Health checks, exempt from rate limiting.
    # /health: for an uptime monitor every few minutes, so Render's free instance does not
    # sleep. No database work: it answers in a few milliseconds. GET and HEAD.
    @app.route('/health', methods=['GET', 'HEAD'])
    @limiter.exempt
    def health():
        from flask import jsonify
        response = jsonify({'status': 'ok'})
        response.headers['Access-Control-Allow-Origin'] = '*'
        return response

    @app.route('/api/health', methods=['GET', 'HEAD'])
    @limiter.exempt
    def api_health():
        return {'status': 'ok'}

    # /health/db: runs SELECT 1. Called once a day so the free Supabase project is not
    # paused for inactivity. 503 when the database cannot be reached.
    @app.route('/health/db', methods=['GET', 'HEAD'])
    @limiter.exempt
    def health_db():
        from sqlalchemy import text
        try:
            db.session.execute(text('SELECT 1'))
            return {'status': 'ok', 'database': 'ok'}
        except Exception:
            db.session.rollback()
            app.logger.exception('Database health check failed')
            return {'status': 'error', 'database': 'unreachable'}, 503
        finally:
            db.session.remove()

    return app
