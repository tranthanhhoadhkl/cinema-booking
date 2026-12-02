# Triển khai lên Internet với tên miền riêng và HTTPS

Hướng dẫn dùng một máy chủ ảo (VPS) chạy Ubuntu 22.04 hoặc 24.04. Đây là cách
phổ biến và chạy ổn định nhất cho FastAPI + MySQL. Có thể thuê VPS ở bất kỳ nhà
cung cấp nào trong hoặc ngoài nước, gói 1 GB RAM là đủ cho website nhỏ.

Mô hình sau khi xong:

```
Trình duyệt --HTTPS--> Nginx (cổng 443, chứng chỉ SSL)
                         --> Uvicorn chạy FastAPI (127.0.0.1:8000, quản lý bởi systemd)
                               --> MySQL (chỉ nghe ở localhost)
```

## 1. Chuẩn bị

- Một VPS Ubuntu, có địa chỉ IP công khai và quyền `sudo`.
- Một tên miền, ví dụ `vexemphim.vn`.
- Ở trang quản lý DNS của tên miền, tạo 2 bản ghi A trỏ về IP của VPS:
  `@` và `www`. Đợi vài phút đến vài giờ để DNS cập nhật (kiểm tra bằng `ping vexemphim.vn`).

## 2. Cài phần mềm trên VPS

```bash
ssh ten_user@IP_VPS
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip mysql-server nginx git
sudo ufw allow OpenSSH && sudo ufw allow 'Nginx Full' && sudo ufw enable
```

## 3. Tạo database MySQL

```bash
sudo mysql_secure_installation
sudo mysql
```

```sql
CREATE DATABASE cinema_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'cinema_user'@'localhost' IDENTIFIED BY 'MAT_KHAU_MANH_VA_DAI';
GRANT ALL PRIVILEGES ON cinema_db.* TO 'cinema_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

MySQL mặc định chỉ nghe ở `127.0.0.1`, không mở cổng 3306 ra Internet.

## 4. Đưa mã nguồn lên

Cách 1, dùng Git (khuyên dùng): đẩy dự án lên một repository riêng tư, rồi:

```bash
sudo mkdir -p /srv/cinema && sudo chown $USER /srv/cinema
git clone <dia_chi_repo> /srv/cinema
```

Cách 2, chép trực tiếp từ máy bạn: `scp -r cinema ten_user@IP_VPS:/srv/`

File `.env` không nằm trong Git (đã có trong `.gitignore`), nên tạo mới trên VPS:

```bash
cd /srv/cinema
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env
nano .env
```

Điền `DB_USER=cinema_user`, `DB_PASSWORD`, `JWT_SECRET` mới (khác với máy cá nhân),
và `ADMIN_PASSWORD` tạm thời. Sau đó:

```bash
chmod 600 .env
venv/bin/python scripts/init_db.py          # KHÔNG dùng --demo trên website thật
nano .env                                    # xóa giá trị ADMIN_PASSWORD
```

Muốn tạo thêm tài khoản: `venv/bin/python scripts/create_admin.py --role staff`.

## 5. Chạy ứng dụng bằng systemd

systemd giúp ứng dụng tự khởi động lại khi lỗi hoặc khi VPS khởi động lại.

```bash
sudo cp deploy/cinema.service /etc/systemd/system/cinema.service
sudo nano /etc/systemd/system/cinema.service      # sửa User= thành tên user của bạn
sudo chown -R $USER:www-data /srv/cinema/static/uploads
sudo systemctl daemon-reload
sudo systemctl enable --now cinema
sudo systemctl status cinema                       # phải thấy "active (running)"
curl http://127.0.0.1:8000/api/health              # {"status":"ok",...}
```

Xem log khi có lỗi: `sudo journalctl -u cinema -n 100 --no-pager`.

## 6. Cấu hình Nginx

```bash
sudo cp deploy/nginx-cinema.conf /etc/nginx/sites-available/cinema
sudo nano /etc/nginx/sites-available/cinema        # thay vexemphim.vn bằng tên miền của bạn
sudo ln -s /etc/nginx/sites-available/cinema /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

Mở `http://ten-mien-cua-ban` để kiểm tra.

## 7. Bật HTTPS miễn phí bằng Let's Encrypt

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d vexemphim.vn -d www.vexemphim.vn
```

Certbot tự sửa cấu hình Nginx, chuyển HTTP sang HTTPS và tự gia hạn chứng chỉ.
Kiểm tra gia hạn: `sudo certbot renew --dry-run`.

## 8. Kiểm tra sau khi triển khai

```bash
cd /srv/cinema
ADMIN_USERNAME=admin ADMIN_PASSWORD=... venv/bin/python scripts/smoke_test.py https://vexemphim.vn
```

Lưu ý: script tạo vài vé thử rồi hủy chúng, nên vé đã hủy sẽ xuất hiện trong
"Vé đã bán". Kiểm tra thêm bằng tay: đặt vé trên điện thoại, đăng nhập quản trị,
xem dashboard, thử tải poster.

## 9. Cập nhật phiên bản mới

```bash
cd /srv/cinema
git pull
venv/bin/pip install -r requirements.txt
sudo systemctl restart cinema
```

Không chạy lại `init_db.py` trên website thật: lệnh này xóa toàn bộ dữ liệu.

## 10. Sao lưu database hằng ngày

```bash
sudo mkdir -p /var/backups/cinema
sudo crontab -e
```

Thêm dòng (sao lưu lúc 2 giờ sáng, giữ 14 ngày):

```
0 2 * * * mysqldump --single-transaction cinema_db | gzip > /var/backups/cinema/cinema_$(date +\%F).sql.gz && find /var/backups/cinema -mtime +14 -delete
```

## Ghi chú về hosting dùng chung (cPanel)

Một số gói hosting cPanel có mục "Setup Python App" (Passenger). FastAPI là ứng
dụng ASGI nên cần thêm bộ chuyển đổi `a2wsgi` và tạo file `passenger_wsgi.py`:

```python
from a2wsgi import ASGIMiddleware
from app.main import app as asgi_app
application = ASGIMiddleware(asgi_app)
```

Cách này chạy được nhưng chậm hơn và khó xem log hơn VPS, nên chỉ dùng khi không có lựa chọn khác.

## Bảo mật cần nhớ

- Không đưa file `.env` lên Git, không gửi qua chat. Mỗi môi trường dùng `JWT_SECRET` riêng.
- Đổi `JWT_SECRET` sẽ đăng xuất mọi tài khoản quản trị.
- Bộ đếm chống spam lưu trong bộ nhớ của từng tiến trình. Với 2 worker, giới hạn
  thực tế gấp đôi. Đủ cho website nhỏ; website lớn nên dùng Redis.
