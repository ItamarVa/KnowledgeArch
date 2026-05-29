# KnowledgeArch

A Telegram bot agent that receives diverse content (links, articles, videos, images, text) from any source, processes and analyzes it with AI, researches it online, cross-references items, and delivers consolidated twice-weekly digests.

## Features

- **Universal content ingestion**: Send links from YouTube, Instagram, Facebook, Twitter/X, LinkedIn, TikTok, articles, or plain text
- **Multi-layer extraction**: trafilatura → Jina Reader → Playwright headless browser fallback chain
- **AI-powered analysis**: Content summarization, insight extraction, cross-referencing using Gemini
- **Web research**: Automatic topic research via Tavily API
- **Audio podcasts**: Theoretical content converted to podcast-style audio via Podcastfy
- **Step-by-step guides**: Practical content turned into actionable implementation plans
- **Natural language**: Interact in Hebrew or English — no rigid commands needed
- **Scheduled digests**: Automatic twice-weekly consolidated digests

## Quick Start

### 1. Get API Keys

| Service | Link | Cost |
|---------|------|------|
| Telegram Bot | [@BotFather](https://t.me/BotFather) — send `/newbot` | Free |
| Google Gemini | [aistudio.google.com](https://aistudio.google.com/) → Get API Key | Free tier |
| Tavily | [app.tavily.com](https://app.tavily.com/) | Free (1000/month) |

### 2. Install

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Configure

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 4. Run

```bash
python main.py
```

## Usage

Send any of these to your bot:
- Links from any platform
- Text notes and ideas
- Images (with or without captions)
- Forwarded messages

Talk naturally:
- "שלח לי את התקציר" / "Send me the summary"
- "כמה פריטים ממתינים?" / "How many items pending?"
- "/digest" — generate digest now
- "/status" — check pending items

## Architecture

```
Telegram → Content Extraction (3-layer) → SQLite Storage
    → LangGraph Pipeline (Analyze → Research → Cross-ref → Classify → Consolidate)
    → Output (Digest + Audio + Action Items) → Telegram
```
