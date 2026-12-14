# Shree Brahmadev Infotech: AI assistant demo

A client demo for Shree Brahmadev Infotech, Chennai (computers, laptops, printers, CCTV installation and service).
One page: a WhatsApp-style chat with the AI, and the dashboard the shop's team would see. English only. Demo data only.

The AI answers product questions, gives price ranges, books service visits (CCTV installation, CCTV service,
computer or laptop repair, printer service) and saves leads marked hot or warm.

Copied from the Ritter Laundry demo: the chat loop, the OpenAI adapter, the rate limiter and the deploy files.

## Sample values to replace

No public details were found for the shop, so these are typical values, not the client's own:
the opening hours (Monday to Saturday, 10:00 to 20:00), every price range, and the brand list.
All of them are in `app/shop.py`, and only there.

## Where things are

- `app/shop.py`: the shop's facts, price ranges, services and visit times.
- `app/prompts.py`: what the AI is told. `app/tools.py`: `price_range`, `visit_slots`, `book_visit`, `save_lead`.
- `app/seed.py`: 10 sample visits and 5 sample leads.
- `app/web/assets/colors.css`: the blue and white palette in one file.

## Run it on your computer

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      (Linux: .venv/bin/pip)
.venv\Scripts\python -m pytest -q
.venv\Scripts\uvicorn app.main:app --port 8420
```

Open http://localhost:8420. Without a key the page and the dashboard work; the chat says the AI is not switched on.

## Put it live (one time)

1. DNS: an `A` record, name `brahmadev-demo`, value the server's IP address.
2. On the server, as root:
   ```
   git clone <the repo> /var/www/brahmadev-demo
   bash /var/www/brahmadev-demo/deploy/setup.sh
   certbot --nginx -d brahmadev-demo.greatodeal.tech
   ```
3. Key: `nano /var/www/brahmadev-demo/.env`, fill `OPENAI_API_KEY`, then `systemctl restart brahmadev-demo`.

Later updates: `bash /var/www/brahmadev-demo/deploy/update.sh`.

## Limits that protect the bill

Chat: 20 messages per visitor per 10 minutes, 120 per internet address per hour, `AI_REPLIES_PER_DAY` for the whole demo.
