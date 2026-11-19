# Deploy Telegram Bot Lich Cup Dien

## Tự động build bằng GitHub Actions

Workflow `.github/workflows/docker.yml` chạy khi push `main`, mở/cập nhật PR
vào `main`, hoặc chọn Run workflow trong tab Actions.

- Kiểm tra cú pháp Python và test SPC ngoại tuyến.
- Build Docker image Linux amd64, kiểm tra dependencies và file dữ liệu.
- Chỉ push/chạy thủ công trên `main` mới đẩy image lên GHCR.
- Image: `ghcr.io/banhkuleo/telegram-bot-lichcupdien:latest` và tag SHA đầy đủ của commit.
- Dùng `GITHUB_TOKEN` tự cấp, không cần tạo secret cho bước build/publish.
- Không tự deploy VPS, không đưa token bot hoặc SQLite vào image.

Commit cả Dockerfile, .dockerignore, compose.yaml và workflow rồi push.
Xem kết quả tại GitHub > Actions > Docker CI. Image xuất hiện trong Packages.
Không đổi package thành public nếu chưa muốn công khai mã được đóng gói trong image.

### VPS dùng image đã build

Chỉ dùng sau khi đã chuyển DB và dừng service systemd theo hướng dẫn Docker
bên dưới. Không chạy hai phiên bot cùng token.

Nếu package private, đăng nhập GHCR trên VPS bằng tài khoản GitHub có quyền
đọc package và PAT classic có scope `read:packages`; nhập PAT tại lời nhắc
mật khẩu, không ghi token trực tiếp vào lệnh hoặc Git:

```bash
docker login ghcr.io -u banhkuleo
```

Sau khi workflow của commit cần triển khai thành công:

```bash
cd /root/telegram-bot-lichcupdien &&
git pull --ff-only origin main &&
docker compose config --quiet &&
docker compose pull bot &&
docker compose up -d --no-build bot &&
docker compose ps &&
docker compose logs --tail=100 bot
```

Không cần cài Python trên VPS khi đã chuyển hoàn toàn sang Docker.
Để cố định phiên bản hoặc quay lại image cũ, đặt `BOT_IMAGE` trong `.env`
thành `ghcr.io/banhkuleo/telegram-bot-lichcupdien:<SHA đầy đủ>`, rồi chạy lại
`docker compose pull bot && docker compose up -d --no-build bot`.
Bỏ `BOT_IMAGE` để tiếp tục nhận `latest`. Không xoá thư mục `data/`.

## Chạy bằng Docker Compose trên VPS

Yêu cầu Docker Engine và Docker Compose plugin. Kiểm tra:

```bash
docker version
docker compose version
```

Nếu chưa cài, dùng hướng dẫn chính thức: https://docs.docker.com/engine/install/ubuntu/
Không chạy đồng thời container và service systemd với cùng token Telegram.
Không cần mở cổng; bot dùng long polling. Container chạy bằng UID 10001.
`.env` chỉ được đọc lúc chạy, không đưa vào image. Không chia sẻ đầu ra
`docker compose config` vì có thể chứa token.

### Chuyển từ service hiện tại, giữ dữ liệu

Thực hiện tại `/root/telegram-bot-lichcupdien`. Nếu `git status --short`
có thay đổi chưa lưu, xử lý trước khi pull; không reset hoặc ghi đè.

```bash
cd /root/telegram-bot-lichcupdien &&
git pull --ff-only origin main &&
docker compose config --quiet &&
docker compose build &&
.venv/bin/python test_spc_callbacks.py
```

Chỉ sau khi build và test thành công, dừng bot cũ:

```bash
sudo systemctl stop telegram-bot-lichcupdien
```

Sao lưu từ đường dẫn SQLite trong `.env` sang thư mục dữ liệu container.
Đoạn lệnh chỉ dành cho lần chuyển đầu tiên; từ chối ghi đè DB đích.
Nếu sao lưu lỗi, không chạy container; khởi động lại service cũ.

```bash
.venv/bin/python - <<'PY'
import os
import sqlite3
from pathlib import Path
from dotenv import load_dotenv

load_dotenv('.env')
source = Path(os.getenv('SUBSCRIPTIONS_DB', 'subscriptions.sqlite3')).resolve()
target = Path('data/subscriptions.sqlite3')
if not source.is_file():
    raise SystemExit(f'Không tìm thấy DB nguồn: {source}')
if target.exists():
    raise SystemExit(f'DB đích đã tồn tại, không ghi đè: {target}')
target.parent.mkdir(exist_ok=True)
with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as original:
    with sqlite3.connect(target) as backup:
        original.backup(backup)
print(f'Đã sao lưu: {source} sang {target}')
PY
```

Chỉ tiếp tục khi sao lưu thành công:

