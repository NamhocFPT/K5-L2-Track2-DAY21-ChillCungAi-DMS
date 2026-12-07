# Báo cáo Lab Day 21 · Gán nhãn DMS và QC

**Nhóm:** ChillCungAi · gói `g01` · **Guideline** `dms-lab-v1.1` · **Toolkit** `dms_lab 1.1.0` · **CVAT** 2.81.0 / 2.82.0 / 2.84.0

## 1. Phạm vi, quyền dữ liệu, phân công

- **Mẫu:**
  - 3 clip tổng hợp: `c1` fatigue, `c2` distraction, `c3` occlusion. Mỗi clip 480 frame @30 fps, tổng **1440 frame state**.
  - 12 ảnh landmark: mỗi clip 3 ảnh tổng hợp + 1 ảnh thật LaPa (`c1r` quay nghiêng, `c2r` kính râm, `c3r` biểu cảm mạnh). Tổng **600 điểm**.
  - Overlap: `c1` được gán độc lập lần 2 (`-r2`).
- **Quyền dữ liệu (theo `manifest/clips.csv`):** clip tổng hợp dùng giấy phép `CC0-synthetic`. Ảnh LaPa dùng `LaPa-non-commercial-teaching`, chỉ dùng cho giảng dạy, không phân phối lại. Bài nộp chỉ gồm nhãn dạng text, không có ảnh hay video. ZIP đã xoá `<owner>`/`<assignee>`.
- **Nhãn nháp:** MediaPipe (landmark) và YOLOv8n (điện thoại), đều chạy local. Sau đó người gán sửa lại toàn bộ trên CVAT.
- **Phân công:**
  - Nguyễn Quốc Thắng (`2A202603158`): `c1` bản chính, `c3`.
  - Đỗ Hoàng Anh (`2A202603187`): `c2` và `c1-r2`.
  - Nguyễn Quang Thức (`2A202603116`): Data Engineer/Reviewer và Bonus B.
  - Nguyễn Hoài Nam (`2A202603186`): Report.

## 2. Kết quả trước và sau sửa

Mọi số liệu được chạy lại bằng manifest gốc và ZIP after cuối (c2 bản v2).

| | Tổng flag | error | review |
|---|---:|---:|---:|
| Before | 28 | 5 | 23 |
| After | 10 | 0 | 10 |

So before với after: **resolved 24, remaining 4, new 6.**
- **4 cờ còn lại:** `partial_event` c1 468–479 và 3 `VISIBILITY_MIN` ở `c1r`/`c3`, reviewer đều kết luận là `false_positive`.
- **6 cờ mới:** 4 `VISIBILITY_MIN` ở `c2r` (mắt/lông mày sau kính râm được đổi sang `occluded`) và 2 `REVIEW_FLAG` (chưa tick `can_review`).
- Chỉ `c2`/`c2r` thay đổi, gồm 124 frame và 26 điểm. 4 ZIP của `c1`/`c3` có SHA giống hệt giữa before và after.

**Tỉ lệ lỗi đã xác nhận theo tầng** (`qc/qc_summary.json`, mẫu số tách riêng theo tầng):

| Tầng | Before | After |
|---|---:|---:|
| `A_state_frames` | 124/1440 = 8,61 % | 18/1440 = 1,25 % |
| `A_landmark_points` | 26/600 = 4,33 % | 0/600 = 0 % |
| `B_events` | 4/8 = 50 % | 0/4 = 0 % |

- **Before:** 4 event sai ở c2: `phone` 20–30, 74, 267–295 và `eyes_closed` 334–337. Ngoài ra có `unknown` không lý do, mốc phone sai, và 26 điểm `c2r` sau kính râm bị để `visible`.
- **After:** còn 18 frame c2 (60–69, 118–125) có `review_reason` nhưng chưa tick `can_review`.

## 3. Đồng thuận overlap `c1` và phân xử

So `work/after` với `work/overlap` (`compare --intersect`). Mốc so sánh là người gán khác nên đây là đồng thuận, không phải độ chính xác.
- **`eye`:** agreement 95,6 %, κ = 0,83. **`mouth`/`head`:** 100 %. **`gaze`:** 87,5 % (60 frame A ghi `road`, r2 ghi `unknown`). Frame lệch ít nhất 1 trường: 81/480 = 16,9 %.
- **Event:** F1 = 1,0. Hai event `eyes_closed` 18–33 và 278–293 trùng biên tuyệt đối.
- **Landmark:** 126/150 điểm trong dung sai 5 px, NME = 0,0127.
- **Bất đồng chính:**
  - `half` và `open`: 19 frame.
  - `gaze` khi nhắm mắt: 60 frame.
  - Vị trí landmark: 24 điểm, do r2 giữ điểm nháp MediaPipe.

