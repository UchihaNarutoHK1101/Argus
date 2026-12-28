# Kết nối Google Calendar và Gmail

Mặc định dự án dùng lịch và thư giả lập (`MCP_BACKEND=mock`), không cần tài khoản Google. Làm theo trang này khi muốn thử với tài khoản thật.

Khi bật:
- **Lịch:** hệ thống đọc giờ bận trong Google Calendar khi tìm khung giờ, và tạo sự kiện thật sau khi bạn bấm **Xác nhận và tạo lịch**. Google không gửi email mời cho người tham dự.
- **Thư:** bấm **Duyệt và gửi** thì một **bản nháp** được tạo trong Gmail. Bạn tự mở Gmail và bấm Gửi.
- **Người nhận:** mọi thư và lịch đều ghi địa chỉ trong `GOOGLE_RECIPIENT` thay cho địa chỉ trong CV, dù giao diện vẫn hiện địa chỉ trong CV.

## Thiết lập trên Google (làm một lần)
1. Mở [Google Cloud Console](https://console.cloud.google.com/projectcreate) và tạo một project, ví dụ `argus-test`.
2. Bật hai API cho project đó: [Google Calendar API](https://console.cloud.google.com/apis/library/calendar-json.googleapis.com) và [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com).
3. Mở [Google Auth Platform](https://console.cloud.google.com/auth/overview), bấm Get started, điền tên app và email, chọn **External**. Sau đó vào mục **Audience**, thêm chính Gmail của bạn vào **Test users**.
4. Vào mục **Clients**, tạo client loại **Desktop app**, tải file JSON về và lưu thành `secrets/google-client.json` trong thư mục dự án.

## Đăng nhập và bật
5. Chạy ở thư mục gốc của dự án:
   ```bash
   uv run --package hireagent-mcp python -m hireagent_mcp.google_login
   ```
   Trình duyệt mở ra: chọn tài khoản vừa thêm ở bước 3. Google báo app chưa được xác minh vì đây là app của riêng bạn; bấm tiếp tục và tích đủ các quyền. Token được lưu vào `secrets/google-token.json`.
6. Sửa `.env`:
   ```env
   MCP_BACKEND=google
   GOOGLE_RECIPIENT=<địa chỉ thử nghiệm của bạn>
   ```
7. Chạy `docker compose up --build -d`. Mở http://localhost:8100/health, thấy `"backend": "google"` là được.

Muốn quay lại giả lập: đặt `MCP_BACKEND=mock` rồi chạy lại `docker compose up -d`.

## Lưu ý
- Thư mục `secrets/` không vào git và không vào Docker image. Đừng gửi hai file trong đó cho ai: file token cho phép soạn, gửi thư và sửa lịch bằng tài khoản của bạn.
- App ở trạng thái Testing có đăng nhập [hết hạn sau 7 ngày](https://support.google.com/cloud/answer/15549945). Khi thấy lỗi `Google login expired`, chạy lại bước 5 rồi `docker compose restart mcp-server`.
- MCP server không khởi động: xem `docker compose logs mcp-server`. Thường là thiếu `GOOGLE_RECIPIENT` hoặc chưa có file token.
- `GOOGLE_RECIPIENT=candidate` ghi địa chỉ thật của ứng viên. Đừng dùng với CV mẫu, vì địa chỉ trong đó là bịa và có thể trùng với người thật.
- Thu hồi quyền: [myaccount.google.com/connections](https://myaccount.google.com/connections).
