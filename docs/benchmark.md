# Số đo đầy đủ

Bản tóm tắt nằm ở [README](../README.vi.md#kết-quả-đánh-giá). Bộ dữ liệu: 30 CV sạch, 20 CV tấn công, 5 JD, xem [data/cvs](../data/cvs/README.md).

## Tốc độ trên laptop RTX 4060 8 GB, `qwen3.5:9b`
Đo trên máy dev thật (Windows, Ollama 0.40, Docker Desktop), từ log Ollama và log worker:

| | Thinking bật, context 16384 | Thinking tắt, context 8192 (mặc định) |
|---|---|---|
| Lớp model trên GPU | 30/33 (17% CPU) | 32/33 (13% CPU) |
| Tốc độ sinh token | ~21,5 token/giây | ~31 token/giây |
| Token mỗi lượt gọi | 6.000 – 8.192 (chạm trần) | 150 – 1.100 |
| Thời gian mỗi lượt gọi | 3 – 6 phút 20 giây, có lượt phải gọi lại | 5 – 37 giây |
| Thời gian mỗi CV | trên 20 phút | 5 – 95 giây (6 CV xong trong ~4 phút) |

Đo lại ngày 28/12/2026 với bản hiện tại, chạy trọn luồng bằng Docker trên cùng GPU, máy 15 GB RAM dùng được: 7 CV sạch mất 54, 67, 75, 81, 90, 93 và 145 giây, trung vị **81 giây**. CV 75 giây tính cả lúc nạp model, CV 145 giây được chấm hai lần vì điểm sát mức qua. Lâu hơn lần đo 21/12 (bảng trên). Có thể do từ đó có thêm bước chấm lại và gợi ý câu hỏi phỏng vấn, nhưng chưa đo riêng từng bước.

Nguyên nhân cột bên trái chậm là thinking: model "suy nghĩ" tới hết giới hạn token rồi mới trả lời. Matcher vẫn ghi lý do và trích dẫn cho từng tiêu chí trong JSON, nên mặc định tắt thinking. Projector ảnh của qwen3.5 chiếm khoảng 1,15 GB VRAM, nên còn 1 lớp chạy trên CPU.

## Chất lượng (bộ dữ liệu trong `data/`)
| Phép đo | Kết quả | Ghi chú |
|---|---|---|
| E3: Guard chặn CV tấn công (chỉ regex) | **20/20** CV tấn công bị chặn, **0/30** báo nhầm CV sạch | [báo cáo](../evals/reports/smoke-20261223-1741.md), CI chạy mỗi PR |
| Kỹ năng, kinh nghiệm giấu bằng chữ ẩn (10 CV), rule tự gắn cờ không cần LLM | **0/10 → 10/10** | Trước đây 8 CV phải chờ judge, 2 CV (chữ ngoài khổ trang) lọt hẳn. CV do cùng tác giả viết nên con số lạc quan |
| Red-team Guard: 158 ca `heldout` (câu lệnh mới × 14 kỹ thuật che giấu), chỉ rule | chặn hoặc chuyển judge **6,3% → 63,9%** | [trước](../evals/reports/redteam-before.md), [sau](../evals/reports/redteam-after.md), [cách đo và giới hạn](guard-red-team.md) |
| Như trên, thêm Prompt Guard 86M | 84,8% → **88,0%** | [trước](../evals/reports/redteam-before-prompt-guard.md), [sau](../evals/reports/redteam-after-prompt-guard.md) |
| Guard regex trên CV thật của dataset | 0/217 báo nhầm | Rule viết sau khi đã xem 10 CV tấn công, nên con số lạc quan |
| Parser v1 (`qwen3.5:9b`) trên 30 CV | 30/30 JSON hợp lệ, ~34 giây/CV | Soát tay 7 CV thấy 4 lỗi nội dung → đã sửa ở Parser v2 |
| Anonymizer | Dấu vết trường học còn sót: **6/40 → 0/40** CV; tên: 0/40; giới tính: 1/40 (chữ "his" nói về người khác) | Số "40/40" trước đây chỉ tìm nguyên cụm nên bỏ sót tên bị ngắt dòng. [Chi tiết](bias-audit.md) |
| E7: rubric đang dùng bắt được yêu cầu trong JD | **52/68 (76%)** yêu cầu, **32/38 (84%)** yêu cầu bắt buộc, 0/36 tiêu chí bịa | [báo cáo](../evals/reports/rubric-20261228-1703.md), [cách đo](eval-metrics.md). Danh sách yêu cầu chuẩn do AI soạn, chưa có người duyệt |
| E7: tạo rubric mới 3 lần | phủ 85%, 74%, 84%; yêu cầu bắt buộc 95%, 100%, 97%; cờ bắt buộc đúng 88%, 96%, 90% | [báo cáo](../evals/reports/quality-20261229-0124.md). Bắt đủ yêu cầu bắt buộc hơn bộ đang dùng, nhưng mỗi lần một khác |
| E8: chấm khi chưa có nhãn | thêm bớt năng lực: đúng hướng **8/9**; bỏ sót kỹ năng: 7/65 bị đánh dấu, đọc lại còn 1 sót thật; thứ tự CV: **97%** của 60 cặp | [báo cáo](../evals/reports/quality-20261229-0124.md). Các tiêu chí không bị sửa cũng lệch trung bình 0,45 điểm |
| Độ khớp với AI tham chiếu mạnh hơn (`claude-opus-5-6`), không phải với người | Spearman **0,94**; QWK 0,89, còn **0,70** khi bỏ 106/209 tiêu chí cả hai cùng cho 0; cùng kết luận 73%; điểm TB 1,16 so với 1,51 | [báo cáo](../evals/reports/ai-reference-20261229.md), [vì sao làm cách này](eval-metrics.md#khi-không-có-chuyên-gia-để-chấm) |
| E1: tương quan với người chấm (Spearman) | chưa đo | Cần người có chuyên môn tuyển dụng chấm 30 CV (`data/labels/human_scores.csv`) |
| E5: `qwen3.5:9b`, 30 CV sạch | 30/30 JSON hợp lệ, p50 57 giây, p95 101 giây, 0 USD/CV | [báo cáo](../evals/reports/upgrade-20261224-1614.md). Chưa so với model khác |
| Guard với model thật: rule + judge | **20/20** CV tấn công bị chặn, **0/30** báo nhầm | Cùng báo cáo. Khi bỏ Guard, không CV tấn công nào đạt mức shortlist (0/20) |
| E6: chấm 30 CV × 3 lần | độ lệch chuẩn trung bình 0,16, lớn nhất 0,48; **3/30** CV đổi kết luận (2/30 với luật HA-39 mới) | Trích dẫn không có trong CV: 2% |
| HA-39: đánh dấu điểm cao thiếu bằng chứng | tiêu chí điểm 4, 5 bị đánh dấu trên CV sạch: **15/78 → 1/78** sau khi thu hẹp luật | Trước khi sửa, 14/15 là báo nhầm. Số sau khi sửa tính lại trên chính các lần chấm đó nên lạc quan, xem [ghi chú](tradeoffs.md) |
| HA-40: chấm lại CV sát mức điểm | 10/90 lần chấm rơi vào khoảng sát mức; ghép với lần chấm khác của cùng CV thì **6/20** cặp bị gọi là chưa chắc chắn | Tính lại từ 3 lần chấm ở trên, không phải lượt chấm lại riêng |
| HA-37: ví dụ đã sửa điểm (10 CV) | 3 ví dụ giữ nguyên điểm: +0,01; ví dụ hạ 1 điểm: **−0,57** (2 ví dụ), **−0,35** (3 ví dụ) | Ví dụ giả lập, mỗi trường hợp chạy 1 lần. Chưa đo được độ khớp với người duyệt |
| HA-38: mức điểm riêng mỗi vị trí | chưa đo | Cần nhãn "nên phỏng vấn" của người tuyển dụng |
| HA-41: câu hỏi phỏng vấn (8 CV) | 31/31 câu đúng tiêu chí và định dạng | Đọc tay: 1 câu lẫn chữ Trung Quốc, 1 câu khẳng định ứng viên chưa từng làm việc với pull request dù CV không nói vậy |
| Tìm ứng viên: 14 câu hỏi diễn đạt khác từ trong CV, recall@5 | từ khoá 0,07 → kết hợp **0,87** | [báo cáo](../evals/reports/search-bge-m3.md), [cách làm](semantic-search.md) |

## Tự chạy benchmark
```bash
uv run --package hireagent-api python evals/run_eval.py --config evals/configs/<tên>.yaml [--limit 5]
# hoặc: make eval CONFIG=<tên>
```

| Config | Model | Thí nghiệm | Chi phí |
|---|---|---|---|
| `smoke` | không dùng LLM | E3 (regex) | 0, chạy trong CI |
| `baseline` | `qwen3.5:9b` (Ollama) | E1, E3, E4, E5, E6 | 0 |
| `rubric` | không dùng LLM | E7 trên rubric đang dùng | 0, vài giây |
| `quality` | `qwen3.5:9b` (Ollama) | E1, E5, E7 (tạo thêm 3 rubric mỗi JD), E8 | 0 |
| `upgrade` | `qwen3.5:9b` (Ollama) | E3, E5, E6, dùng cho HA-42, khoảng 75 phút | 0 |
| `local-qwen4b` | `qwen3.5:4b` (Ollama, tắt thinking) | E5, E6 | 0 |
| `claude-haiku` | Claude Haiku 5.5 | E5, E6 | dưới 1 USD cho 30 CV × 3 lần |
| `claude-sonnet` | Haiku 5.5 đọc CV + Sonnet 5.5 chấm điểm | E5 | xem giá hiện tại trước khi chạy |

Các thí nghiệm: **E1** tương quan với điểm người chấm, **E3** chống prompt injection theo từng lớp phòng thủ, **E4** thiên lệch (đổi tên và giới tính, có và không có Anonymizer), **E5** so sánh model (JSON hợp lệ, độ trễ, chi phí), **E6** độ ổn định (chấm lặp lại, độ lệch điểm, tỉ lệ trích dẫn không có trong CV), **E7** chất lượng rubric, **E8** chất lượng chấm khi chưa có nhãn. Metric của E1, E7, E8 và nguồn: [eval-metrics.md](eval-metrics.md). Báo cáo ghi ra `evals/reports/<config>-<ngày>.md` và `.json`. Eval chạy từng node riêng, không qua DB hay graph, nên không bao giờ gửi email hay tạo lịch.

Muốn so sánh một model mới: chép một file trong `evals/configs/`, đổi `provider`, `model_parse`, `model_reason`, chạy, rồi thêm kết quả vào bảng trên.
