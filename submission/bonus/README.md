# Bonus B — Temporal consistency (công cụ + thực nghiệm)

Checker **chỉ đọc**, viết theo `dms_lab/student_extensions/protocol.py`. Nó đọc `states.csv` đã normalize và đưa ra các flag `review` (đề nghị người xem lại), không tự sửa nhãn. Checker **bổ sung** cho `dms_lab check` chứ không lặp lại luật có sẵn: `EVENT_DURATION`, `EVENT_STATE_CONFLICT` và `EVENT_UNKNOWN` đã bắt event ngắn, event lệch evidence và event bị bỏ sót.

| Rule | Phát hiện | Lý do cần |
|---|---|---|
| `X_TEMPORAL_NEAR_THRESHOLD` | Đoạn evidence (`eye=closed`, `mouth=yawn`, `gaze=phone`) dài trong khoảng ±1 frame quanh ngưỡng: 15/16/17 frame với eyes_closed, 29/30/31 frame với yawn/phone | Lệch biên 1 frame (quy tắc `end+1`) là đổi kết luận event, nên phải xem lại đúng frame đầu và cuối |
| `X_TEMPORAL_BROKEN_EVENT` | Hai đoạn evidence cách nhau 1–2 frame. Gộp lại thì đạt ngưỡng, nhưng từng đoạn riêng thì không | Event có thể bị một frame `open`/`unknown` (do mờ hoặc keyframe nhầm) cắt đôi. Toolkit không bao giờ nối event qua frame ngắt |
| `X_TEMPORAL_STATE_ISLAND` | Giá trị `gaze`/`head`/`mouth` chỉ kéo dài 1–2 frame, kẹp giữa hai đoạn cùng một giá trị khác | Dấu hiệu keyframe đặt nhầm trong track mode. Island `unknown`/`occluded` đã có `review_reason` thì bỏ qua |

Ngưỡng được tính từ `config/taxonomy.v1.1.yaml` (`gt_half_s`, `ge_1s`) và fps trong config, không cố định theo 30 fps. Checker **không** xét island của `eye`, vì chớp mắt 1–3 frame là hành vi thật.

## Chạy lại

```bash
# chạy từ gốc repo, sau khi đã có work/before, work/after và qc/review_log.csv
python -m dms_lab.student_extensions.run --module submission.bonus.bonus_temporal --input work/after --out reports/bonus_temporal
python -m pytest submission/bonus -q                      # 13 test: mỗi rule có ca lỗi và ca hợp lệ
python submission/bonus/experiment.py                     # ghi results/seeded_cases.csv, real_flags.csv, metrics.json
```

## Tài liệu kỹ thuật đã đọc

