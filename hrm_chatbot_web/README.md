# HRM Chatbot Web

`hrm_chatbot_web` cung cấp popup OWL trong Odoo 17 backend và proxy SSE được
xác thực từ Odoo đến FastAPI. Module không chứa logic AI, không truy vấn HR
trực tiếp và không sửa `hrm_chatbot_api`.

## Kiến trúc streaming

```text
OWL fetch POST cùng origin
    -> POST /hrm_chatbot_web/chat/stream (auth="user")
    -> hrm.chatbot.web.client.service
    -> POST FastAPI /api/v1/chat/stream
    -> LLM call 1 chọn tool (không stream)
    -> Odoo business execution (không stream)
    -> LLM call 2 final answer (stream SSE)
    -> Odoo yield raw SSE chunk
    -> incremental SSE parser
    -> nối token vào cùng một assistant message
```

Browser không gọi `localhost:8000`, không gửi Odoo UID và không biết FastAPI
URL hay secret. Controller luôn lấy UID từ authenticated session bằng
`request.env.uid`.

Route JSON cũ `/hrm_chatbot_web/chat` vẫn được giữ để tương thích, nhưng UI
mới chỉ dùng route streaming.

## Dependencies

- `base`
- `web`
- `hr`
- `hrm_chatbot_api`
- Python package `requests`

## Cấu hình

Mở **Settings > HRM Chatbot**:

- **Enable HRM Chatbot**: bật/tắt launcher.
- **FastAPI Base URL**: mặc định `http://localhost:8000`.
- **FastAPI Connect Timeout**: mặc định 10 giây, hợp lệ 1–60.
- **FastAPI Stream Timeout**: mặc định 300 giây, hợp lệ 1–3600. Đây là
  read timeout giữa các lần nhận dữ liệu, không phải giới hạn tổng độ dài câu
  trả lời.

System parameters:

```text
hrm_chatbot_web.enabled
hrm_chatbot_web.fastapi_base_url
hrm_chatbot_web.fastapi_connect_timeout
hrm_chatbot_web.fastapi_stream_timeout
```

Parameter cũ `hrm_chatbot_web.fastapi_timeout` vẫn được giữ làm fallback cho
stream timeout khi parameter mới chưa được cấu hình.

## Odoo streaming route

```http
POST /hrm_chatbot_web/chat/stream
Content-Type: application/json
Accept: text/event-stream
Authentication: authenticated Odoo session
```

Body duy nhất được chấp nhận:

```json
{
  "message": "Tôi thuộc phòng nào?",
  "conversation_id": "optional-client-conversation-id"
}
```

Controller từ chối field ngoài allowlist, bao gồm `odoo_user_id`, API key,
FastAPI URL và HTTP method. `message` phải là chuỗi không rỗng, tối đa 4000 ký
tự. `conversation_id` là chuỗi tùy chọn, tối đa 128 ký tự. UID 1 bị chặn vì
đó là Odoo superuser.

Upstream payload do server tự tạo:

```json
{
  "message": "Tôi thuộc phòng nào?",
  "odoo_user_id": 7,
  "conversation_id": "optional-client-conversation-id"
}
```

Response thành công có:

```http
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-transform
X-Accel-Buffering: no
```

Proxy dùng `requests.post(..., stream=True)` và chuyển tiếp ngay từng raw byte
chunk từ `iter_content(chunk_size=None)`. Proxy không dùng `response.text`,
`response.json`, `list`, `join` hoặc buffer toàn bộ stream. Network chunk
không được coi là một SSE event.

Upstream response luôn được đóng trong `finally`. Browser disconnect gây
`GeneratorExit`, được log ở mức info và không tạo error traceback. Nếu lỗi xảy
ra sau khi stream đã bắt đầu, proxy phát:

```text
event: error
data: {"code":"FASTAPI_STREAM_INTERRUPTED","message":"...","retryable":true}

```

Nếu FastAPI không kết nối được, trả HTTP error, hoặc trả content type khác
`text/event-stream` trước khi Odoo gửi stream headers, route trả JSON
502/503/504. Frontend xử lý cả HTTP JSON error và SSE `error`.

## Frontend fetch và SSE parser

Streaming không dùng Odoo RPC và không dùng `EventSource`, vì request là POST
có JSON body. `chatbot_service.js` gọi:

```javascript
fetch("/hrm_chatbot_web/chat/stream", {
    method: "POST",
    credentials: "same-origin",
    headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
    },
    body: JSON.stringify({ message, conversation_id: conversationId }),
    signal,
});
```

`sse_parser.js` dùng `response.body.getReader()` và:

- `TextDecoder("utf-8").decode(value, { stream: true })`;
- giữ buffer giữa các network chunk;
- xử lý `LF`, `CRLF` và `CR`;
- ghép nhiều dòng `data:`;
- xử lý event bị chia chunk và nhiều event trong một chunk;
- bỏ qua comment heartbeat;
- hỗ trợ event mặc định không có dòng `event:`;
- hủy reader khi consumer dừng sớm.

