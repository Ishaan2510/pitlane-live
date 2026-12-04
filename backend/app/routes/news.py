from flask import Blueprint, jsonify

from app.services.news import NewsCache

bp = Blueprint('news', __name__, url_prefix='/api')
cache = NewsCache()


@bp.route('/news', methods=['GET'])
def get_news():
    """F1 headlines from publisher RSS feeds (app/news_feeds.py): title, publisher, time and link only."""
    body = cache.get()
    if body is None:
        return jsonify({'error': 'News feeds are unreachable'}), 503
    return jsonify(body)
