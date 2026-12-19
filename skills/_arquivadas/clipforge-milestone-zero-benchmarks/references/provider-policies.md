# Provider policies reviewed on 2026-11-28

Revalidate these primary sources because limits, pricing, support matrices, and licenses can change.

## Google Trends

- Regional RSS was observed at `https://trends.google.com/trending/rss?geo=CC`, where `CC` is a supported country code.
- Treat the feed as sampled trend data, not exhaustive search volume or a forecast. No stable RSS SLA was found in the official Trends introduction.
- Primary source: <https://developers.google.com/search/docs/monitor-debug/trends-start>

## Pexels

- API requests require the key in the `Authorization` header.
- The published default limits are 200 requests per hour and 20,000 per month; successful responses expose quota headers.
- API results must link prominently to Pexels and should credit the photographer when possible. Do not replicate the stock service, scrape at scale, or use content for ML datasets without permission.
- Primary sources: <https://www.pexels.com/api/documentation/>, <https://www.pexels.com/terms-of-service/>

## Pixabay

- API search requires a key. The published default is 100 requests per 60 seconds, associated with the key.
- Cache API requests for 24 hours, avoid systematic mass downloads, show Pixabay as the source in search results, and do not permanently hotlink image URLs.
- The Content License permits modification and does not require attribution, but prohibits standalone redistribution and may not clear trademarks, privacy, publicity, or other third-party rights.
- Primary sources: <https://pixabay.com/api/docs/>, <https://pixabay.com/service/license-summary/>

## vidIQ MCP

- The official remote endpoint is `https://mcp.vidiq.com/mcp`; OAuth or an account-created API key is required.
- The MCP is available on Free, Boost, and Max. Balance checks and several listing/status tools are free. Most research calls cost 5 credits; short-form analysis costs 10; long-form Video Watch costs 25. Generations and mutations have separate costs and can trigger multiple calls.
- Account balance, reset date, enabled tools, and observed charges must come from an authenticated connection. Public plan allowances are not a substitute.
- Primary sources: <https://support.vidiq.com/en/articles/15082430-vidiq-mcp>, <https://support.vidiq.com/en/articles/13928456-features-credits-by-plan>

## AMD ROCm and Qwen3-TTS

- The RX 9060 XT uses `gfx1200`. AMD lists Windows 11 25H2, the Radeon RX 9000 series and Adrenalin 26.11.2 in its ROCm 10.2.0 matrix. The current machine's driver store version `32.0.32029.2010` matches that Adrenalin release. Verify the exact driver and wheel pair, then run the FP16 probe. The older ROCm 7.2.1 PyTorch installation guide specifies driver 26.2.2.
- Qwen3-TTS 0.6B CustomVoice lists Ryan and Aiden as native English voices. Its upstream repository is Apache-2.0, but model-card terms and downloaded-file licenses must also be retained with the cache.
- Primary sources: <https://rocm.docs.amd.com/en/docs-10.2.0/compatibility/compatibility-matrix.html>, <https://rocm.docs.amd.com/projects/ai-ecosystem/en/latest/frameworks/pytorch/install.html?rocm-ver=10.2.0>, <https://www.amd.com/pt/resources/support-articles/release-notes/RN-RAD-WIN-26-11-2.html>, <https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/install/installrad/windows/install-pytorch.html>, <https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice>
