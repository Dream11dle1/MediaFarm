# Content Farm Pipeline

Fully automated Python pipeline for mass production of short vertical videos (30-60s) and publishing to YouTube Shorts, Instagram Reels, and TikTok.

## Architecture

```
Topic Generation -> Script Writing -> Voice Generation -> Visual Generation
    -> Subtitle Generation -> Video Assembly -> Publishing
```

### Pipeline Stages

1. **Topic Generator** — LLM-powered trending/evergreen topic discovery with deduplication
2. **Script Writer** — Full script generation via Claude API (hook + body + CTA + scene descriptions + platform metadata)
3. **Voice Generator** — Text-to-speech via ElevenLabs with word-level timestamps
4. **Visual Generator** — Stock video (Pexels) or AI-generated clips (Runway/Kling/Minimax)
5. **Subtitle Generator** — Animated ASS subtitles (TikTok-style, karaoke, word-by-word)
6. **Video Assembler** — FFmpeg-based assembly with transitions, music, and subtitle burn-in
7. **Publisher** — Parallel publishing to YouTube, Instagram, and TikTok
8. **Orchestrator** — End-to-end pipeline with budget tracking, error handling, and Telegram notifications

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env
# Edit .env with your API keys

# Setup directories and database
make setup

# Generate a single video (dry run)
make dry-run

# Full pipeline
make run

# Single video for a specific niche
make single-video NICHE=space_facts LANG=ru
```

## Configuration

Edit `config/settings.yaml` for:
- Niche and language
- Visual mode (`stock` or `ai_video`)
- Subtitle style (`tiktok`, `karaoke`, `word_by_word`)
- Publishing platforms
- Budget limits
- Schedule (cron expression)

## Docker

```bash
make docker-build
make docker-run
```

## Required API Keys

| Service | Variable | Purpose |
|---------|----------|---------|
| Anthropic | `ANTHROPIC_API_KEY` | Script generation (Claude) |
| ElevenLabs | `ELEVENLABS_API_KEY` | Voice synthesis |
| Pexels | `PEXELS_API_KEY` | Stock video search |
| YouTube | `YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN` | YouTube Shorts upload |
| Instagram | `INSTAGRAM_ACCESS_TOKEN/USER_ID` | Reels upload |
| TikTok | `TIKTOK_ACCESS_TOKEN` | TikTok upload |
| Telegram | `TELEGRAM_BOT_TOKEN/CHAT_ID` | Notifications |
| AWS | `AWS_ACCESS_KEY_ID/SECRET_ACCESS_KEY/S3_BUCKET` | Instagram video hosting |

## Tests

```bash
make test
```
