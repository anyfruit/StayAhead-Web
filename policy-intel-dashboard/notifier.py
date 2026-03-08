"""
notifier.py — 可选 SMTP 邮件推送模块
=======================================
通过环境变量配置（不配置则所有发送操作静默跳过）：

    SMTP_HOST   SMTP 服务器主机（必须）
    SMTP_PORT   端口，默认 587（STARTTLS）
    SMTP_USER   登录用户名 / 邮箱
    SMTP_PASS   密码 / 应用专用密码
    SMTP_FROM   发件人地址（默认同 SMTP_USER）

常见提供商配置示例：
  Gmail (需开启"应用密码"):
      SMTP_HOST=smtp.gmail.com SMTP_PORT=587
      SMTP_USER=you@gmail.com  SMTP_PASS=<16位应用密码>

  企业 / 本地 SMTP:
      SMTP_HOST=mail.company.com SMTP_PORT=587
      SMTP_USER=policy@company.com SMTP_PASS=xxx

  本地测试（MailHog / Mailpit）:
      SMTP_HOST=127.0.0.1 SMTP_PORT=1025
      SMTP_USER=test SMTP_PASS=test   # 不验证密码
"""
import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional

log = logging.getLogger("notifier")

# ── 读取环境变量 ─────────────────────────────────────────────
SMTP_HOST = os.environ.get("SMTP_HOST", "").strip()
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "").strip()
SMTP_PASS = os.environ.get("SMTP_PASS", "").strip()
SMTP_FROM = (os.environ.get("SMTP_FROM", "") or SMTP_USER or "no-reply@policyintel.local").strip()


def smtp_configured() -> bool:
    """检查 SMTP 是否已配置。

    v1 默认只要求 SMTP_HOST 存在：
    - 本地测试（Mailpit/MailHog）通常不需要账号密码
    - 企业 SMTP / Gmail 则建议配置 SMTP_USER/SMTP_PASS（有则登录，无则跳过）
    """
    return bool(SMTP_HOST)


def send_email(
    to: str,
    subject: str,
    html_body: str,
    text_body: str = "",
) -> bool:
    """
    发送邮件。

    Returns:
        True  — 发送成功
        False — SMTP 未配置 / 地址无效 / 发送失败（已 log）
    """
    if not smtp_configured():
        log.debug("SMTP 未配置，跳过邮件发送")
        return False
    if not to or "@" not in to:
        log.warning("无效收件人地址: %r，跳过", to)
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = SMTP_FROM or SMTP_USER
        msg["To"]      = to
        if text_body:
            msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
            smtp.ehlo()
            try:
                smtp.starttls()
                smtp.ehlo()
            except smtplib.SMTPException:
                pass  # 本地测试服务器可能不支持 STARTTLS
            if SMTP_PASS:
                smtp.login(SMTP_USER, SMTP_PASS)
            smtp.sendmail(msg["From"], [to], msg.as_string())

        log.info("邮件已发送: %s ← %s", to, subject)
        return True

    except Exception as exc:
        log.error("邮件发送失败: %s", exc)
        return False


# ── HTML 模板构建 ─────────────────────────────────────────────

def _item_rows_html(items: List[dict]) -> str:
    rows = ""
    for it in items:
        title   = it.get("title", "(无标题)")[:120]
        url     = it.get("url", "#") or "#"
        date    = it.get("date", "") or "—"
        source  = it.get("source_name", "") or ""
        region  = it.get("region", "") or ""
        changed = it.get("is_changed", False)
        changed_badge = (
            '<span style="margin-left:6px;background:#fef3c7;color:#92400e;'
            'padding:1px 6px;border-radius:3px;font-size:11px">已更新</span>'
            if changed else ""
        )
        rows += f"""
        <tr>
          <td style="padding:9px 8px;border-bottom:1px solid #e2e8f0">
            <a href="{url}" style="color:#2563eb;text-decoration:none;font-weight:500">{title}</a>
            {changed_badge}
          </td>
          <td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;color:#64748b;
                     font-size:12px;white-space:nowrap">{date[:10]}</td>
          <td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;color:#64748b;font-size:12px">{source}</td>
          <td style="padding:9px 8px;border-bottom:1px solid #e2e8f0;color:#15803d;font-size:12px">{region}</td>
        </tr>
        """
    return rows


