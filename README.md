# uniformamm-lab

Đấu giá batch uniform-price thanh toán một phần qua AMM, ở quy mô liệt kê
trọn: census mọi profile lệnh nhỏ, oracle thể tích khả thi tối đa V* exact,
và kiểm toán thao túng (IR / WQIC) cho từng người dùng, từng seed. Mọi số
đo exact (`Fraction`), chỉ thư viện chuẩn Python.

Cảm hứng từ abstract của *Uniform-Price Mechanism Design for AMMs with
Optimal Volume Guarantees* (Jing Chen, Zhike Peng, arXiv:2612.39522, nộp
23/12/2026): cơ chế uniform-price ngẫu nhiên dùng consensus + certification,
mất mát thể tích kỳ vọng tối ưu bậc O(√(q̄V*) + q̄), khả thi / IR ex-post /
WQIC yếu cho mọi seed — khẳng định của tác giả, lab này **chỉ đọc
abstract**, không tái lập cơ chế hay chứng minh. Các cơ chế dưới đây tự
định nghĩa tường minh để đo xem từng thành phần (chứng nhận leave-one-out,
lấy mẫu đặt giá, lưới tick, dung sai) mua được gì và phá vỡ gì ở quy mô nhỏ.

## Mô hình

- Pool tích không đổi, dự trữ (Ra tài sản, Rb tiền), giá spot Rb/Ra.
  Lệnh: phía (mua/bán), giá giới hạn, số lượng. Một giá uniform P khớp
  người mua với người bán trực tiếp; phần lệch ròng thanh toán với pool,
  tích dự trữ không được giảm: lệch mua ròng d cần P ≥ Rb/(Ra−d), lệch bán
  ròng d cần P ≤ Rb/(Ra+d).
- Thể tích V = tổng số lượng người dùng được khớp. V* là thể tích khả thi
  tối đa trên mọi giá uniform — tính exact vì cực trị nằm tại giá giới hạn,
  giá spot hoặc điểm gãy pool Rb/(Ra±d). Giá clearing: thể tích tối đa,
  hoà thì gần spot nhất. Phân bổ: tổng mỗi phía tối đa thể tích, chia
  pro-rata trong phía (biến thể ưu tiên giá tốt trước cũng được đo).
- Cơ chế: **naive** (clearing toàn profile); **loo-certified** (chỉ khớp
  người dùng mà việc loại họ không đổi giá clearing); **tol-certified**
  (dung sai |P₋ᵢ−P| ≤ ε); **tick** (giá giới hạn trên lưới bội của δ, có
  hoặc không chứng nhận); **split** (tập con seed A đặt giá từ lệnh của A,
  phần còn lại khớp tại giá đó; biến thể +cert cho thành viên A được chứng
  nhận leave-one-out trong A khớp thêm).
- Kiểm toán: IR (tiện ích khai thật ≥ 0), WQIC theo đúng định nghĩa trong
  abstract — khai sai giá giới hạn ở số lượng cố định không được thắng
  max(khai thật, 0), khai thiếu số lượng với giá thật không được có lợi —
  trên lưới giá khai sai {1/2,1,3/2,2,5/2,3,4} và khai thiếu {0, q/2}.

## Phát hiện chính (benchmark 7 bảng, ~103 giây)

- **Naive đạt V* nhưng thao túng được; ưu tiên giá giảm một nửa thao túng
  giá.** Census 2 mua + 2 bán, giá {1,2,3}, số lượng {1,2}, pool (10,20),
  1.296 profile, V* trung bình 3,224: naive pro-rata vi phạm WQIC-giá ở
  76/5.184 người dùng và WQIC-số lượng ở 148 (lợi thao túng tối đa 1/2);
  phân bổ ưu tiên giá tốt trước giảm vi phạm giá còn 36 và lợi tối đa còn
  0,214, nhưng vi phạm số lượng giữ nguyên 148 — khai thiếu số lượng có lợi
  vì nó dịch giá clearing, không phải vì tranh phần phân bổ. IR và tích
  dự trữ pool: 0 vi phạm ở mọi cơ chế, mọi census.
- **Chứng nhận leave-one-out bằng đẳng thức giá chính xác phá huỷ thể tích
  ở thị trường mỏng — và vẫn thao túng được.** Cùng census: loo-certified
  chỉ khớp 0,762/3,224 (mất 76%) dù 3.500/5.184 người dùng được chứng nhận,
  vì tập được chứng nhận thường lệch một phía nên bị trần lệch pool chặn.
  Vi phạm WQIC còn *tăng*: 584 giá / 320 số lượng, lợi tối đa 2 — khai sai
  để tự biến mình thành "được chứng nhận" là kênh thao túng mới mà chứng
  nhận tự tạo ra.
