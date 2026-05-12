"""认证 API 路由"""
from flask import Blueprint, request, jsonify, g
from backend.services.auth_service import register, login, logout, verify_token, update_username

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
def register_api():
    """注册"""
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    result = register(username, password)
    if result["success"]:
        return jsonify({"status": "ok", "user": result["user"]})
    return jsonify({"status": "error", "message": result["message"]}), 400


@auth_bp.route("/login", methods=["POST"])
def login_api():
    """登录"""
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    result = login(username, password)
    if result["success"]:
        return jsonify({"status": "ok", "token": result["token"], "user": result["user"]})
    return jsonify({"status": "error", "message": result["message"]}), 401


@auth_bp.route("/logout", methods=["POST"])
def logout_api():
    """登出"""
    token = _extract_token()
    if token:
        logout(token)
    return jsonify({"status": "ok"})


@auth_bp.route("/me", methods=["GET"])
def me_api():
    """获取当前用户信息"""
    token = _extract_token()
    if not token:
        return jsonify({"status": "error", "message": "未登录"}), 401
    user_info = verify_token(token)
    if not user_info:
        return jsonify({"status": "error", "message": "登录已过期"}), 401
    return jsonify({"status": "ok", "user": {"id": user_info["user_id"], "username": user_info["username"]}})


@auth_bp.route("/rename", methods=["POST"])
def rename_api():
    """修改当前用户的登录用户名"""
    token = _extract_token()
    if not token:
        return jsonify({"status": "error", "message": "未登录"}), 401
    user_info = verify_token(token)
    if not user_info:
        return jsonify({"status": "error", "message": "登录已过期"}), 401

    data = request.get_json(silent=True) or {}
    new_username = data.get("username", "").strip()
    if not new_username:
        return jsonify({"status": "error", "message": "用户名不能为空"}), 400

    old_username = user_info["username"]
    if new_username == old_username:
        return jsonify({"status": "ok", "user": {"id": user_info["user_id"], "username": old_username}})

    result = update_username(token, user_info["user_id"], new_username)
    if result["success"]:
        return jsonify({"status": "ok", "user": result["user"]})
    return jsonify({"status": "error", "message": result["message"]}), 400


def _extract_token():
    """从请求头提取 token"""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return None
