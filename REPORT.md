# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Trần Đức Trung · **MSSV:** 2A202603938 · **Provider / model:** `LLM_PROVIDER=openai` (Ckey), `MODEL_STRONG=deepseek-v4.1-flash`, `MODEL_FAST=deepseek-v4.1-flash`.

## 0. Đọc repo (mục 0.1)

1. Năm hệ có ngữ cảnh dùng cùng `flat_rag.generate()`, model và 25 câu hỏi; chỉ cách cung cấp tri thức khác nhau. `closed_book` là baseline không có context. Judge dùng cùng rubric, chi phí judge không tính vào chi phí trả lời. `llm.imap()` cộng usage của worker vào thread gọi qua `_merge()`.
2. Mỗi trang `data/raw/` có `url`, `title`, `section`, `prev`, `next`, `links`, `symbols` và Markdown. `prev/next` phục vụ crawl/điều hướng; `next` còn tạo cạnh `NEXT` và được `follow_links` đọc. `links` tạo `LINKS_TO` và hỗ trợ `follow_links`; `symbols` tạo node Symbol cùng cạnh `MENTIONS`.
3. Bộ đề gồm `single_hop`, `multi_hop`, `cross_component`, `aggregation`, `conflict`, `unanswerable`. Giả thuyết từ cấu trúc đề: flat dễ bỏ sót nguồn đối lập ở `conflict`; q11 ở mục 7 xác nhận điều này. Giả thuyết được ghi sau khi đọc repo, không phải dự đoán đã lưu trước benchmark.

## 1. Khám phá corpus

| Section | Số trang |
|---|---:|
| timeline-js | 24 |
| timeline-react | 21 |
| examples | 13 |
| features | 12 |
| installing | 10 |
| basics | 8 |
| best-practices | 7 |
| integrations | 6 |
| about | 5 |
| graph-nexus | 3 |
| site | 1 |
| **Tổng** | **110** |

Trang dài nhất: `graph-nexus-timeline-js-api` (41.246 ký tự Markdown); ngắn nhất: `examples-teammessages` (105 ký tự). Top symbol theo số trang: `Chart.load` 12, `Chart.layout` 10, `Chart.foreground` 8. Có 16 cặp gần trùng khác section theo Jaccard shingle 5 từ (ngưỡng 0,5); hai cặp JS/React về `handling-time` và `time-zones` đạt 0,978 và 0,967. Bản gần trùng có thể chiếm nhiều vị trí top-k; trang API dài và symbol lặp ở nhiều trang khiến chunk khớp từ khóa chưa chắc đủ chứng cứ. Hai trang PDF Export và Security còn phát biểu trái nhau về PDFKit.

## 2. Chunking, BM25, flat RAG

BM25 thuần, top-6 chunk: `fixed` tạo 499 chunk, `heading` tạo 809. Mỗi ô là số trang gold được tìm thấy / tổng gold; câu unanswerable không tính recall.

| Câu hỏi | Gold page | `fixed` top-6 có gold? | `heading` top-6 có gold? |
|---|---|---:|---:|
| q01 | WebGL | 1/1 | 1/1 |
| q04 | Combos; Layout Basics | 2/2 | 2/2 |
| q09 | Map Mode; Combos | 1/2 | 1/2 |
| q11 | PDF Export; Security; Third-party Libraries | 2/3 | 3/3 |
| q18 | Deprecation Process; Upgrading | 1/2 | 1/2 |
| q23 | Performance; Combos; Layout Basics | 3/3 | 3/3 |

Trên 23 câu có gold, hai cách đều tìm được ít nhất một trang ở 23/23 câu; `fixed` tìm đủ gold ở 19/23, `heading` ở 20/23. Recall trung bình tương ứng 0,920 và 0,935. Với q11, `heading` đưa PDF Export vào hạng 6 còn `fixed` bỏ lỡ. Breadcrumb gắn tên trang/heading cha vào chunk; `tokenize()` tách `setMapMode` thành `setmapmode`, `set`, `map`, `mode`, giúp BM25 khớp cả tên API lẫn từ thường.

## 3. Agentic loop

Ba trace CP3 dùng OpenRouter (`openai/gpt-5.4-mini` cho judge, `openai/gpt-5.4` cho answer); câu `follow_links` là câu tự tạo. Số bước là số lần gọi judge.

