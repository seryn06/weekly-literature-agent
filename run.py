"""系统启动入口"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.app import create_app
from backend.config import get_server_config, load_config

app = create_app()


# ===== 定时任务：每周六 18:00 自动生成本周综合报告 =====
def _setup_scheduler(app):
    """配置定时任务"""
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from backend.agents.pipeline import run_weekly_pipeline
        from backend.config import get_user_config
        from backend.services.auth_service import _load_users

        scheduler = BackgroundScheduler()

        def auto_weekly_report():
            """每周六为所有注册用户自动生成报告"""
            with app.app_context():
                try:
                    from datetime import datetime
                    print(f"\n{'='*60}")
                    print(f"⏰ [{datetime.now().isoformat()}] 自动生成本周综合报告...")
                    print(f"{'='*60}")

                    # 为每个注册用户生成报告
                    users = _load_users()
                    for username, user_info in users.items():
                        user_id = user_info["id"]
                        print(f"  👤 为用户 {username} ({user_id}) 生成报告...")
                        try:
                            user_profile = get_user_config()
                            report = run_weekly_pipeline(user_profile, user_id=user_id)
                            print(f"  ✅ 用户 {username} 报告已生成: {report.get('filepath', '')}")
                        except Exception as e:
                            print(f"  ❌ 用户 {username} 报告生成失败: {e}")

                except Exception as e:
                    print(f"❌ 自动生成报告失败: {e}")

        # 每周六 18:00 触发
        scheduler.add_job(
            auto_weekly_report,
            'cron',
            day_of_week='sat',
            hour=18,
            minute=0,
            id='weekly_auto_report',
            replace_existing=True,
        )

        scheduler.start()
        print("✅ 定时任务已启动: 每周六 18:00 自动生成周报")
        return scheduler
    except ImportError:
        print("⚠️ apscheduler 未安装，定时任务不可用。安装: pip install apscheduler")
        return None
    except Exception as e:
        print(f"⚠️ 定时任务启动失败: {e}")
        return None


if __name__ == "__main__":
    cfg = get_server_config()
    scheduler = _setup_scheduler(app)
    port = cfg.get("port", 5000)
    host = cfg.get("host", "0.0.0.0")
    debug = cfg.get("debug", False)
    # Railway/Render 用 PORT 环境变量
    port = int(os.environ.get("PORT", port))
    print(f"Starting Weekly Literature Agent on http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)
