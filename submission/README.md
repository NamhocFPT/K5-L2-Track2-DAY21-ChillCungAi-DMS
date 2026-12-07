# Day 21 · DMS — Bài nộp nhóm ChillCungAi (gói `g01`)

Repo bài nộp: `K5-L2-Track2-DAY21-ChillCungAi-DMS`

## Phiên bản công cụ và guideline

`CVAT 2.81.0 (c2, c1-r2) / 2.82.0 (c1, c3) / 2.84.0 (QC), dms_lab 1.1.0, guideline dms-lab-v1.1, Python 3.10`

Nhãn nháp: MediaPipe Face Landmarker và YOLOv8n, đều chạy local. Mọi nhãn sau đó được người gán sửa trên CVAT.

## Lệnh chạy lại

Chạy từ gốc repo. Cần gói nhóm đã giải nén (`data/manifests/`) và `.env` cục bộ. ZIP đặt trong `exports/{before,after,overlap}`.

```bash
# Export trên máy từng annotator (annotations-only, tắt "Save images"), đã xoá <owner>/<assignee>
python -m dms_lab export --out exports/before
python -m dms_lab export --out exports/after
python -m dms_lab export --replica 2 --out exports/overlap      # c1-r2

# Data engineer: chuẩn hoá + kiểm tra từng lượt
python -m dms_lab normalize --input exports/before --out work/before
python -m dms_lab check     --input work/before    --out reports/before   # 28 flag: 5 error, 23 review
python -m dms_lab normalize --input exports/after  --out work/after
python -m dms_lab check     --input work/after     --out reports/after    # 10 flag: 0 error, 10 review

# Đồng thuận trên phần overlap c1
python -m dms_lab normalize --input exports/overlap --out work/overlap
python -m dms_lab compare --ref work/after --pred work/overlap --intersect --out qc/agreement.json

# Quyết định QC (mẫu số theo tầng trong qc/qc_input_*.yaml) + phiếu QC
python -m dms_lab qc --input qc/qc_input_after.yaml --before qc/qc_input_before.yaml --out qc/qc_summary.json
python -m dms_lab qc --form-template qc/qc_form.csv
```

Kết quả chính: before **Rework (batch)** (events 4/8 = 50 %), after **Release** (state 18/1440 = 1,25 %, landmark 0/600, events 0/4). Chi tiết ở [`report.md`](report.md).

## Phân công và đóng góp

| Thành viên | Vai trò | Đóng góp |
|---|---|---|
| Nguyễn Quốc Thắng (`2A202603158`) | Annotator `c1` (bản chính), `c3` | Gán state/event và 50 điểm landmark cho `c1`, `c3` (gồm ảnh LaPa `c1r`, `c3r`). Đặt lại điểm landmark tổng hợp theo §4.3. Tự chạy `check` (0 error) và ghi lý do giữ 4 cờ review. |
| Đỗ Hoàng Anh (`2A202603187`) | Annotator `c2`, gán độc lập `c1-r2` | Gán `c2` (gồm ảnh LaPa `c2r`) và bản độc lập `c1-r2`. Sửa toàn bộ 5 error và 18 `UNKNOWN_NO_REASON` của `c2` qua 2 vòng (mốc phone 273–295, các event dưới ngưỡng, thêm `review_reason`, visibility sau kính râm), rồi xuất lại ZIP after v2. |
| Nguyễn Quang Thức (`2A202603116`) | Data Engineer / Reviewer / Bonus | Gom và làm sạch ZIP annotations-only. Chạy `normalize`, `check`, `compare --intersect`, `qc`. Review flag, điền phiếu QC, chốt các flag c2 và viết nguyên tắc phân xử; cung cấp manifest gốc. Làm Bonus B (temporal checker và thực nghiệm). |
| Nguyễn Hoài Nam (`2A202603186`) | Report | Chạy lại pipeline trên ZIP cuối của cả nhóm. Dựng lại `review_log.csv` và `qc_input_*.yaml` theo đúng format. Tổng hợp số liệu before/after và đồng thuận, viết `report.md` và rà soát `submission/`. |

## Bonus B — Temporal consistency (Nguyễn Quang Thức)

Chi tiết trong [`bonus/README.md`](bonus/README.md). Checker gồm 3 rule `X_TEMPORAL_*`, có 13 unit test và thí nghiệm seeded 16 ca (precision/recall 1,00/1,00) cộng với chạy trên dữ liệu thật của nhóm.

```bash
python -m dms_lab.student_extensions.run --module submission.bonus.bonus_temporal --input work/after --out reports/bonus_temporal
python -m pytest submission/bonus -q
python submission/bonus/experiment.py
```