def build_notification_html(
    items: List[dict],
    subtitle: str = "订阅匹配通知",
    sub_name: str = "",
) -> str:
    """构建单次即时通知的 HTML 邮件正文"""
    rows = _item_rows_html(items)
    sub_line = f"<p style='color:#94a3b8;margin:4px 0 0;font-size:12px'>订阅：{sub_name}</p>" if sub_name else ""
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>储能政策情报通知</title></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC',sans-serif;
             color:#1e293b;background:#f0f2f7;padding:20px">
  <div style="max-width:720px;margin:0 auto">
    <div style="background:#0f172a;color:#fff;padding:16px 20px;border-radius:8px 8px 0 0">
      <h2 style="margin:0;font-size:17px">⚡ 储能政策情报看板 — {subtitle}</h2>
      {sub_line}
    </div>
    <div style="background:#fff;border:1px solid #e2e8f0;border-top:none;
                border-radius:0 0 8px 8px;overflow:hidden">
      <table style="width:100%;border-collapse:collapse">
        <thead>
          <tr style="background:#f8fafc">
            <th style="padding:10px 8px;text-align:left;font-size:12px;color:#475569;font-weight:600">标题</th>
            <th style="padding:10px 8px;text-align:left;font-size:12px;color:#475569;font-weight:600">日期</th>
            <th style="padding:10px 8px;text-align:left;font-size:12px;color:#475569;font-weight:600">来源</th>
            <th style="padding:10px 8px;text-align:left;font-size:12px;color:#475569;font-weight:600">地区</th>
          </tr>
        </thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    <p style="font-size:11px;color:#94a3b8;margin-top:12px;text-align:center">
      本邮件由储能政策情报看板自动生成 · 登录系统可在订阅管理中取消邮件通知
    </p>
  </div>
</body></html>"""


def build_digest_html(
    sections: List[dict],
    period_label: str = "每日摘要",
) -> str:
    """
    构建日/周摘要邮件。
    sections: [{"subscription_name": str, "items": [item_dict, ...]}, ...]
    """
    content = ""
    for sec in sections:
        name  = sec.get("subscription_name", "订阅")
        items = sec.get("items", [])
        if not items:
            continue
        rows = _item_rows_html(items)
        content += f"""
        <h3 style="margin:20px 0 8px;font-size:14px;color:#0f172a;
                   border-bottom:1px solid #e2e8f0;padding-bottom:6px">
          📬 {name} <span style="font-size:12px;color:#94a3b8;font-weight:400">({len(items)} 条)</span>
        </h3>
        <table style="width:100%;border-collapse:collapse;margin-bottom:8px">
          <thead>
            <tr style="background:#f8fafc">
              <th style="padding:8px;text-align:left;font-size:11px;color:#475569">标题</th>
              <th style="padding:8px;text-align:left;font-size:11px;color:#475569">日期</th>
              <th style="padding:8px;text-align:left;font-size:11px;color:#475569">来源</th>
              <th style="padding:8px;text-align:left;font-size:11px;color:#475569">地区</th>
            </tr>
          </thead>
          <tbody>{rows}</tbody>
        </table>
        """
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>储能政策情报 {period_label}</title></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC',sans-serif;
             color:#1e293b;background:#f0f2f7;padding:20px">
  <div style="max-width:720px;margin:0 auto">
    <div style="background:#0f172a;color:#fff;padding:16px 20px;border-radius:8px 8px 0 0">
      <h2 style="margin:0;font-size:17px">⚡ 储能政策情报看板 — {period_label}</h2>
    </div>
    <div style="background:#fff;border:1px solid #e2e8f0;border-top:none;
                border-radius:0 0 8px 8px;padding:16px 20px">
      {content or '<p style="color:#94a3b8">暂无符合条件的新内容</p>'}
    </div>
    <p style="font-size:11px;color:#94a3b8;margin-top:12px;text-align:center">
      本邮件由储能政策情报看板自动生成 · 如不想接收请在系统内取消订阅
    </p>
  </div>
</body></html>"""


# ── 独立测试 ───────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    if not smtp_configured():
        print("SMTP 未配置。请设置环境变量：")
        print("  export SMTP_HOST=smtp.example.com")
        print("  export SMTP_PORT=587")
        print("  export SMTP_USER=user@example.com")
        print("  export SMTP_PASS=your_password")
        sys.exit(1)

    test_to = sys.argv[1] if len(sys.argv) > 1 else SMTP_USER
    test_items = [
        {"title": "测试条目：广东储能电站并网规范（征求意见稿）",
         "url": "https://example.com", "date": "2026-03-04",
         "source_name": "广东省发改委", "region": "广东"},
        {"title": "国家能源局关于推进新型储能参与电力市场的指导意见",
         "url": "https://example.com/2", "date": "2026-03-03",
         "source_name": "国家能源局", "region": "全国", "is_changed": True},
    ]
    html = build_notification_html(test_items, sub_name="储能政策 - 全国+广东")
    ok = send_email(test_to, "【测试】储能政策情报通知", html)
    print("发送结果:", "✅ 成功" if ok else "❌ 失败")