| Câu | Số bước | Chuỗi hành động | Dừng vì |
|---|---:|---|---|
| q01 WebGL | 1 | `answer` | Đủ ngữ cảnh ban đầu |
| Trang nào được liên kết từ Security? | 2 | `follow_links(graph-nexus-about-security)` → `answer` | Đã đọc danh sách liên kết |
| q24 giá license | 2 | `search(commercial Nexus license cost per developer seat)` → `search(commercial Nexus license price per developer seat)` | Tìm tiếp không thêm chứng cứ; từ chối trả lời |

Ba trace dùng **8 lời gọi LLM**, **5.207/325 token vào/ra** ở agentic, so với **3 lời gọi**, **2.010/109 token** ở flat; tăng 5 lời gọi judge và ước tính $0,002846. Đây là trace OpenRouter riêng, không so chi phí trực tiếp với benchmark Ckey. Ở q11, judge dừng sớm sau evidence chỉ nghiêng về PDFKit; `sufficient=True` không bảo đảm đã thấy trang mâu thuẫn.

## 4. Compiled wiki

- Dòng trong `data/wiki/export.md` (trích nguyên văn):

  > - CONFLICT: "PDF export has no dependencies because the PDF writer is built into Nexus" [graph-nexus-features-pdf-export] vs "PDF export uses PDFKit and can also use SVG-to-PDFKit" [graph-nexus-integrations-third-party-libraries].

  Trang gốc PDF Export ghi **Dependencies: None**; trang Security và Third-party Libraries ghi cần PDFKit (SVG-to-PDFKit tùy chọn). Đây là mâu thuẫn có thật. Build 110 trang thành 22 chủ đề, có 16 ánh xạ gần trùng và 40 dòng ứng viên `CONFLICT:`; không xem cả 40 dòng là đã kiểm chứng.
- Chi phí index wiki trong `out/index_costs.json`: **132 lời gọi**, **213.585/69.784 token vào/ra**, 451,6 giây, **$0,0227 ước tính** theo giá cấu hình.

## 5. Knowledge graph

Graph đầy đủ có **1.151 node / 4.586 cạnh**. Số lượng theo loại và lớp:

| Loại node / quan hệ | Số lượng | Lớp |
|---|---|---|
| Page; Section; Symbol; Object | 110; 11; 266; 11 | deterministic |
| Feature; Option; Value; Component; Library; Method; Event; Mode | 194; 151; 110; 98; 63; 62; 39; 36 | LLM |
| MENTIONS; LINKS_TO; MEMBER_OF; IN_SECTION; NEXT | 434; 347; 256; 110; 95 | deterministic |
| REQUIRES; PART_OF; CONFIGURED_BY; DEFAULT_IS; IGNORES; ALTERNATIVE_TO; INCOMPATIBLE_WITH; REPLACED_BY | 329; 223; 184; 92; 53; 49; 48; 23 | LLM |
| MENTIONED_IN; RELATED | 1.363; 980 | derived |

- Trong 1.003 triple đề xuất, nhận 1.001; loại 1 vì sai ontology (**0,10%**) và 1 vì evidence không khớp (**0,10%**).
- Ba triple hữu ích: `chart.load —REQUIRES→ GraphNexus.create` (Chart Basics); `map mode —REQUIRES→ Leaflet` (Map Mode); `3D view —INCOMPATIBLE_WITH→ map mode` (3D View). Cả ba có chứng cứ trên trang gốc.
- Triple sai lọt qua: `chart.on —REPLACED_BY→ chart.bind` (Events Basics). Evidence nói `bind()` bị thay bằng `on()`; bộ lọc chưa kiểm chiều quan hệ. Chi phí index graph: **110 lời gọi**, **121.183/62.607 token**, 412,5 giây, **$0,0171 ước tính**.

## 6. GraphRAG

- q11 với hub cut-off chạm **243 node / 497 cạnh / 56 trang**. Sáu trang đưa vào context: `graph-nexus`, `graph-nexus-features-pdf-export`, `graph-nexus-about-security`, `graph-nexus-api`, `graph-nexus-integrations-third-party-libraries`, `graph-nexus-about-accessibility` (**3/3 gold**). Flat top-6 gồm Third-party Libraries, Security, Architecture, `graph-nexus`, Chart Export, PDF Export (**3/3 gold**). GraphRAG nêu mâu thuẫn PDFKit khi passage của PDF Export lấy mục **Dependencies**.
- Bỏ hub cut-off: **457 node / 1.259 cạnh / 98 trang**. Sau giới hạn 40 fact và 6 trang, context vẫn cùng 10.010 ký tự nên câu trả lời không đổi; bước duyệt graph tốn thêm công. Với câu 3D view/map mode, GraphRAG trả lời đúng `view3d` bị bỏ qua khi hiển thị bản đồ.