```bash
sudo chown -R 10001:10001 /root/telegram-bot-lichcupdien/data &&
sudo chmod 700 /root/telegram-bot-lichcupdien/data &&
docker compose up -d &&
docker compose ps &&
docker compose logs --tail=100 bot
```

Gửi `/start`, thử tra cứu, nút tải lại và danh sách đăng ký cũ.
Chỉ khi bot hoạt động đúng mới tắt tự khởi động service cũ:

```bash
sudo systemctl disable telegram-bot-lichcupdien
```

SQLite mới nằm trong `data/`, tồn tại độc lập với container. Bản DB gốc vẫn
được giữ nguyên. Không xoá `data/`; không đưa DB hoặc `.env` lên Git.

### Cài mới, chưa có dữ liệu

Tạo `.env` từ `.env.example`, điền token và ID quản trị trước khi chạy:

```bash
mkdir -p data &&
sudo chown 10001:10001 data &&
sudo chmod 700 data &&
docker compose up -d --build
```

### Cập nhật những lần sau

```bash
cd /root/telegram-bot-lichcupdien &&
git pull --ff-only origin main &&
docker compose config --quiet &&
docker compose build &&
docker compose run --rm --no-deps bot python -c "import ast; from pathlib import Path; ast.parse(Path('bot.py').read_text(encoding='utf-8'))" &&
docker compose up -d &&
docker compose logs --tail=100 bot
```

### Quay lại systemd

Dừng container trước. Sau khi container đã nhận dữ liệu mới, sửa
`SUBSCRIPTIONS_DB` trong `.env` thành
`/root/telegram-bot-lichcupdien/data/subscriptions.sqlite3` để service dùng
DB mới, tránh mất các đăng ký vừa thêm. Không sửa token.

```bash
docker compose down &&
sudo systemctl enable --now telegram-bot-lichcupdien &&
sudo systemctl status telegram-bot-lichcupdien --no-pager -l
```

## 1. Chuan bi truoc khi push

Khong push cac file runtime/secret:

- `.env`
- `.venv/`
- `subscriptions.sqlite3`
- `__pycache__/`

Neu token Telegram tung bi lo trong chat, log, hoac commit, hay rotate token trong BotFather truoc khi chay production.

## 2. Push len Git

Neu thu muc chua phai Git repo:

```bash
git init
git branch -M main
git add .
git commit -m "Initial bot deployment setup"
git remote add origin <your-git-repo-url>
git push -u origin main
```

Neu da co repo:

```bash
git add .
git commit -m "Prepare VPS deployment"
git push
```

Kiem tra truoc khi commit:

```bash
git status --short
git check-ignore -v .env subscriptions.sqlite3 .venv
```

## 3. Cai dat tren VPS Ubuntu

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
cd /opt
sudo git clone <your-git-repo-url> telegram-bot-lichcupdien
sudo chown -R $USER:$USER /opt/telegram-bot-lichcupdien
cd /opt/telegram-bot-lichcupdien
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
nano .env
```

Trong `.env`, dien:

```bash
TELEGRAM_BOT_TOKEN=...
ADMIN_TELEGRAM_ID=...
SUBSCRIPTIONS_DB=/opt/telegram-bot-lichcupdien/subscriptions.sqlite3
AREA_ALIASES_FILE=/opt/telegram-bot-lichcupdien/area_aliases.json
DAILY_NOTIFY_TIME=07:00
```

Chay thu:

```bash
. .venv/bin/activate
python bot.py
```

Dung bang `Ctrl+C` sau khi thay bot da polling thanh cong.

## 4. Chay bang systemd

Tao service:

```bash
sudo nano /etc/systemd/system/telegram-bot-lichcupdien.service
```

Noi dung:

```ini
[Unit]
Description=Telegram Bot Lich Cup Dien
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/telegram-bot-lichcupdien
EnvironmentFile=/opt/telegram-bot-lichcupdien/.env
ExecStart=/opt/telegram-bot-lichcupdien/.venv/bin/python /opt/telegram-bot-lichcupdien/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Bat service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable telegram-bot-lichcupdien
sudo systemctl start telegram-bot-lichcupdien
sudo systemctl status telegram-bot-lichcupdien
```

Xem log:

```bash
journalctl -u telegram-bot-lichcupdien -f
```

Cap nhat code tren VPS:

```bash
cd /opt/telegram-bot-lichcupdien
git pull
. .venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart telegram-bot-lichcupdien
```

## 5. Backup SQLite

`subscriptions.sqlite3` chua dang ky thong bao va gop y. Backup dinh ky:

```bash
mkdir -p ~/bot-backups
cp /opt/telegram-bot-lichcupdien/subscriptions.sqlite3 ~/bot-backups/subscriptions-$(date +%F).sqlite3
```
