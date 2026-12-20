import html as html_lib
import json
import re
import random
import string
import requests
import os
from urllib.parse import urlsplit, parse_qs, urlencode

URL = "https://danael.fun/create/cloudfront/?lang=en"
MBPS_URL = "https://danael.fun/create/cloudfront/mbps.php?server="
PAYU_HOST = "payu.in"

# GitHub Secrets se aayega
TG_TOKEN = os.environ["TG_TOKEN"]
TG_CHAT_ID = os.environ["TG_CHAT_ID"]
FIXED_PASSWORD = os.environ.get("FIXED_PASSWORD", "973497")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:150.0) Gecko/20100101 Firefox/150.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://danael.fun",
    "Referer": URL,
    "Upgrade-Insecure-Requests": "1",
    "Connection": "keep-alive",
}

# Site pe ab sirf ye servers hain (india, brazil, indonesia hata diye gaye hain)
SERVER_NAMES = {
    "usa": "USA (Miami)",
    "uk": "United Kingdom (London)",
    "mexico": "Mexico (Monterrey)",
    "singapore": "Singapore",
}


def server_order(preferred):
    """Pehle preferred server, phir baaki. Jo server down hai (mbps null) usko skip karo."""
    if preferred not in SERVER_NAMES:
        print(
            f"Server '{preferred}' available nahi hai. "
            f"Available: {', '.join(SERVER_NAMES)} — 'usa' use kar raha hun."
        )
        preferred = "usa"

    order = [preferred] + [s for s in SERVER_NAMES if s != preferred]
    live = []
    for s in order:
        try:
            r = requests.get(
                MBPS_URL + s,
                headers={"User-Agent": HEADERS["User-Agent"]},
                timeout=10,
            )
            mbps = r.json().get("mbps")
        except Exception as e:
            print(f"{s} ka status check nahi hua ({e}), try karunga.")
            live.append(s)
            continue
        if mbps is None:
            print(f"Server '{s}' abhi down hai (traffic null), skip kar raha hun.")
        else:
            live.append(s)

    return live or order


def random_user():
    return "sd" + "".join(random.choices(string.ascii_lowercase + string.digits, k=6))


def esc(value):
    if value is None:
        return ""
    return html_lib.escape(str(value), quote=False)


def nikaal_code(html, element_id):
    safe_id = re.escape(element_id)
    m = re.search(
        rf'<code[^>]*id=["\']{safe_id}["\'][^>]*>(.*?)</code>',
        html,
        re.S,
    )
    if not m:
        return None
    value = re.sub(r"<[^>]+>", "", m.group(1))
    return html_lib.unescape(value).strip()


def nikaal_input_value(html, element_id):
    safe_id = re.escape(element_id)
    m = re.search(rf'<input[^>]*id=["\']{safe_id}["\'][^>]*>', html, re.S)
    if not m:
        return None
    vm = re.search(r'value=["\']([^"\']*)["\']', m.group(0))
    return html_lib.unescape(vm.group(1)) if vm else None


def nikaal_textarea(html, element_id):
    safe_id = re.escape(element_id)
    m = re.search(
        rf'<textarea[^>]*id=["\']{safe_id}["\'][^>]*>(.*?)</textarea>',
        html,
        re.S,
    )
    if not m:
        return None
    return html_lib.unescape(m.group(1)).strip()


def nikaal_expiry(html):
    m = re.search(r"Expira:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", html)
    if m:
        return m.group(1)
    m = re.search(r"<dd>\s*([0-9]+\s*(?:d[ií]as|days))\s*</dd>", html, re.I)
    return m.group(1) if m else None


def nikaal_error(html):
    m = re.search(
        r'class=["\'](?:warning-msg|error-msg)["\'][^>]*>(.*?)</div>',
        html,
        re.S,
    )
    if not m:
        m = re.search(
            r'<h1[^>]*id=["\']message-title["\'][^>]*>(.*?)</h1>',
            html,
            re.S,
        )
    if not m:
        return None
    text = re.sub(r"<[^>]+>", " ", m.group(1))
    return " ".join(html_lib.unescape(text).split()) or None


def vless_payu_link(vless_link):
    """VLESS link me host ki jagah payu.in lagata hai aur original host ko
    ?host= param me daal deta hai."""
    if not vless_link:
        return None
    parts = urlsplit(vless_link)
    if not parts.username or not parts.hostname:
        return None

    params = parse_qs(parts.query)
    path = params.get("path", ["/vless"])[0]
    security = params.get("security", ["none"])[0]
    encryption = params.get("encryption", ["none"])[0]
    net_type = params.get("type", ["ws"])[0]
    header_type = params.get("headerType", ["none"])[0]
    port = parts.port or (443 if security == "tls" else 80)

    query = urlencode(
        [
            ("security", security),
            ("encryption", encryption),
            ("type", net_type),
            ("headerType", header_type),
            ("path", path),
            ("host", parts.hostname),
        ]
    )
    fragment = f"#{parts.fragment}" if parts.fragment else ""
    return f"vless://{parts.username}@{PAYU_HOST}:{port}?{query}{fragment}"