## 7. Benchmark

Bảng chính từ `out/benchmark.md`: 6 hệ × 25 câu, 150 kết quả cuối không lỗi. Generator và judge cùng `deepseek-v4.1-flash`; chi phí judge không tính vào bảng.

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---:|---:|---:|---:|---:|---:|---:|
| closed_book | 42% | 0% | 2.56 | 1.0 | 45 / 75 | 0.000016 | 0 |
| flat | 94% | 93% | 2.89 | 1.0 | 1023 / 98 | 0.000064 | 0 |
| agentic | 94% | 92% | 8.53 | 2.3 | 2182 / 137 | 0.000126 | 0 |
| wiki | 90% | 98% | 3.07 | 1.0 | 2156 / 90 | 0.000116 | 0 |
| graph | 86% | 83% | 3.04 | 1.0 | 2577 / 76 | 0.000133 | 0 |
| hybrid | 92% | 96% | 3.83 | 1.0 | 2708 / 88 | 0.000142 | 0 |

1. **Theo loại câu:** flat/agentic dẫn đầu chung 94%. Conflict (q11): wiki/graph/hybrid 100%, flat/agentic 50% vì chọn một phía. Cross-component: flat/agentic/hybrid 100%, wiki/graph 67% (wiki q09 từ chối sai). Multi-hop: flat/agentic/graph/hybrid 100%, wiki 88%; single-hop: flat/agentic/wiki 96%; aggregation: các hệ retrieval cùng 75%; unanswerable: các hệ retrieval 100%. Bảng theo loại và điểm từng câu nằm trong `out/benchmark.md`.
2. **Recall so với accuracy:** flat/q11 recall 1,0 nhưng điểm 0,5 vì bỏ mâu thuẫn; wiki/q09 recall 1,0 nhưng điểm 0 vì từ chối trả lời. Lấy đủ trang chưa bảo đảm tạo đáp án đúng.
3. **Hòa vốn:** giá cấu hình cho flat khoảng **$0,000065/câu**, wiki **$0,000116**, graph **$0,000132**; index wiki **$0,0227**, graph **$0,0171**. Với công thức `index_cost / (flat_cost_per_q − indexed_cost_per_q)`, mẫu số âm cho cả hai: **không có điểm hòa vốn** trong lần chạy này.
4. **Kiểm tra tay judge:** đồng ý **5/5** trên các cặp flat/q11 = 0,5; wiki/q09 = 0; graph/q14 = 0; agentic/q19 = 1; hybrid/q25 = 1. Mẫu chọn có chủ đích. Judge cùng model có thể ưu tiên cách diễn đạt quen thuộc hoặc câu dài, trôi chảy; một lần chấm có biến động.

Bootstrap ghép cặp 1.000 lần trên 25 câu (seed 17), chênh accuracy so với flat và khoảng 95%: agentic **0 điểm %** [−6, +6]; wiki **−4** [−14, +4]; graph **−8** [−22, +2]; hybrid **−2** [−12, +6]. Tất cả chứa 0, nên chưa đủ bằng chứng hệ nào tốt hơn flat. Giới hạn: chỉ 25 câu, một lần chạy, một câu conflict; giá token Ckey là ước tính cấu hình chứ chưa đối soát hóa đơn.

## 8. Khuyến nghị

> Với bộ tài liệu SDK tương tự, tôi chọn flat RAG làm mặc định: 94% accuracy, 2,89 giây/câu và chi phí thấp nhất trong các hệ retrieval. Với câu hỏi về phụ thuộc hoặc mâu thuẫn, tôi sẽ thêm bước kiểm tra nguồn đối lập vì q11 cho thấy flat bỏ sót điều wiki/graph phát hiện. Tôi chỉ trả chi phí index wiki/graph nếu thử nghiệm lớn hơn chứng minh tăng chất lượng ở nhóm câu quan trọng hoặc giảm chi phí sau khi tối ưu context. Kết quả 25 câu hiện chưa chứng minh lợi thế accuracy có ý nghĩa thống kê so với flat.
