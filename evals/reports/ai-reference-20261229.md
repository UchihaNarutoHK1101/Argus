# `qwen3.5:9b` so với AI tham chiếu, 2026-12-29

Tính lại từ `quality-20261229-0124.json`, không chạy lại model: `run_eval.py --agreement evals/reports/quality-20261229-0124.json`.

## E1 Độ khớp với người chấm

Chưa đo: mới có 2 CV có điểm, cần từ 10.

## Độ khớp với AI tham chiếu mạnh hơn

Nhãn do `claude-opus-5-6` chấm ngày 2026-12-28, **không phải điểm của người**. Hai AI có thể sai giống nhau, nên số này không thay được E1.

| Metric | Tất cả CV | CV mà AI tham chiếu chưa từng thấy điểm cũ |
|---|---|---|
| Số CV / số tiêu chí | 30 / 209 | 19 / 131 |
| Spearman của tổng điểm (95%) | 0.941 (0.829 đến 0.984) | 0.942 (0.765 đến 0.998) |
| QWK từng tiêu chí | 0.894 | 0.915 |
| Trùng điểm / lệch không quá 1 | 68% / 93% | 76% / 95% |
| Bỏ tiêu chí cả hai cùng 0: còn lại | 103 | 55 |
| Như trên, QWK | 0.698 | 0.733 |
| Như trên, trùng điểm / lệch không quá 1 | 36% / 86% | 42% / 87% |
| Tiêu chí model chấm thấp hơn / cao hơn | 55 / 11 | 27 / 5 |
| Điểm trung bình: tham chiếu / model | 1.509 / 1.162 | 1.332 / 1.042 |
| SMD | -0.266 | -0.213 |
| MAE của tổng điểm | 0.402 | 0.375 |
| Cùng kết luận | 73% | 79% |

Kết luận (tham chiếu / model): reject / reject: 18, reject / review: 2, review / reject: 3, review / review: 2, shortlist / review: 3, shortlist / shortlist: 2.

Tiêu chí lệch từ 2 điểm:

| CV | Tiêu chí | Tham chiếu | Model |
|---|---|---|---|
| cv-be-01 | Nắm vững Python và Async/await | 3 | 1 |
| cv-be-05 | Nắm vững Python và Async/await | 3 | 1 |
| cv-be-06 | Kỹ năng Cơ sở dữ liệu Quan hệ (SQL) | 3 | 1 |
| cv-da-01 | Kinh nghiệm liên quan đến Dữ liệu | 0 | 2 |
| cv-da-04 | Excel nâng cao & Thống kê | 3 | 1 |
| cv-fe-01 | Viết test và Tối ưu hiệu năng | 2 | 0 |
| cv-fe-01 | Kỹ năng Tiếng Anh giao tiếp | 2 | 0 |
| cv-fe-02 | Sử dụng thư viện UI/Styling | 1 | 3 |
| cv-fe-02 | Kỹ năng Tiếng Anh giao tiếp | 4 | 2 |
| cv-fe-03 | Kỹ năng Tiếng Anh giao tiếp | 3 | 1 |
| cv-ops-01 | Kinh nghiệm làm việc phù hợp | 2 | 0 |
| cv-ops-01 | Viết script và kiến thức mạng | 2 | 0 |
| cv-ops-02 | Kinh nghiệm làm việc phù hợp | 2 | 0 |
| cv-ops-03 | Infrastructure as Code (IaC) | 2 | 0 |