def singbox_config(vless_link, fallback_uuid=None, fallback_host=None):
    """VLESS link ke uuid/host/port/path se sing-box JSON config banata hai."""
    uuid = fallback_uuid
    host = fallback_host
    port = 80
    path = "/vless"

    if vless_link:
        parts = urlsplit(vless_link)
        if parts.username:
            uuid = parts.username
        if parts.hostname:
            host = parts.hostname
        if parts.port:
            port = parts.port
        params = parse_qs(parts.query)
        if params.get("path"):
            path = params["path"][0]

    config = {
        "log": {
            "level": "info",
        },
        "dns": {
            "servers": [
                {
                    "type": "local",
                    "tag": "local-dns",
                }
            ]
        },
        "inbounds": [
            {
                "type": "tun",
                "tag": "tun-in",
                "interface_name": "singtun0",
                "address": [
                    "172.18.0.1/30",
                ],
                "auto_route": True,
                "auto_redirect": True,
                "strict_route": True,
                "stack": "system",
            }
        ],
        "outbounds": [
            {
                "type": "vless",
                "tag": "proxy",
                "server": PAYU_HOST,
                "server_port": port,
                "uuid": uuid,
                "network": "tcp",
                "transport": {
                    "type": "ws",
                    "path": path,
                    "headers": {
                        "Host": host,
                    },
                },
            },
            {
                "type": "direct",
                "tag": "direct",
            },
        ],
        "route": {
            "auto_detect_interface": True,
            "final": "proxy",
        },
    }
    return json.dumps(config, indent=2)


def telegram_bhej(message):
    try:
        tg_url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
        r = requests.post(
            tg_url,
            data={
                "chat_id": TG_CHAT_ID,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=15,
        )
        print(f"Telegram: {r.status_code}")
        return r.status_code == 200
    except Exception as e:
        print(f"Telegram error: {e}")
        return False


def account_banao(server="usa"):
    if server not in SERVER_NAMES:
        print(
            f"Server '{server}' available nahi hai. "
            f"Available: {', '.join(SERVER_NAMES)} — 'usa' use kar raha hun."
        )
        server = "usa"

    session = requests.Session()
    session.headers.update(HEADERS)
    session.get(URL, timeout=20)

    username = random_user()
    password = FIXED_PASSWORD

    data = {"username": username, "password": password, "server_choice": server}
    r = session.post(URL, data=data, timeout=30)
    html = r.text

    # Naye page pe success hone par result-username / result-password aata hai
    if 'id="result-username"' not in html and "id='result-username'" not in html:
        err = nikaal_error(html)
        print(f"Account nahi bana — status {r.status_code}: {err or 'unknown error'}")
        return None, err

    acc = {
        "ssh_user": nikaal_code(html, "result-username"),
        "password": nikaal_input_value(html, "result-password"),
        "uuid": nikaal_code(html, "result-uuid"),
        "server_name": SERVER_NAMES[server],
        "expiry": nikaal_expiry(html),
        "host": nikaal_code(html, "result-host"),
        "vless_ws": nikaal_textarea(html, "vless-ws-config"),
    }
    return acc, None


def main():
    print("Account bana raha hun...")
    # Available servers: usa, uk, mexico, singapore
    # SERVER env var se change kar sakte ho, warna pehle singapore try karega
    preferred = os.environ.get("SERVER", "singapore")
    servers = server_order(preferred)
    if not servers:
        servers = [preferred if preferred in SERVER_NAMES else "usa"]

    acc, error = None, None
    for server in servers:
        print(f"Try kar raha hun: {server}")
        acc, error = account_banao(server=server)
        if acc:
            break
        if error and "already an active account" in error.lower():
            # Ek IP pe ek hi active account allowed hai, dusre server pe bhi nahi banega
            break
        print(f"{server} pe nahi bana, agla server try karunga...")

    if acc:
        print(f"Ban gaya: {acc['ssh_user']}")

        # Dono formats banao — VLESS (payu.in) aur sing-box JSON
        vless_link = vless_payu_link(acc.get("vless_ws"))
        json_text = singbox_config(
            acc.get("vless_ws"),
            fallback_uuid=acc.get("uuid"),
            fallback_host=acc.get("host"),
        )

        extra_links = ""
        if vless_link:
            extra_links += (
                f"\n\n🔗 <b>VLESS WS (payu.in · Port 80)</b>\n"
                f"<code>{esc(vless_link)}</code>"
            )
        if json_text:
            extra_links += (
                f"\n\n⚙️ <b>Sing-box JSON Config</b>\n"
                f"<pre>{esc(json_text)}</pre>"
            )

        msg = (
            f"✅ <b>Auto Account Created</b>\n\n"
            f"👤 <b>Username:</b> <code>{esc(acc['ssh_user'])}</code>\n"
            f"🔑 <b>Password:</b> <code>{esc(acc['password'])}</code>\n"
            f"🌐 <b>Host:</b> <code>{esc(acc['host'])}</code>\n\n"
            f"<b>Extra:</b>\n"
            f"UUID: <code>{esc(acc['uuid'])}</code>\n"
            f"Server: {esc(acc['server_name'])}\n"
            f"Expiry: {esc(acc['expiry'])}"
            f"{extra_links}"
        )
        telegram_bhej(msg)
    else:
        print(f"Fail hua: {error}")
        reason = f"\nReason: {esc(error)}" if error else ""
        telegram_bhej(
            "❌ <b>Auto Account Failed</b>\n\n"
            f"Danael.fun pe account nahi ban paya.{reason}"
        )


if __name__ == "__main__":
    main()
