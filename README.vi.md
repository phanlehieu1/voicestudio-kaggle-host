# VoiceStudio Kaggle Host

Chạy VoiceStudio trên GPU Kaggle (Tesla T4) và mở qua tunnel Pinggy.

Bản tiếng Anh: [README.md](README.md)

## Notebook làm gì

1. Clone VoiceStudio tại commit ghim `d535c6b26`.
2. Cài dependencies bằng `uv` với các file constraint của repo gốc, thêm `nvidia-cudnn-cu12==8.9.7.29` vào `cudnn8_compat`.
3. Build frontend bằng `bun@1.4.2`.
4. Chạy backend Uvicorn một lần tại `127.0.0.1:3900` với `--no-proxy-headers` để giữ `request.client.host = 127.0.0.1`. Pinggy chuyển tiếp qua SSH tunnel; nếu tin `X-Forwarded-For` thì mọi request thành remote và bị chặn ở cổng admin `loopback origin required` khi cài gói mô hình.
5. Chạy tunnel Pinggy dưới supervisor. Pinggy bản free cắt kết nối sau 60 phút; notebook tự nối lại và in URL mới `VOICESTUDIO_URL[n]` trong Logs. Backend, model đã nạp và `/kaggle/working` vẫn giữ nguyên.
6. `OMNIVOICE_ALLOWED_HOSTS` chứa hậu tố miền Pinggy (`.pinggy-free.link`, `.free.pinggy.net`, …) để subdomain mới qua được kiểm tra DNS-rebinding mà không cần khởi động lại backend.

## Tệp

- `create.py` — sinh `voicestudio.ipynb` và `kernel-metadata.json`.
- `voicestudio.ipynb` / `kernel-metadata.json` — kernel chính (T4).
- `p100/` — bản kernel thứ hai cho phép chạy song song 2 phiên; lưu ý Kaggle đã khai tử `NvidiaTeslaP100`, phiên thực tế vẫn chạy trên T4.

## Chạy

Yêu cầu: Kaggle CLI đã đăng nhập (`kaggle`), tài khoản có GPU quota.

```bash
git clone https://github.com/phanlehieu1/voicestudio-kaggle-host.git
cd voicestudio-kaggle-host
VOICESTUDIO_KAGGLE_OWNER=<your-kaggle-username> python create.py
kaggle kernels push -p . --accelerator NvidiaTeslaT4 --timeout 4200
```

Phiên thứ hai (tùy chọn, tối đa 2 phiên đồng thời):

```bash
cd p100
kaggle kernels push -p . --accelerator NvidiaTeslaT4 --timeout 4200
```

Theo dõi trạng thái và log:

```bash
kaggle kernels status <owner>/voicestudio-pinggy-private
kaggle kernels logs <owner>/voicestudio-pinggy-private
```

Sau dòng `Backend healthy`, Logs sẽ có:

```
VOICESTUDIO_URL[1]: https://<host>.run.pinggy-free.link
TUNNEL_USER: studio
TUNNEL_PASSWORD: <random>
```

Đăng nhập bằng HTTP Basic với cặp `TUNNEL_USER` / `TUNNEL_PASSWORD`. Mỗi lần tunnel xoay sẽ in URL mới cùng mật khẩu tunnel.

## Cấu hình

Đặt biến môi trường `VOICESTUDIO_KAGGLE_OWNER=<your-kaggle-username>` trước khi chạy `python create.py` để các tệp `kernel-metadata.json` sinh ra dùng đúng tên tài khoản Kaggle của bạn (nếu chưa đặt, mặc định dùng giá trị giữ chỗ `YOUR_KAGGLE_USERNAME`).

- Linux / macOS: `VOICESTUDIO_KAGGLE_OWNER=<your-kaggle-username> python create.py`
- PowerShell: `$env:VOICESTUDIO_KAGGLE_OWNER="<your-kaggle-username>"; python create.py`

ID kernel phải khớp với tài khoản Kaggle sở hữu API token đang dùng; nếu không, `kaggle kernels push` sẽ báo lỗi `409 Conflict`.

## Dọn dẹp

```bash
kaggle kernels delete <owner>/voicestudio-pinggy-private -y
kaggle kernels delete <owner>/voicestudio-pinggy-p100 -y
```

Phiên Kaggle là tạm thời và tiêu thụ GPU quota; dữ liệu trong `/kaggle/working` mất khi phiên kết thúc.

## Giấy phép

MIT — xem [LICENSE](LICENSE).
