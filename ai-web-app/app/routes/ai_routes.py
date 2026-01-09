from flask import Blueprint, jsonify

bp = Blueprint("ai", __name__)


@bp.route("/status", methods=["GET"])
def status():
    return jsonify({"status": "planned"})
