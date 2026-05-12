"""Flask App Factory - 对应本项目 app.py 的 Flask 初始化"""
from flask import Flask, send_from_directory, request, jsonify, g
from flask_cors import CORS
import os
from backend.config import load_config, get_server_config
from backend.routes.api import api_bp
from backend.routes.auth import auth_bp
from backend.services.auth_service import verify_token


def create_app(config_path: str = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    CORS(app, supports_credentials=True)
    load_config(config_path)

    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)

    # ===== Auth middleware: 在所有 /api/* 请求前验证 token =====
    @app.before_request
    def auth_middleware():
        # 跳过非 API 路由和 auth 路由
        if not request.path.startswith("/api/"):
            return None
        if request.path.startswith("/api/auth/"):
            return None
        if request.path == "/api/health":
            return None

        # 从 Authorization header 或查询参数获取 token
        token = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        if not token:
            token = request.args.get("token", "")

        if not token:
            return jsonify({"status": "error", "message": "请先登录", "code": "UNAUTHORIZED"}), 401

        user_info = verify_token(token)
        if not user_info:
            return jsonify({"status": "error", "message": "登录已过期，请重新登录", "code": "UNAUTHORIZED"}), 401

        # 将用户信息存入 g 上下文
        g.current_user = user_info
        g.user_id = user_info["user_id"]
        g.username = user_info.get("username", "")

    # Serve frontend static files
    frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")

    @app.route("/")
    def index():
        return send_from_directory(frontend_dir, "index.html")

    @app.route("/<path:filename>")
    def static_files(filename):
        return send_from_directory(frontend_dir, filename)

    return app