**Phân xử** (reviewer Nguyễn Quang Thức xác nhận ngày 2026-12-07). Bản after được giữ làm reference, không gán lại:
1. **`head`/`gaze` chỉ gán khi quan sát được.** Khi không chắc thì dùng `unknown`/`other` + `review_reason`, và chỉ dùng giá trị có trong v1.1 (`ambiguous_target`).
2. **Nhắm mắt ngắn khi đầu vẫn `front`:** `gaze` giữ theo frame liền trước (`road`). Áp dụng cho c1 và c2 334–338. Phương án `unknown` của r2 không được chọn.
3. **Mắt `half` và vị trí landmark:** giữ theo A. A đo độ mở mắt bằng pixel từng frame và đặt điểm theo nét vẽ (§4.3).
4. **c2:** chấp nhận `gaze=other` + `ambiguous_target` ở 55–79 và `head=front` ở frame 74.
5. **Event chạm biên clip:** ghi `partial_event`.

## 4. Ca khó và bằng chứng review

- **Ngưỡng thời lượng:**
  - c1 nhắm mắt **16 frame** (18–33, 278–293) → `true`. Ngáp **29 frame** (331–359) → `false`.
  - c3 nhắm mắt **15 frame** (15–29) → `false`. Ngáp **30 frame** (282–311) → `true`.
  - c2 phone 267–295 sửa mốc thành 273–295 (23 frame) → `false`.
- **Che khuất:**
  - c3 khẩu trang (`mouth=occluded`, `yawn=unknown`), tay che mắt (`eye_left=occluded`), kính râm (hai mắt `occluded`, `gaze=unknown`), ảnh mờ (`review_reason=blur`).
  - c1 140–147 chỉ một mắt nhắm → `eye=unknown` + `asymmetric`.
- **Landmark:**
  - c3 tổng hợp: khẩu trang → `outside`/`occluded` + `mask`; tay che → `occluded` + `hand`; kính râm → `outside` + `sunglasses`.
  - LaPa: `c1r` điểm phía xa → `occluded` + `pose` (không `outside`, §4.4); `c2r` mắt và lông mày → `occluded` + `sunglasses`.
- **`qc/review_log.csv`:** 34 flag, gồm 24 `fixed`, 8 `false_positive`, 2 `confirmed`. Ví dụ tiêu biểu:

| Rule | Vị trí | `status` | Quyết định |
|---|---|---|---|
| `EVENT_DURATION` (error) | c2 267–295 | `fixed` | 23 frame < 30 → `phone_event=false` |
| `EVENT_STATE_CONFLICT` (error) | c2 20–30 | `fixed` | `phone_event=true` khi `gaze=road` → `false` |
| `EVENT_DURATION` (review) | c1 468–479 | `false_positive` | Chạm cuối clip → `partial_event` |
| `VISIBILITY_MIN` (review) | c3 f170 `mattrai` | `false_positive` | Tay che → `occluded` + `hand` |
| `REVIEW_FLAG` (review) | c2 60–69, 118–125 | `confirmed` | Có `review_reason`, chưa tick `can_review` |

## 5. Quyết định QC

- **Before: Rework (batch).** Tầng event 50 %, vượt 10 %.
- **After: Release.** Mọi tầng ≤ 5 %, không còn lỗi nghiêm trọng, review đã hoàn tất và đã phân xử.
- Quyết định chỉ áp dụng cho tập mẫu đã kiểm, không phải kết luận cho sản phẩm hay Euro NCAP.

## 6. Hạn chế

1. **Dữ liệu:** video tổng hợp (`synthetic_rgb`/`simulated_gray`) không đại diện cho NIR hay cabin thật. Ảnh LaPa không có nhãn visibility gốc để đối chiếu. Clip 16 s không đủ để tính PERCLOS 60 s.
2. **`check`:** chỉ gắn cờ (`accuracy: not_evaluated`). Lỗi thật vẫn phải do reviewer xác nhận.
3. **Pipeline:**
   - Bản QC đầu dùng c2 trung gian và ghi before 0 lỗi; `review_log` sai format. Cả hai đã được dựng lại và chạy lại trên ZIP cuối.
   - Task ID của các máy CVAT trùng nhau, nên khi review phải mở theo `clip_id` + frame thay vì `review_url`.
4. **Bài học:** ngưỡng 16/30 frame là nguồn lỗi chính. Ranh giới `half`/`open` và quy tắc `gaze` khi nhắm mắt cần ví dụ minh họa trong guideline.