Parser không render nội dung. JSON event được parse có kiểm soát trong frontend
service và lỗi payload trở thành thông báo kỹ thuật an toàn.

## Event contract

| Event | Xử lý UI |
| --- | --- |
| `connected` | Chuyển sang `processing`, lưu `request_id` |
| `status` | Cập nhật `stage` và stage message, không tạo chat message mới |
| `metadata` | Lưu selected tool, confirmation và pending action; mặc định không hiển thị tool |
| `token` | Bỏ token rỗng, nối `content` vào cùng assistant message |
| `heartbeat` | Không thay đổi message |
| `done` | Chuyển `completed`; nếu content rỗng thì hiển thị lỗi kỹ thuật |
| `error` | Giữ partial content và đánh dấu phản hồi bị gián đoạn |

Các stage có fallback tiếng Việt:

```text
Đang tìm chức năng phù hợp...
Đang xác định yêu cầu...
Đang truy xuất dữ liệu HRM...
Đang tạo câu trả lời...
```

Khi token đầu tiên đến, stage/typing được ẩn và answer tăng dần.

## OWL state và UX

Ngay khi gửi, component thêm một user message và đúng một assistant placeholder
`status="connecting"`. Mọi callback thay thế object message bằng bản sao để
OWL nhận reactivity; không tạo assistant message mới theo token.

Chỉ một stream chạy tại một thời điểm. Mỗi request có `AbortController` riêng:

- đóng/thu nhỏ popup chỉ ẩn UI, stream tiếp tục;
- nút **Dừng** abort fetch và chuyển message sang `aborted`;
- component unmount luôn abort request;
- không có mutable global chứa stream hay user state.

Auto-scroll dùng `requestAnimationFrame`, chỉ theo stream khi user đang gần cuối
khung chat. Nếu user cuộn lên, token mới không ép scroll xuống.

Assistant content luôn render bằng `t-esc`, không dùng `t-raw`; HTML như
`<script>alert(1)</script>` chỉ hiển thị dạng text. Module chưa render Markdown
hoặc raw link.

## Nginx

Nếu Odoo nằm sau Nginx, tắt buffering cho route streaming:

```nginx
location /hrm_chatbot_web/chat/stream {
    proxy_pass http://odoo;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 360s;
}
```

Không có file deployment nào được sửa bởi module này.

## Debug và kiểm thử

Mở:

```text
http://localhost:8069/web?db=hrm_ai&debug=assets
```

Trong DevTools > Network:

1. Gửi một message.
2. Xác nhận browser chỉ POST `/hrm_chatbot_web/chat/stream`.
3. Content type phải là `text/event-stream`.
4. Response phải tăng dần trước `done`.
5. Request body không có `odoo_user_id`, URL FastAPI hoặc secret.

Test curl cần Odoo session hợp lệ:

```bash
curl -N \
  -X POST \
  http://localhost:8069/hrm_chatbot_web/chat/stream \
  -H "Content-Type: application/json" \
  -H "Cookie: session_id=<authenticated-session-id>" \
  -d '{"message":"Tôi thuộc phòng nào?"}'
```

Python smoke test có thể dùng `requests.Session()` đăng nhập
`/web/session/authenticate`, sau đó POST route trên với `stream=True`. Header
và `connected` phải đến trước khi final answer hoàn tất.

## Security

- Route stream là `auth="user"`, không public và không bật CORS.
- `csrf=False` chỉ áp dụng cho JSON fetch cùng origin. Đây vẫn là giới hạn cần
  hardening bằng kiểm tra Origin/CSRF strategy tương thích Odoo khi triển khai
  ra ngoài mạng tin cậy.
- Browser không được chọn UID; UID lấy từ session.
- UID 1 bị từ chối.
- Chỉ `ir.config_parameter` kỹ thuật được đọc bằng `sudo()`.
- Không có Odoo internal API key hay FastAPI admin key trong JS/XML/response.
- Không raw SQL, không generic ORM endpoint, không WebSocket.
- Log không chứa prompt, HR result hoặc secret.

## Cài đặt và upgrade

```powershell
python odoo-bin `
    -c odoo.conf `
    -d hrm_ai `
    -u hrm_chatbot_web `
    --stop-after-init
```

Sau upgrade, hard refresh trang debug assets nếu browser còn bundle cũ.

## Hạn chế và TODO

- Messages và conversation ID chỉ tồn tại trong frontend state; reload mất lịch
  sử. TODO: persistence có record rules và retention policy.
- UI chỉ hiển thị confirmation metadata; chưa thực thi pending action. TODO:
  confirmation token và endpoint xác nhận an toàn.
- Nút Dừng mới abort browser/proxy connection; chưa có server-side cancellation
  truyền đến LLM/tool executor.
- TODO: signed short-lived identity token giữa Odoo và FastAPI nếu endpoint chat
  sau này cần service authentication.
- TODO: Origin/CSRF hardening tương thích deployment thực tế.
