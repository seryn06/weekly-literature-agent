"""博客园（cnblogs）MetaWeblog API 服务
- 发布 / 更新博文到博客园
- 测试连接
- 配置管理（用户名、API Token）

博客园 MetaWeblog API 文档:
  端点: https://rpc.cnblogs.com/metaweblog/{用户名}
  方法:
    - blogger.getUsersBlogs(appkey, username, password) → 获取博客信息
    - metaWeblog.newPost(blogid, username, password, post, publish) → 新建博文
    - metaWeblog.editPost(postid, username, password, post, publish) → 更新博文
    - metaWeblog.getRecentPosts(blogid, username, password, count) → 获取最近博文
"""
from __future__ import annotations

import re
import xmlrpc.client
from backend.config import get_user_config, save_user_config


CNBLOGS_RPC_URL = "https://rpc.cnblogs.com/metaweblog/{username}"


# ──────────────────────────────────────────────
# 配置管理
# ──────────────────────────────────────────────

def get_cnblogs_config(user_id: str) -> dict:
    """获取用户的博客园配置"""
    cfg = get_user_config(user_id)
    return cfg.get("cnblogs", {})


def save_cnblogs_config(user_id: str, updates: dict) -> dict:
    """保存用户的博客园配置（合并写入），返回更新后的 cnblogs 配置"""
    cfg = get_user_config(user_id)
    cfg.setdefault("cnblogs", {}).update(updates)
    save_user_config(user_id, cfg)
    return cfg["cnblogs"]


# ──────────────────────────────────────────────
# XML-RPC 客户端
# ──────────────────────────────────────────────

def _get_rpc_client(username: str) -> xmlrpc.client.ServerProxy:
    """创建博客园 MetaWeblog XML-RPC 客户端"""
    url = CNBLOGS_RPC_URL.format(username=username)
    return xmlrpc.client.ServerProxy(url)


def _build_post(title: str, content: str,
                categories: list[str] | None = None,
                tags: list[str] | None = None,
                access: int = 0) -> dict:
    """构建博文结构体

    access 访问权限:
        0 = 公开
        1 = 仅登录用户
        2 = 只有我
    """
    post: dict = {
        "title": title,
        "description": content,
    }
    if categories:
        post["categories"] = categories
    if tags:
        post["mt_keywords"] = ",".join(tags)
    # 博客园访问权限
    # 公开 = 0, 仅登录用户 = 1, 只有我 = 2
    post["custom_fields"] = [
        {"key": "BlogAccessPermission", "value": str(access)},
    ]
    return post


# ──────────────────────────────────────────────
# Markdown → HTML 简易转换（无额外依赖）
# ──────────────────────────────────────────────

def _md_to_html(md: str) -> str:
    """
    将 Markdown 转为 HTML（覆盖常见语法，无需第三方库）。
    博客园 MetaWeblog description 字段期望 HTML。
    """
    html = md

    # 1. 代码块 ```lang\n...\n```
    def _code_block(m):
        lang = m.group(1) or ""
        code = m.group(2)
        esc = (code.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;"))
        cls = f' class="language-{lang}"' if lang else ""
        return f"<pre><code{cls}>{esc}</code></pre>"

    html = re.sub(r"```(\w*)\n(.*?)```", _code_block, html, flags=re.DOTALL)

    # 2. 行内代码
    html = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", html)

    # 3. 图片（在链接之前处理）
    html = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1">', html)

    # 4. 链接
    html = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" target="_blank">\1</a>', html)

    # 5. 标题（# ~ ######）
    for i in range(6, 0, -1):
        hashes = "#" * i
        html = re.sub(
            rf"^{hashes}\s+(.+)$",
            rf"<h{i}>\1</h{i}>",
            html,
            flags=re.MULTILINE,
        )

    # 6. 粗体 + 斜体
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    html = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html)

    # 7. 无序列表
    lines = html.split("\n")
    result: list[str] = []
    in_ul = False
    for line in lines:
        if re.match(r"^[-*]\s+", line):
            if not in_ul:
                result.append("<ul>")
                in_ul = True
            result.append("<li>" + re.sub(r"^[-*]\s+", "", line) + "</li>")
        else:
            if in_ul:
                result.append("</ul>")
                in_ul = False
            result.append(line)
    if in_ul:
        result.append("</ul>")
    html = "\n".join(result)

    # 8. 有序列表
    lines = html.split("\n")
    result = []
    in_ol = False
    for line in lines:
        if re.match(r"^\d+\.\s+", line):
            if not in_ol:
                result.append("<ol>")
                in_ol = True
            result.append("<li>" + re.sub(r"^\d+\.\s+", "", line) + "</li>")
        else:
            if in_ol:
                result.append("</ol>")
                in_ol = False
            result.append(line)
    if in_ol:
        result.append("</ol>")
    html = "\n".join(result)

    # 9. 引用块
    html = re.sub(r"^>\s+(.+)$", r"<blockquote>\1</blockquote>", html, flags=re.MULTILINE)

    # 10. 水平线
    html = re.sub(r"^(---|\*\*\*|___)\s*$", "<hr>", html, flags=re.MULTILINE)

    # 11. 段落（双换行 → </p><p>）
    html = re.sub(r"\n{2,}", "</p>\n<p>", html)
    html = f"<p>{html}</p>"

    # 12. 清理：移除包裹块级元素的空 <p>
    for tag in ("h1", "h2", "h3", "h4", "h5", "h6", "pre", "ul", "ol", "hr", "blockquote"):
        html = html.replace(f"<p><{tag}>", f"<{tag}>")
        html = html.replace(f"</{tag}></p>", f"</{tag}>")
    html = html.replace("<p></p>", "")

    return html


