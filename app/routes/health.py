"""Low-information liveness and readiness probes for deployment platforms."""

from flask import Blueprint, current_app, jsonify

from app.extensions import db


health_bp = Blueprint('health', __name__)


def _database_ready():
    try:
        db.session.execute(db.text('SELECT 1')).scalar()
        return True
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Readiness database check failed')
        return False


@health_bp.after_request
def no_store(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@health_bp.route('/health/live', methods=['GET'])
def liveness():
    """Confirm the web process can serve requests without touching the DB."""
    return jsonify({'status': 'alive'}), 200


@health_bp.route('/health/ready', methods=['GET'])
def readiness():
    """Confirm the app can reach its configured database."""
    if not _database_ready():
        return jsonify({'status': 'not_ready', 'checks': {'database': 'unavailable'}}), 503
    return jsonify({'status': 'ready', 'checks': {'database': 'ok'}}), 200