- **Giá ghim tại điểm gãy pool giết chứng nhận đẳng thức hoàn toàn.** Họ
  whale (một người mua số lượng Q giá trị 3, m người bán chi phí 1, pool
  (100,200)): V* = 16–64 nhưng số người được chứng nhận là **0** ở mọi
  (Q,m) đã đo, vì giá clearing nằm tại điểm gãy Rb/(Ra±d) nên loại bất kỳ
  người bán nào cũng dịch giá một lượng O(1/Ra) — không bao giờ bằng nhau
  chính xác. Họ độ dày thị trường (n người mua giá trị 3, n−1 người bán chi
  phí 1, một người bán biên chi phí 5/2, pool sâu): giá 2,0020, V* = 2n−1,
  đúng 1 người được chứng nhận (người bán biên — người duy nhất không được
  khớp) và thể tích chứng nhận bằng 0 ở mọi n = 2..32. Độ dày không cứu
  được đẳng thức chính xác; consensus phải sống trên giá rời rạc hoặc dung
  sai.
- **Dung sai/lưới tick mua lại thể tích theo đúng độ thô của chúng.** Cùng
  census: tol-certified ε=1/2 khớp 3,101/3,224 (96%) với vi phạm WQIC
  144/200; tick δ=1/2 + chứng nhận khớp 2,019, δ=1/4 còn 1,108, δ=1/10
  sụp về đúng mức đẳng thức chính xác 0,762; tick thô nhất δ=1 khớp 2,605.
  Tick naive δ=1/2 tự nó mất 0,333 thể tích so V* nhưng giảm vi phạm số
  lượng 148→52. Không cấu hình nào trong số này đạt WQIC = 0.
- **Lấy mẫu đặt giá là cơ chế duy nhất đạt WQIC = 0 cho mọi seed — và cái
  giá là loại trừ.** Split (A đặt giá, phần còn lại khớp): 0 vi phạm IR/
  WQIC-giá/WQIC-số lượng trên toàn bộ census × 16 seed, vì giá một người
  được khớp nhận hoàn toàn độc lập với khai báo của họ và thành viên A có
  tiện ích identically 0. Nhưng thể tích kỳ vọng chỉ 0,420/2,222 ở n=4.
  Cho thành viên A được chứng nhận khớp thêm khôi phục lên 0,867 nhưng phá
  WQIC ngay (348/284 vi phạm): chứng nhận là đúng chỗ thao túng quay lại.
- **Mẫu đặt giá nhỏ nhất thắng ở quy mô census.** Census 3+3 số lượng 1
  (729 profile, V* trung bình 3,366): split thuần tốt nhất ở k=1 người đặt
  giá (thể tích kỳ vọng 1,837) và giảm đơn điệu theo k (k=5: 0,014) — chi
  phí loại trừ (n−k)/n áp đảo độ chính xác giá. Split+cert đạt đỉnh ở k=2
  (1,858). Trên họ độ dày, split với k=⌈√(2n)⌉ khôi phục dần theo n:
  0,33/3 ở n=2 lên 14,93/23 (65%) ở n=12, trong khi loo-certified đứng ở 0.
- **Pool sâu hơn không giúp chứng nhận.** Spot cố định 2, Ra từ 2 tới 1000:
  V* trung bình 3,344→3,222, thể tích chứng nhận 0,894→0,762 rồi đứng yên
  từ Ra=10 — khi pool đủ sâu để không chặn lệch, nút thắt chuyển hẳn sang
  chính điều kiện chứng nhận.

## Chạy

```bash
python3 -m unittest discover -s tests   # 8 test
python3 -m benchmarks.bench             # 7 bảng, ~103 giây
```

## English summary

Exact small-market census of uniform-price batch auctions clearing against
a constant-product AMM, inspired by the abstract of Chen & Peng
(arXiv:2612.39522; abstract only — their mechanism and proofs are not
reproduced). The naive max-volume clearing is manipulable (76/5184 price
and 148/5184 quantity WQIC violations; price-priority allocation halves
the former). Exact-equality leave-one-out certification destroys volume
in thin markets (0.762 of V*=3.224) and *creates* a manipulation channel
(584/320 violations); when the clearing price is pinned at a pool
breakpoint it certifies literally nobody, at any market thickness.
Tolerance/tick coarsening buys volume back in proportion to its coarseness
(ε=1/2: 96% of V*) but never reaches zero violations. Sample-split pricing
is the only mechanism with exactly zero IR/WQIC violations for every seed,
paid for by exclusion; letting certified sample members trade restores
volume and immediately restores manipulation.

## Giấy phép

MIT.
