# Open-Source Zero-Upload Local AI Tools — AI CLUB (aiclub.center)

100% browser-local, zero-dependency, single-file HTML utilities maintained by **[AI CLUB 比价网（aiclub.center）](https://aiclub.center)**. Download any file and double-click it offline, or audit every line of JavaScript before running.

| Tool | Offline File | Live Hosted Version | What It Does |
| :--- | :--- | :--- | :--- |
| **ChatGPT Session & JWT Local Parser** | [`chatgpt-session-local-parser.html`](./chatgpt-session-local-parser.html) | [aiclub.center/chatgpt-session](https://aiclub.center/chatgpt-session) | 100% offline JSON & JWT decoder for `/api/auth/session` — inspect `chatgpt_plan_type`, subscription expiry, auth provider, and JWT `exp` with zero network calls. |
| **AI API Relay TTFT Latency & Model Verifier** | [`api-ttft-verifier.html`](./api-ttft-verifier.html) | [aiclub.center/api-tester](https://aiclub.center/api-tester) | 100% browser-direct OpenAI-compatible API benchmark — measure SSE first-token latency (TTFT), total latency, and verify returned `model` & `system_fingerprint` fields without uploading your API key. |

## Privacy Guarantee
- **Zero backend proxy**: Keys and session tokens never leave your browser.
- **Zero storage**: Nothing is written to `localStorage` or `sessionStorage`; inputs are wiped on `pagehide`.
- **Auditable**: Plain single-file HTML + vanilla JS, no build step or minified obfuscation.
