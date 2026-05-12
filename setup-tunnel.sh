#!/bin/bash
# ============================================================
#  AI Agent 文献学习助手 — Cloudflare Tunnel 内网穿透
#
#  原理: 本机 Flask → cloudflared → Cloudflare CDN → 你的域名
#  优点: 免费 / 不用开端口 / 自带 HTTPS / 不用备案
#  前提: 需要一个域名（DNS 托管在 Cloudflare）
#
#  用法: bash setup-tunnel.sh
# ============================================================

set -e

echo "========================================="
echo "  Cloudflare Tunnel 一键配置"
echo "========================================="
echo ""

# ----- 配置区 -----
DOMAIN=""          # 你的域名，如 litai.cn
APP_NAME="litai"
LOCAL_PORT=5000
TUNNEL_DIR="$HOME/.cloudflared"
# -----------------

# 1. 安装 cloudflared
echo ">>> [1/4] 安装 cloudflared..."
if ! command -v cloudflared &>/dev/null; then
    curl -L --output /tmp/cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
    sudo dpkg -i /tmp/cloudflared.deb
    rm -f /tmp/cloudflared.deb
    echo "    ✅ 安装完成"
else
    echo "    ✅ 已安装"
fi

# 2. 登录 Cloudflare（会打开浏览器授权）
echo ""
echo ">>> [2/4] 登录 Cloudflare..."
echo "    浏览器会打开，选择你的域名并授权"
echo ""
cloudflared tunnel login

# 3. 询问域名
echo ""
read -p "请输入你的域名（如 litai.cn）: " DOMAIN
if [ -z "$DOMAIN" ]; then
    echo "❌ 域名不能为空"
    exit 1
fi

# 4. 创建隧道
echo ""
echo ">>> [3/4] 创建隧道..."
mkdir -p "$TUNNEL_DIR"

# 创建隧道（如果不存在）
if ! cloudflared tunnel list 2>/dev/null | grep -q "$APP_NAME"; then
    cloudflared tunnel create "$APP_NAME"
fi

TUNNEL_ID=$(cloudflared tunnel list 2>/dev/null | grep "$APP_NAME" | awk '{print $1}')
echo "    隧道 ID: $TUNNEL_ID"

# 配置 DNS
cloudflared tunnel route dns "$APP_NAME" "$DOMAIN"
cloudflared tunnel route dns "$APP_NAME" "www.$DOMAIN"

# 写配置文件
cat > "$TUNNEL_DIR/config.yml" << EOF
tunnel: $TUNNEL_ID
credentials-file: $TUNNEL_DIR/$TUNNEL_ID.json

ingress:
  - hostname: $DOMAIN
    service: http://localhost:$LOCAL_PORT
  - hostname: www.$DOMAIN
    service: http://localhost:$LOCAL_PORT
  - service: http_status:404
EOF

echo "    ✅ 配置写入 $TUNNEL_DIR/config.yml"

# 5. 创建 systemd 服务（开机自启）
echo ""
echo ">>> [4/4] 配置开机自启..."

sudo tee /etc/systemd/system/cloudflared-litai.service > /dev/null << EOF
[Unit]
Description=Cloudflare Tunnel for LitAI
After=network.target

[Service]
User=$USER
ExecStart=$(which cloudflared) tunnel --config $TUNNEL_DIR/config.yml run
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable cloudflared-litai
sudo systemctl start cloudflared-litai

echo ""
echo "========================================="
echo "  ✅ 配置完成！"
echo ""
echo "  网址: https://$DOMAIN"
echo "  状态: systemctl status cloudflared-litai"
echo "  日志: journalctl -u cloudflared-litai -f"
echo ""
echo "  现在需要确保 Flask 在 5000 端口运行："
echo "  cd $(dirname $0) && python run.py"
echo "========================================="
