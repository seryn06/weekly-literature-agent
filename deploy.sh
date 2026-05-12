#!/bin/bash
# ============================================================
#  AI Agent 文献学习助手 — 一键部署脚本
#  适用于 Ubuntu 22.04 / 20.04
#  用法: sudo bash deploy.sh
# ============================================================

set -e

# ---------- 配置区（请修改） ----------
DOMAIN="your-domain.com"           # 你的域名，如 litai.cn
APP_DIR="/opt/litai"               # 应用安装目录
APP_USER="litai"                   # 运行应用的系统用户
PYTHON_VERSION="3.11"
# -------------------------------------

echo "========================================="
echo "  AI Agent 文献学习助手 — 部署脚本"
echo "  域名: $DOMAIN"
echo "  目录: $APP_DIR"
echo "========================================="

# 1. 系统更新 & 安装基础依赖
echo ""
echo ">>> [1/8] 更新系统 & 安装依赖..."
apt update && apt upgrade -y
apt install -y python3 python3-pip python3-venv git nginx certbot python3-certbot-nginx

# 2. 创建应用用户
echo ""
echo ">>> [2/8] 创建应用用户..."
id -u $APP_USER &>/dev/null || useradd -r -s /bin/false $APP_USER

# 3. 克隆代码（从 GitHub，或从本机 rsync 上传）
echo ""
echo ">>> [3/8] 部署代码..."
mkdir -p $APP_DIR

# ---- 如果你已经推送到 GitHub，取消下面两行注释 ----
# git clone https://github.com/你的用户名/weekly-literature-agent.git $APP_DIR/app
# cd $APP_DIR/app

# ---- 如果从本机直接上传（推荐先用 rsync），用这个 ----
# 本地执行: rsync -avz --exclude 'data' --exclude 'config.yaml' --exclude '__pycache__' \
#          ./ weekly-literature-agent/ root@你的服务器IP:$APP_DIR/app/

# 以下假设代码已在 $APP_DIR/app/
cd $APP_DIR

# 4. 创建虚拟环境 & 安装依赖
echo ""
echo ">>> [4/8] 安装 Python 依赖..."
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r app/requirements.txt
pip install gunicorn
deactivate

# 5. 创建配置文件（需要手动填入 API Key）
echo ""
echo ">>> [5/8] 创建配置..."
if [ ! -f $APP_DIR/app/config.yaml ]; then
    cp $APP_DIR/app/config.yaml.example $APP_DIR/app/config.yaml
    echo ""
    echo "⚠️  请编辑 $APP_DIR/app/config.yaml 填入你的 API Key:"
    echo "    nano $APP_DIR/app/config.yaml"
    echo ""
fi

# 创建数据目录
mkdir -p $APP_DIR/app/data
chown -R $APP_USER:$APP_USER $APP_DIR

# 6. 配置 Gunicorn systemd 服务
echo ""
echo ">>> [6/8] 配置 systemd 服务..."
cat > /etc/systemd/system/litai.service << EOF
[Unit]
Description=AI Agent Literature Learning Assistant
After=network.target

[Service]
User=$APP_USER
Group=$APP_USER
WorkingDirectory=$APP_DIR/app
Environment="PATH=$APP_DIR/venv/bin"
Environment="DASHSCOPE_API_KEY=\${DASHSCOPE_API_KEY}"
Environment="SERPAPI_KEY=\${SERPAPI_KEY}"
ExecStart=$APP_DIR/venv/bin/gunicorn \\
    --workers 2 \\
    --bind unix:$APP_DIR/litai.sock \\
    --timeout 120 \\
    --access-logfile $APP_DIR/access.log \\
    --error-logfile $APP_DIR/error.log \\
    run:app

Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable litai
systemctl start litai

echo "    服务已启动: systemctl status litai"

# 7. 配置 Nginx 反向代理
echo ""
echo ">>> [7/8] 配置 Nginx..."
cat > /etc/nginx/sites-available/litai << EOF
server {
    listen 80;
    server_name $DOMAIN www.$DOMAIN;

    location / {
        proxy_pass http://unix:$APP_DIR/litai.sock;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 120s;
    }

    # 静态文件缓存
    location ~* \.(css|js|png|jpg|ico|svg|woff2)\$ {
        proxy_pass http://unix:$APP_DIR/litai.sock;
        expires 7d;
        add_header Cache-Control "public, immutable";
    }
}
EOF

ln -sf /etc/nginx/sites-available/litai /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

echo "    Nginx 已配置"

# 8. SSL 证书（Let's Encrypt 免费）
echo ""
echo ">>> [8/8] 申请 SSL 证书..."
echo ""
echo "========================================="
echo "  ⚠️  请确认以下条件已满足后再执行："
echo "  1. 域名 DNS 已指向本服务器 IP"
echo "  2. 服务器 80/443 端口已开放"
echo ""
echo "  然后执行:"
echo "  certbot --nginx -d $DOMAIN -d www.$DOMAIN"
echo ""
echo "  证书会自动续期（certbot renew 已配为定时任务）"
echo "========================================="

echo ""
echo "✅ 部署完成！"
echo ""
echo "  网站: https://$DOMAIN"
echo "  日志: tail -f $APP_DIR/error.log"
echo "  重启: systemctl restart litai"
echo "  状态: systemctl status litai"
echo ""
echo "  下一步:"
echo "  1. 编辑配置: nano $APP_DIR/app/config.yaml"
echo "  2. 设置 API Key: systemctl edit litai （添加环境变量）"
echo "  3. 申请 SSL:  certbot --nginx -d $DOMAIN"
echo ""
