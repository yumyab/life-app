# life

life is a self-hosted home dashboard and notes app for one or two people. It keeps your tasks, lists, notes, and calendar in one place, with a shared "ours" view and a private "mine" view side by side. It is a Django app backed by Postgres.

![The home dashboard](docs/screenshots/hub.png)

## What it does

- **One dashboard.** Today's tasks, upcoming events, lists, recent notes, and a quick-capture box on a single page.
- **Shared or private.** Every item is either shared with the household or kept private to you. The dashboard can show everything, just yours, or just the other person's.
- **Tasks.** Due dates, priorities, and who each task is for. Overdue items stand out.
- **Lists.** Simple checklists for groceries, packing, books to read, anything.
- **Notes.** Plain notes with folders, tags, and images. Five ways to look at them: a list, plus four canvas views that lay your notes out as an ocean, a tree, a timeline, or planets around a sun.
- **Calendar.** A month view of events and dated tasks, and a read-only calendar feed (ICS) you can subscribe to from a phone.
- **Assistant (optional).** An in-app helper powered by Claude that can read and add tasks, lists, notes, and events from a short message.
- **Word salad.** A small cut-up text generator, with an optional AI mode.
- **Home control (optional).** A house page that talks to Home Assistant for lights, media players, scenes, and sensors.
- **Reminders and push (optional).** Email reminders and web-push notifications for the times you set.
- **Semantic note search (optional).** Search notes by meaning using embeddings and pgvector, with a plain keyword search as the fallback.
- **Latest reads (optional).** A dashboard card that shows recent unread items from a [Fodder](https://github.com/yumyab/fodder-app) RSS instance.

## The canvas note views

| Planets | Ocean |
| --- | --- |
| ![Planet view](docs/screenshots/planet.png) | ![Ocean view](docs/screenshots/ocean.png) |

## More views

| Calendar | Lists |
| --- | --- |
| ![Calendar](docs/screenshots/calendar.png) | ![Lists](docs/screenshots/lists.png) |

## How it works

- **Backend:** Django 5 with Postgres and pgvector. Server-rendered templates with HTMX for the interactive parts, so there is very little JavaScript and no build step.
- **Sharing model:** Content belongs to a Space. Each person is a member of the Space. An item marked "ours" is visible to everyone in the Space; an item marked "mine" is visible only to its author.
- **Look:** Pico.css themed with a warm pastel palette, EB Garamond and Libre Baskerville for type, and light and dark modes. It installs as a PWA.
- **Optional integrations** are all controlled by environment variables and stay switched off until you fill them in.

## Run it with Docker

You need Docker and Docker Compose.

```bash
git clone https://github.com/yumyab/life-app.git
cd life-app
cp .env.example .env
# edit .env: set DJANGO_SECRET_KEY (see the comment in the file)
docker compose up -d --build
```

The app comes up on http://localhost:8010. Compose starts a Postgres container with pgvector for you and runs the database migrations on startup.

Create your account from the command line:

```bash
docker compose exec web python manage.py createsuperuser
```

Then create a Space and add yourself to it so the dashboard has somewhere to put things:

```bash
docker compose exec web python manage.py shell -c "
from django.contrib.auth import get_user_model
from spaces.models import Space, Membership
u = get_user_model().objects.get(username='YOUR_USERNAME')
s = Space.objects.create(name='Home')
Membership.objects.get_or_create(space=s, user=u, defaults={'role': 'owner'})
"
```

Log in at http://localhost:8010/login/.

## Configuration

Everything is set through environment variables. See `.env.example` for the full list with comments. Only `DJANGO_SECRET_KEY` and the database settings are required. The assistant, Google Calendar, Home Assistant, email, web push, embeddings, and the Fodder card are all optional and stay off until you add their keys.

## Optional: the MCP server

`life_mcp.py` is a small [Model Context Protocol](https://modelcontextprotocol.io) server that exposes your household Space to an MCP-aware assistant. It is not needed to run the app. To use it, install the dependencies (the `mcp` package is in `requirements.txt`) and point your MCP client at the script. Set `LIFE_MCP_USER` to the username it should act as, otherwise it uses the first user.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # point PGHOST at your own Postgres
python manage.py migrate
python manage.py runserver
```

Run the tests with `python manage.py test`.

## License

MIT. See `LICENSE`.
