# Reflection - Nguyễn Việt Phong

Mã HV: 2A202601975

## Vai trò

Prompt, Guardrail.

## Phần mình làm

1. **Ba prompt** trong `codebase/src/prompts/`:
   - `01_classify_intent.md` — phân loại `find_resource / summarize_thread / logistics / unclear / out_of_scope` và viết lại truy vấn (sửa lỗi gõ, mở rộng viết tắt).
   - `02_decide.md` — **quyết định trung tâm** `answer / clarify / abstain` của lát cắt.
   - `03_generate_answer.md` — soạn câu trả lời ≤80 từ, mỗi ý trọng yếu gắn `[Dxxx]`.
   Mình cố ý tách 3 bước thay vì viết một prompt to: khi eval fail thì biết ngay là model **chọn sai hành động** hay **viết sai nội dung**, thay vì chỉ biết "kết quả sai".
2. **Tầng guardrail** `codebase/src/guardrails.py` — 11 luật GR-01…GR-11, kèm self-test chạy được không cần API (`python codebase/src/guardrails.py`, 21 pass / 0 fail ngày 30/07). Nguyên tắc mình đặt cho cả tầng này: guardrail **chỉ được làm quyết định thận trọng hơn**, không bao giờ nới lỏng — không có đường nào biến `abstain` thành `answer`.
3. **§5 và §6 của `spec.md`** — cụ thể hoá 4 lớp chỗ khó cho đúng sản phẩm này (không chép taxonomy), 13 kịch bản rủi ro có hành vi mong muốn, và 4 đường đi trải nghiệm kèm chỗ thể hiện trong code.
4. **13 case guardrail P001–P013** thêm vào `eval/golden_set.csv` để Quang Anh chạy eval chính thức, mỗi case ghi rõ luật GR nào đang bị test.
5. **Smoke test prompt** `codebase/src/prompts/prompt_smoke_test.py` — chạy thật trên Gemini với fixture nguồn cố tình có ca khó (official vs community mâu thuẫn, hai official chọi nhau, một chủ đề nằm ở 3 kênh). Kết quả 6/6 đúng kỳ vọng, log nguyên văn ở `smoke_run_2026-07-30.md`.
6. **3 câu hỏi user test** về độ tin cậy trong `validation/user_test_questions.md`.

## AI đã hỗ trợ mình thế nào

Mình dùng Claude Code để dựng khung prompt và tầng guardrail nhanh, nhưng phần quyết định là của mình: chọn tách 3 prompt, chọn nguyên tắc "guardrail chỉ siết không nới", chọn ngưỡng và chọn cái gì phải chặn bằng code thay vì tin vào model.

Chỗ mình thấy rõ nhất giới hạn của việc để AI tự viết: bản prompt đầu tiên do AI đề xuất gộp luôn "quyết định + soạn câu trả lời" vào một lời gọi cho gọn. Chạy được, nhưng khi ra kết quả sai thì không truy được nguyên nhân. Mình tách lại làm 3, chấp nhận tốn thêm một lời gọi.

Điều mình phải tự kiểm lại bằng tay: mọi ngưỡng số (sàn bằng chứng 0.62, 80 từ, 7 từ cho câu ngắn) đều phải nhìn dữ liệu thật rồi mới chốt, không lấy số AI gợi ý.

## Một case fail của nhóm và mình học được gì

**Case fail 1 — abstain im lặng.** Chạy smoke test ca "lịch thi cuối khoá ngày nào": prompt 02 quyết định `abstain` đúng, nhưng chỉ trả về `abstain_reason: "no_source"` mà không có câu nào nói với người dùng. Trên màn hình, học viên nhận được **một khoảng trống**. Về mặt eval thì case này "pass" decision accuracy — nhưng với người dùng thật thì nó tệ hơn cả một câu trả lời sai, vì không biết chuyện gì đang xảy ra.
Mình sửa hai chỗ: thêm trường `abstain_message` vào prompt 02, **và** thêm luật GR-11 điền thông điệp mặc định khi model quên. Bài học: một quyết định đúng vẫn có thể là một trải nghiệm hỏng; guardrail phải bảo vệ cả phần "nói gì với người dùng", không chỉ phần "quyết định thế nào".

**Case fail 2 — luật quá tay.** Luật GR-07 (cảnh báo có bản cập nhật mới hơn) bản đầu mình viết điều kiện quá lỏng: chỉ cần một post official mới hơn **trùng tag** là gắn cảnh báo. Kết quả: câu hỏi về hướng dẫn viết spec bị gắn thêm cảnh báo "có bản cập nhật mới hơn" trỏ vào post template — hai post không hề mâu thuẫn. Cảnh báo sai còn hại hơn không cảnh báo, vì nó dạy người dùng bỏ qua mọi cảnh báo sau đó. Mình siết lại: post mới phải **tự nhận là bản cập nhật** (khớp "cập nhật/đổi giờ/thay thế/đính chính") **và** trùng tag **và** mới hơn thật. Bài học: guardrail cũng là một nguồn lỗi, nên nó cũng phải có test — đó là lý do mình viết self-test 21 ca thay vì tin là "code đơn giản thì chắc đúng".

## Nếu làm tiếp, mình sẽ sửa gì trước

1. **Sàn bằng chứng 0.62 hiện là số cứng** — đo trên snapshot nhỏ. Nếu snapshot lớn lên, ngưỡng tuyệt đối sẽ hỏng. Mình sẽ đổi sang tiêu chí tương đối (khoảng cách giữa top-1 và phân bố còn lại) và đo lại bằng golden set.
2. **GR-03 hiện chặn theo hạng của cả post** — nên câu trả lời đúng nằm trong comment của staff bên trong thread `hoi-dap` cũng bị abstain. An toàn nhưng hơi phí. Mình sẽ cho phép nâng hạng ở mức comment (`author_role: staff`) và bổ sung case eval cho đúng chỗ đó trước khi mở.
3. **Chưa đo được false-refusal rate**: hiện eval đếm quyết định đúng/sai, chưa tách riêng "từ chối oan" — mà đây mới là chỉ số nói lên guardrail có siết quá tay không.
