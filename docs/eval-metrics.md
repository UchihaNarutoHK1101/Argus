# Metric cho bước tạo rubric và chấm CV

Tìm hiểu ngày 28/12/2026. Phần lớn nguồn là bài báo arXiv, đọc qua bản tóm tắt tự động của trang chứ chưa đọc kỹ từng bài. Kết quả đo của Argus ở [benchmark.md](benchmark.md).

## Nơi khác đo bằng gì

| Nguồn | Đo cái gì | Metric |
|---|---|---|
| [AI Hiring with LLMs](https://arxiv.org/html/2504.02870v2) (nhiều agent + RAG) | Điểm AI so với HR chấm, 105 CV | Pearson, Spearman, MAE |
| [LLM Agents in Recruitment](https://arxiv.org/pdf/2401.08315) | Điểm AI so với người chấm, 50 CV | Spearman, Kendall, tỉ lệ lệch không quá 5/100 điểm |
| [AutoScreen-FW](https://arxiv.org/pdf/2603.18390) | Phân loại CV cao / thấp, nhãn do GPT tạo | Accuracy |
| [Đánh giá ứng viên bằng rubric và xếp hạng](https://arxiv.org/pdf/2603.26710) | Mức theo từng tiêu chí, thứ hạng | Tỉ lệ lệch không quá 1 mức, nDCG@K |
| [Expected-value scoring](https://arxiv.org/pdf/2609.18188) | Thứ hạng ứng viên | Spearman, nDCG, tỉ lệ cặp đúng thứ tự, MAE |
| [Validating the Decision Basis](https://arxiv.org/pdf/2612.17139) | Thêm hoặc bớt đúng một năng lực thì điểm có đổi đúng hướng không | Tỉ lệ đứng yên, ngược hướng |
| [Can AI Judge You?](https://arxiv.org/pdf/2611.20140) | Độ nhạy với năng lực, tên, tấn công | Tỉ lệ phát hiện thay đổi, balanced accuracy |
| [Autorubric](https://arxiv.org/html/2603.00077) | Chấm theo rubric nói chung | Kappa, QWK, trùng mức, lệch 1 mức |
| [ETS RM-23-01](https://www.ets.org/Media/Research/pdf/RM-23-01.pdf), dẫn Williamson và cộng sự 2012 | Chấm bài tự động | QWK hoặc tương quan ≥ 0,7; SMD < 0,15 |
| [RubricRAG](https://arxiv.org/html/2603.20882) | Rubric AI tạo so với rubric mẫu | Tỉ lệ bỏ sót, tỉ lệ bịa, tỉ lệ trùng lặp |
| [FinAutoRubric](https://arxiv.org/pdf/2609.35744) | Như trên | Độ phủ tiêu chí của chuyên gia, Kendall, MAE |
| [Rubric quality (RIFT)](https://arxiv.org/html/2604.01375) | Bản thân rubric | Phần trọng số dành cho tiêu chí cốt lõi, trọng số có khớp mức quan trọng không |

Trên GitHub, [Shortlist](https://github.com/aggamsingh/Shortlist) tự giới thiệu là đo bằng nDCG, recall@k và MRR trên dữ liệu có nhãn. Lúc tìm hiểu chưa mở được README của dự án này và ba dự án tương tự, nên chỉ biết đến dòng giới thiệu.

## Argus dùng metric nào

**E7, rubric** (`data/jds/requirements/` là danh sách yêu cầu chuẩn của 5 JD)
- **Độ phủ**, tính riêng cho yêu cầu bắt buộc: bao nhiêu yêu cầu trong JD có tiêu chí tương ứng.
- **Tiêu chí bịa**: tiêu chí không khớp yêu cầu nào và không nhắc kỹ năng nào có trong JD. Kèm danh sách từ JD không nhắc.
- **Đúng cờ bắt buộc**: cờ này quyết định CV có bị loại hay không, nên sai là nghiêm trọng.
- **Trọng số cho phần bắt buộc**: phần tổng điểm thuộc về các tiêu chí có yêu cầu bắt buộc.

Không đo trùng lặp: bằng regex thì hai tiêu chí cùng nhắc "Python" đã bị tính là trùng.

**E8, chấm điểm khi chưa có nhãn**
- **Thêm hoặc bớt một năng lực** trong 10 phép thử (`data/cvs/counterfactuals.yaml`): điểm của đúng tiêu chí đó phải tăng hoặc giảm, tiêu chí khác nên đứng yên.
- **Bỏ sót kỹ năng**: tiêu chí bị 0 điểm dù CV có nhắc một kỹ năng của tiêu chí. Thang điểm quy định chỉ nhắc tên đã là 1 điểm. Đây là lỗi của CV Karan Mehta ngày 28/12. Mỗi ca cần người đọc lại, ví dụ "GitHub" trong CV chưa chắc là dự án công khai.
- **Thứ tự CV** theo mức phù hợp dự kiến: tỉ lệ cặp đúng thứ tự và nDCG@3.

**E1, so với người chấm** (cần từ 10 CV có điểm)
- **Spearman** (thứ tự) kèm khoảng tin cậy 95%, vì 30 CV là ít.
- **QWK** (mức điểm) và **SMD** (AI chấm chặt hay lỏng hơn người). Spearman có thể cao dù AI chấm mọi CV thấp đi 2 điểm, nên phải xem cả ba.
- **MAE**, tỉ lệ trùng mức và lệch không quá 1 mức.
- Với quyết định mời phỏng vấn: kappa, precision, recall và số CV người muốn mời mà AI loại.

## Khi không có chuyên gia để chấm

Dự án không có người tuyển dụng nào chấm giúp 30 CV. Thay vì bỏ trống hay gọi điểm của AI là điểm của người, câu hỏi "AI chấm có đúng không" được tách thành những phần đo được:

| Câu hỏi | Cách đo | Cần người chấm? | Yếu ở đâu |
|---|---|---|---|
| Điểm có phản ứng đúng với năng lực trong CV không? | E8: thêm hoặc bớt một năng lực, đáp án biết trước | Không | Mới có 10 phép thử |
| Có bỏ sót điều CV đã ghi không? | E8: tiêu chí 0 điểm dù CV nhắc kỹ năng | Không | Cần đọc lại từng ca |
| Chấm lại có ra như cũ không? | E6: chấm 3 lần | Không | Ổn định chưa chắc là đúng |
| Model nhỏ chạy tại máy có kém model mạnh hơn nhiều không? | **Độ khớp với AI tham chiếu mạnh hơn** | Không | Hai AI có thể sai giống nhau |
| Có giống người tuyển dụng không? | E1 | **Có** | **Chưa đo** |

Nhãn tham chiếu (`data/labels/ai_reference.yaml`):
- Do `claude-opus-5-6` đọc từng CV và chấm theo đúng rubric và thang 0 đến 5 của Matcher. Mỗi điểm trên 0 có một trích dẫn, test kiểm tra trích dẫn có thật trong CV.
- Được commit trước khi đọc kết quả của lần chạy `qwen3.5:9b` đem ra so, nên không sửa theo kết quả đó.
- **Không hoàn toàn độc lập:** Claude từng thấy mức phù hợp dự kiến của các CV và điểm Qwen cũ của 11 CV. Báo cáo tính riêng 19 CV còn lại.
- Để ở file riêng, có cột riêng trong báo cáo, và không bao giờ gọi là điểm của người.

## Kỹ thuật ở bước chấm CV

| Kỹ thuật | Nguồn và kết quả | Argus |
|---|---|---|
| Chấm từng tiêu chí, có lý do | [2504.02870](https://arxiv.org/html/2504.02870v2), [2611.20140](https://arxiv.org/pdf/2611.20140) khuyên dùng để người kiểm tra được | Đã có, thêm bước kiểm tra trích dẫn có thật trong CV |
| Ví dụ mẫu chọn theo độ giống | [2603.18390](https://arxiv.org/pdf/2603.18390): accuracy tăng 1,3 đến 6,8 điểm phần trăm với Qwen3-8B | Đã có (HA-37), chờ lần sửa điểm thật |
| Mức qua riêng cho từng vị trí và model | [2611.20140](https://arxiv.org/pdf/2611.20140): mức tốt nhất đổi từ 53 đến 73/100 tuỳ model | Đã có (HA-38), chờ nhãn |
| Chấm nhiều lần rồi gộp | [Autorubric](https://arxiv.org/html/2603.00077): cùng một model thì có model tăng, có model giảm | Chỉ chấm lại CV sát mức qua (HA-40), hợp lý |
| Tách CV thành từng mục trước khi chấm | [2504.02870](https://arxiv.org/html/2504.02870v2): Pearson 0,80 lên 0,84 nhưng Spearman 0,79 xuống 0,74 | Có Parser nhưng chấm trên toàn văn. Chưa có lý do để đổi |
| **Mỗi tiêu chí một lần gọi** | [Autorubric](https://arxiv.org/html/2603.00077): để tiêu chí này không ảnh hưởng tiêu chí khác, không có số đo riêng | **Chưa có**, Argus chấm mọi tiêu chí trong một lần gọi. Chậm hơn vì gọi 4 đến 8 lần |
| **Câu hỏi có / không cho từng ý nhỏ** | [CheckEval](https://arxiv.org/html/2403.18771v2): tương quan với người tăng 0,10. [Ask, Then Grade](https://neurips.cc/virtual/2026/161241): thang 5 mức lại tốt hơn khi chấm chất lượng tổng thể | **Chưa có.** Hợp để kiểm tra "CV có nhắc Django không", không hợp để thay thang 0 đến 5 |
| Lấy điểm từ xác suất của token | [2609.18188](https://arxiv.org/pdf/2609.18188): hết dao động do sinh ngẫu nhiên, nhưng model đã được fine-tune | Chưa có, phải đổi cách gọi model |
| So sánh từng nhóm ứng viên với nhau | [2603.26710](https://arxiv.org/pdf/2603.26710): nDCG 0,51 đến 0,57 | Chưa có. Chỉ đáng làm khi mỗi vị trí có nhiều CV |

## Kết quả ngày 29/12 và việc nên thử
Chưa đổi gì ở bước chấm. Báo cáo: [quality](../evals/reports/quality-20261229-0124.md), [so với AI tham chiếu](../evals/reports/ai-reference-20261229.md).

**Bỏ sót hẳn kỹ năng là hiếm.** 7/65 tiêu chí bị đánh dấu, đọc lại từng ca:
- Sót thật: cv-fe-01 có ghi Git trong phần kỹ năng.
- Còn tranh cãi: cv-fe-04 đang học TypeScript, chưa dùng Next.js.
- Báo nhầm: GitHub không phải CI/CD (cv-be-01, cv-be-05), Python không phải REST API (cv-be-04), CSS không phải thư viện UI, và CV ghi rõ chưa dùng TypeScript (cv-fe-01).

**Vấn đề lớn hơn là chấm thấp tay.** `qwen3.5:9b` thấp hơn AI tham chiếu ở 55 tiêu chí, cao hơn ở 11. Rõ nhất là kỹ năng đã dùng khi đi làm nhưng CV mô tả ngắn: Python của cv-be-01 và cv-be-05 được 1 điểm (chỉ nhắc tên) thay vì 3. Đây là so với một AI khác, chưa chắc AI tham chiếu đúng.

Thử theo thứ tự này, mỗi lần đổi một thứ rồi chạy lại `quality`:
1. **Làm rõ mức 1 và mức 3 trong prompt của Matcher**, kèm ví dụ kỹ năng dùng trong công việc thật.
2. **Mỗi tiêu chí một lần gọi**, nếu cách 1 chưa đủ.
3. **Tạo lại rubric.** Rubric mới phủ 95 đến 100% yêu cầu bắt buộc, bộ đang dùng 84%. Mỗi lần tạo ra kết quả khác nhau nên cần soát lại cờ bắt buộc.

Ý định ban đầu là hỏi lại các tiêu chí bị 0 điểm, nhưng số đo cho thấy cách đó chỉ sửa được 1 đến 2 trong 65 tiêu chí.