# ──────────────────────────────────────────────
# 核心：推送 / 更新博文
# ──────────────────────────────────────────────

def push_to_cnblogs(
    user_id: str,
    title: str,
    content_md: str,
    post_id: str | None = None,
    categories: list[str] | None = None,
    tags: list[str] | None = None,
    convert_html: bool = True,
    access: int = 0,
) -> dict:
    """
    将博文推送到博客园。
    - post_id 为空 → 新建，返回新 post_id
    - post_id 有值 → 更新已有博文
    返回: {"success": bool, "post_id": str|None, "message": str, "url": str}
    """
    cnblogs_cfg = get_cnblogs_config(user_id)
    username = cnblogs_cfg.get("username", "")
    api_token = cnblogs_cfg.get("api_token", "")

    if not username or not api_token:
        return {
            "success": False,
            "post_id": post_id,
            "message": "未配置博客园账号，请先填写用户名和 API Token",
            "url": "",
        }

    # 将 Markdown 转为 HTML
    content = _md_to_html(content_md) if convert_html else content_md

    try:
        client = _get_rpc_client(username)
        post = _build_post(
            title=title,
            content=content,
            categories=categories or ["学习总结"],
            tags=tags or ["AI", "学习笔记"],
            access=access,
        )

        if post_id:
            # —— 更新已有博文 ——
            ok = client.metaWeblog.editPost(
                str(post_id), username, api_token, post, True
            )
            if ok:
                return {
                    "success": True,
                    "post_id": str(post_id),
                    "message": "博客园博文更新成功",
                    "url": f"https://www.cnblogs.com/{username}/p/{post_id}.html",
                }
            return {
                "success": False,
                "post_id": post_id,
                "message": "更新失败，请检查 API Token 是否正确",
                "url": "",
            }
        else:
            # —— 新建博文 ——
            blogs = client.blogger.getUsersBlogs("", username, api_token)
            blog_id = blogs[0]["blogid"] if blogs else "0"
            new_id = client.metaWeblog.newPost(
                blog_id, username, api_token, post, True
            )
            return {
                "success": True,
                "post_id": str(new_id),
                "message": "博客园博文发布成功",
                "url": f"https://www.cnblogs.com/{username}/p/{new_id}.html",
            }

    except xmlrpc.client.Fault as e:
        return {
            "success": False,
            "post_id": post_id,
            "message": f"博客园 API 错误: {e.faultString}",
            "url": "",
        }
    except ConnectionError as e:
        return {
            "success": False,
            "post_id": post_id,
            "message": f"网络连接失败: {e}",
            "url": "",
        }
    except Exception as e:
        return {
            "success": False,
            "post_id": post_id,
            "message": f"发布失败: {e}",
            "url": "",
        }


# ──────────────────────────────────────────────
# 测试连接
# ──────────────────────────────────────────────

def test_cnblogs_connection(user_id: str) -> dict:
    """测试博客园连接是否正常"""
    cnblogs_cfg = get_cnblogs_config(user_id)
    username = cnblogs_cfg.get("username", "")
    api_token = cnblogs_cfg.get("api_token", "")

    if not username or not api_token:
        return {"success": False, "message": "请先配置博客园用户名和 API Token"}

    try:
        client = _get_rpc_client(username)
        blogs = client.blogger.getUsersBlogs("", username, api_token)
        if blogs:
            return {
                "success": True,
                "message": f"连接成功！博客: {blogs[0].get('blogName', username)}",
                "blog_url": blogs[0].get("url", ""),
            }
        return {"success": False, "message": "未找到关联博客"}
    except xmlrpc.client.Fault as e:
        return {"success": False, "message": f"认证失败: {e.faultString}"}
    except Exception as e:
        return {"success": False, "message": f"连接失败: {e}"}