- **CVAT — Track mode** (https://docs.cvat.ai/docs/annotation/manual-annotation/modes/track-mode-basics/). Track chỉ lưu giá trị ở keyframe và các frame ở giữa kế thừa theo keyframe. Vì vậy một keyframe đặt nhầm sẽ tạo ra đoạn giá trị ngắn bất thường. Đây là cơ sở cho rule `STATE_ISLAND` và `BROKEN_EVENT`.
- **Soukupová & Čech 2016, *Real-Time Eye Blink Detection using Facial Landmarks*.** Bài báo phát hiện chớp mắt theo cửa sổ nhiều frame, vì một lần chớp chỉ kéo dài vài frame. Đây là lý do checker không coi đoạn `eye=closed` ngắn là island lỗi.
- **Guideline lab v1.1 §4.2** (`STUDENT_LAB.md`): ngưỡng eyes_closed > 0,5 s (≥ 16 frame), yawn/phone ≥ 1 s (≥ 30 frame), quy tắc `end+1` và `partial_event`.

## Thực nghiệm

### A. Seeded: 16 ca chèn vào clip thật

Mỗi ca được chèn vào một đoạn "yên tĩnh" của `g01-c1` (bắt đầu từ frame 365), trên bản sao trong bộ nhớ. Thuộc tính event được gán lại đúng chính sách v1.1 (`expected_event_attr` của toolkit). Chỉ tính các flag **mới** chồng lên đoạn đã chèn. Ground truth đặt trước theo use case: ca "lỗi" là ca *cần đưa ra review*, ca "hợp lệ" là ca không được báo.

| | Kết quả |
|---|---:|
| Ca lỗi / hợp lệ | 8 / 8 |
| TP / FN | 8 / 0 (đúng rule kỳ vọng ở cả 8 ca) |
| FP / TN | 0 / 8 |
| Precision / Recall | **1,00 / 1,00** |
| `dms_lab check` gốc bắt được ca lỗi | **1/8** (chỉ I05, qua `UNKNOWN_NO_REASON`) |

Chi tiết ở `results/seeded_cases.csv`. Các ca hợp lệ gồm chớp mắt 3 frame, nhắm mắt 25 frame, phone 45 frame, hai lần ngáp cách nhau 8 frame, quay đầu 4 frame, `gaze=unknown` có `blur`, `eye=half` 2 frame và `talk` 10 frame.

### B. Dữ liệu thật của nhóm (đối chiếu `qc/review_log.csv`)

| Lượt | Flag | NEAR_THRESHOLD | BROKEN | ISLAND | Trùng lỗi đã xác nhận / chưa chốt |
|---|---:|---:|---:|---:|---:|
| before | 7 | 6 | 0 | 1 | 2 |
| after | 5 | 5 | 0 | 0 | 0 |

- **Bắt đúng lỗi thật:** ở before, c2 `gaze=phone` 267–295 dài 29 frame nhưng ghi `phone_event=true`. Lỗi này sau đó được sửa mốc thành 273–295. Ở c2 frame 74, `head=unknown` không có lý do; bản after v2 đã sửa thành `head=front`, nên flag này hết ở after.
- **Flag trúng các ca sát ngưỡng mà annotator đã ghi lý do quyết định** (5 flag, coi là FP nếu dùng checker như máy dò lỗi):
  - c1 nhắm mắt 18–33 và 278–293: đúng 16 frame.
  - c1 ngáp 331–359: 29 frame, ghi `false`.
  - c3 ngáp 282–311: 30 frame.
  - c3 nhắm mắt 15–29: 15 frame, ghi `false`.

  Annotator đã ghi rõ quyết định cho từng ca này, và bản `c1-r2` độc lập cũng trùng biên tuyệt đối ở hai đoạn 16 frame.
- **Precision như máy dò lỗi:** 2/7 = 29 % ở before. **Như hàng đợi review:** 7/7 flag đều đúng là ca cần xem biên.

## Phân tích FP / FN

- **FP:** cao ở `NEAR_THRESHOLD` khi dùng như máy dò lỗi, vì clip được dựng có chủ đích với nhiều event sát ngưỡng. Rule này nên dùng để **xếp ưu tiên review** (6 vị trí thay vì 1440 frame), không dùng để kết luận lỗi.
- **FN (theo thiết kế):**
  - Event chạm biên clip (`partial_event`) bị bỏ qua.
  - Island dài ≥ 3 frame và khoảng ngắt ≥ 3 frame không được báo.
  - Drift chậm (ví dụ `head` dịch dần) và island của `eye` không được kiểm.
  - Các lỗi đã có luật gốc (event dưới ngưỡng không sát ngưỡng, event lệch evidence) để cho `dms_lab check`.
- **BROKEN_EVENT không bắt được ca thật nào** trong dữ liệu nhóm. Rule này mới chỉ được chứng minh trên ca seeded.

## Giới hạn

Thực nghiệm chỉ gồm 16 ca seeded trên 1 clip và 3 clip thật của nhóm, không phải tập độc lập. Kết quả không chứng minh độ chính xác của sản phẩm. Không đo thời gian review, nên không báo con số tiết kiệm thời gian.
