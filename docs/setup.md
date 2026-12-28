# Cài đặt chi tiết, cấu hình và đổi model

Chạy nhanh bằng Docker: xem [README](../README.vi.md#cài-đặt-và-chạy). Trang này dành cho người muốn sửa code, đổi model hoặc dùng Google Calendar và Gmail.

Tên dự án là Argus. Package Python, database và biến nội bộ vẫn mang tên cũ `hireagent`.

## Mục lục
- [Dùng thử từng bước](#dùng-thử-từng-bước)
- [Sửa code khi đang chạy Docker](#sửa-code-khi-đang-chạy-docker)
- [Phát triển không dùng Docker](#phát-triển-không-dùng-docker)
- [Cấu hình](#cấu-hình)
- [Đổi model](#đổi-model)

## Dùng thử từng bước
1. **Vị trí tuyển** → tạo vị trí mới từ JD, hoặc dùng JD mẫu đã seed.
2. Tab **Rubric chấm điểm** → bấm tạo rubric bằng AI, chỉnh tiêu chí, mức quan trọng, tiêu chí bắt buộc rồi lưu.
3. Tab **Ứng viên** → kéo thả PDF vào (tối đa 50 file, mỗi file 5 MB). Thẻ ứng viên tự chuyển cột: Chưa chấm → Đã đọc → Đã chấm → Shortlist / Từ chối.
4. **Hàng chờ duyệt** → xem email nháp, sửa nếu cần, **Duyệt và gửi**. Khi ứng viên trả lời thư mời, chọn giờ họ muốn rồi bấm **Xác nhận và tạo lịch**; thư xác nhận được soạn sẵn để bạn duyệt. CV nghi tấn công có ba lựa chọn: *Bỏ cờ, chấm tiếp*, *Từ chối, soạn thư từ chối*, *Loại, không gửi email*.
5. Bấm vào một CV để xem điểm từng tiêu chí; bấm một tiêu chí để tô sáng bằng chứng trên bản PDF gốc.
6. **Số liệu** → tổng quan theo stage, điểm trung bình, tỉ lệ người duyệt sửa email.

Tên người duyệt nhập ở góc dưới bên trái; mọi quyết định được ghi vào audit log với tên đó.

## Sửa code khi đang chạy Docker
`api` tự nạp lại code Python (thư mục `apps/api/hireagent` được mount vào container). `worker` cần `docker compose restart worker`. `web` cần `docker compose up --build -d web`. Đổi `.env` thì chạy `docker compose up -d` để tạo lại container.

## Phát triển không dùng Docker
Cần Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 22 + pnpm 10, Postgres 16 có pgvector và Redis (dễ nhất: `docker compose up -d postgres redis`).

```bash
make install       # uv sync --all-packages + pnpm install
make migrate       # alembic upgrade head
cd apps/api && uv run --package hireagent-api uvicorn hireagent.main:app --reload   # API :8000
uv run --package hireagent-api arq hireagent.worker.WorkerSettings                   # worker (chạy trong apps/api)
uv run --package hireagent-mcp python -m hireagent_mcp.server                         # MCP :8100
cd apps/web && pnpm dev                                                              # web :3000

make test          # pytest cho api và mcp-server (test cần DB tự bỏ qua khi không có Postgres)
make lint          # ruff, mypy strict, eslint
make fmt
```

Không có `make` (Windows): mở `Makefile` và chạy từng lệnh bên trong.

## Cấu hình
Mọi cấu hình nằm trong `.env`, mẫu đầy đủ ở [.env.example](../.env.example). Các biến hay dùng:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama`, `anthropic` hoặc `openai` (gồm cả server tương thích OpenAI) |
| `LLM_MODEL_PARSE` | `qwen3.5:9b` | Model cho việc trích xuất: đọc CV, OCR |
| `LLM_MODEL_REASON` | `qwen3.5:9b` | Model cho việc suy luận: chấm điểm, viết email, tạo rubric, LLM judge |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Docker Compose tự đổi thành `host.docker.internal` |
| `OLLAMA_NUM_CTX` | `8192` | Context mỗi lượt gọi. Đủ cho CV + rubric và giữ model 9B trong GPU 8 GB |
| `OLLAMA_REASON_THINKING` | `false` | Bật thinking cho vai trò reason. Chậm hơn nhiều lần, xem [số đo](benchmark.md) |
| `OLLAMA_KEEP_ALIVE` | `30m` | Giữ model trong bộ nhớ giữa các CV |
| `OPENAI_BASE_URL` | trống | URL server tương thích OpenAI (LM Studio, vLLM, OpenRouter...) |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` | trống | Chỉ cần khi dùng provider tương ứng |
| `LLM_TIMEOUT_S`, `LLM_MAX_RETRIES` | `120`, `3` | Timeout và số lần thử lại lỗi mạng |
| `GUARD_CLASSIFIER_MODEL` | Prompt-Guard 86M (vi) | Lớp classifier của Guard, cần `uv sync --group ml`. Để trống để tắt |
| `MCP_BACKEND` | `mock` | `google` dùng Google Calendar + Gmail **draft** ; làm theo [hướng dẫn kết nối Google](google.md) |
| `GOOGLE_RECIPIENT` | trống | Bắt buộc khi dùng `google`: địa chỉ thử nghiệm nhận thay mọi ứng viên |
| `MCP_AUTH_TOKEN` | trống | Token dùng chung giữa API/worker và MCP server |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | trống | Bật tracing Langfuse khi có cả hai |

## Đổi model
Code agent không gọi SDK của hãng nào trực tiếp. Mọi lượt gọi đi qua `get_chat_model(role)` trong [`apps/api/hireagent/llm/client.py`](../apps/api/hireagent/llm/client.py), nên đổi model chỉ cần sửa `.env` rồi `docker compose up -d`. Có hai vai trò: `parse` (trích xuất, không cần suy luận sâu) và `reason` (chấm điểm, viết thư). Hai vai trò có thể dùng hai model khác nhau.

Mọi model phải hỗ trợ **structured output theo JSON schema**. Model nào hay trả JSON sai sẽ bị gọi lại và chậm hơn; tỉ lệ JSON hợp lệ đo bằng E5.

### Model khác trên Ollama
```env
LLM_PROVIDER=ollama
LLM_MODEL_PARSE=qwen3.5:4b
LLM_MODEL_REASON=qwen3.5:9b
```
- Chạy `ollama pull <model>` trước. Banner trên giao diện và `GET /health/llm` báo nếu thiếu model.
- Nên dùng **cùng một model** cho cả hai vai trò nếu GPU nhỏ: hai model khác nhau không vừa VRAM cùng lúc nên Ollama phải nạp lại model mỗi lần đổi.
- OCR cho CV dạng ảnh cần model có vision (qwen3.5 có sẵn). Model không có vision vẫn chấm được CV dạng chữ.
- Gợi ý theo VRAM: 6 GB trở xuống dùng `qwen3.5:4b`. 8 GB dùng `qwen3.5:9b` với `OLLAMA_NUM_CTX=8192`. 16 GB trở lên có thể thử model lớn hơn và bật thinking với `OLLAMA_NUM_CTX=16384`.
- Kiểm tra model có nằm hết trong GPU: `ollama ps`, cột PROCESSOR nên là `100% GPU`. Có phần CPU là sẽ chậm đi rõ rệt.

### Claude (Anthropic)
```env
LLM_PROVIDER=anthropic
LLM_MODEL_PARSE=claude-haiku-5-5
LLM_MODEL_REASON=claude-sonnet-5-5
ANTHROPIC_API_KEY=...
```
Chi phí mỗi lượt gọi được tính theo bảng giá trong [`llm/pricing.py`](../apps/api/hireagent/llm/pricing.py) và hiện trong báo cáo eval. Lưu ý: khi đó nội dung CV (đã ẩn danh ở bước chấm, chưa ẩn danh ở bước đọc CV) được gửi lên API của hãng.

### OpenAI hoặc server tương thích OpenAI
```env
LLM_PROVIDER=openai
LLM_MODEL_PARSE=<tên model>
LLM_MODEL_REASON=<tên model>
OPENAI_API_KEY=...                                   # server local: chuỗi bất kỳ
OPENAI_BASE_URL=http://host.docker.internal:1234/v1  # LM Studio; để trống nếu dùng OpenAI
```
Cách này dùng được với LM Studio, vLLM, llama.cpp server, OpenRouter và các dịch vụ khác có API tương thích OpenAI. Server cần hỗ trợ `response_format` kiểu `json_schema`. Trong Docker, server chạy trên máy host phải gọi qua `host.docker.internal` thay vì `localhost`.

### Thêm provider mới
Thêm một nhánh trong `get_chat_model` trả về `BaseChatModel` của LangChain có hỗ trợ `with_structured_output(method="json_schema")`, thêm giá trị vào `llm_provider` trong [`config.py`](../apps/api/hireagent/config.py), rồi thêm một file cấu hình trong `evals/configs/` để so sánh.
