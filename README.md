# PulseNotify

Flight price monitor and alert system, built as a Django + DRF backend assignment.

The idea: users set a price alert for a route (like DEL-BOM), and instead of them
having to keep checking manually, the system checks prices every 60 seconds in the
background using Celery Beat, and fires a notification automatically when the price
drops below their threshold.

## What's inside

- Django 3.2 + Django REST Framework
- JWT auth (djangorestframework-simplejwt)
- Celery + Celery Beat for the background price checking
- Redis as the Celery broker
- Postgres for the database
- `requests` library — the Celery task calls the project's own mock price endpoint,
  same as it would call a real flight API

## How to run it

You need Docker running (for Postgres + Redis) and 3 terminals open at the same time.

### 1. Get the containers up

```bash
docker compose up -d
docker ps
```

You should see two containers running — one for postgres, one for redis.

### 2. Set up the venv and install stuff

```bash
python -m venv venv
source venv/Scripts/activate      # on windows git bash
pip install -r requirements.txt
```

### 3. Add a .env file

Not committed to the repo obviously, but you'll need one with:

```
DB_NAME=pulsenotify_db
DB_USER=pulsenotify_user
DB_PASSWORD=pulsenotify_pass
DB_HOST=localhost
DB_PORT=5432
SECRET_KEY=whatever-you-want-here
DJANGO_SETTINGS_MODULE=pulsenotify.settings.local
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

### 4. Migrate

```bash
python manage.py migrate
```

### 5. Run all three processes

This is the part that trips people up — you need all 3 running at once, in
separate terminals, for the whole thing to actually work end to end.

**Terminal 1 - the actual Django server**
```bash
python manage.py runserver
```

**Terminal 2 - Celery worker** (this is what actually runs the tasks)
```bash
celery -A pulsenotify worker --loglevel=info --pool=solo
```
(`--pool=solo` because Windows doesn't play nice with Celery's default pool. If
you're on mac/linux you don't need this flag.)

When this starts up, check the `[tasks]` list in the output — it should show
`pulse.tasks.check_prices` and `pulse.tasks.send_notification`. If that list is
empty something's silently broken in tasks.py.

**Terminal 3 - Celery Beat** (the scheduler, fires check_prices every 60s)
```bash
celery -A pulsenotify beat --loglevel=info
```

Nobody has to trigger this manually — once it's running it just fires on its own
every 60 seconds.

## Trying it out

1. Register a user (`POST /api/auth/register/`) — get back a JWT token
2. Create an alert (`POST /api/alerts/`) with the token, use a high threshold so it
   actually triggers against the mock price feed
3. Watch terminal 3, within 60 sec you'll see it fire `check_prices`
4. Watch terminal 2 right after, `send_notification` should show up and run
5. Check the DB — there should be a new NotificationLog row, and the alert's
   status flips from `active` to `triggered`

## Running the tests

```bash
python manage.py test
```

Should say `Ran 6 tests ... OK`.

## Endpoints

| Method | URL | Needs token? | What it does |
|---|---|---|---|
| POST | /api/auth/register/ | no | sign up, get a JWT back |
| POST | /api/auth/login/ | no | log in, get a JWT back |
| POST | /api/alerts/ | yes | create a price alert |
| GET | /api/alerts/ | yes | see your own alerts (not anyone else's) |
| DELETE | /api/alerts/<id>/ | yes | deactivate your alert |
| GET | /api/flights/price/?route=DEL-BOM | no | mock price feed, called internally by the celery task |
| GET | /api/admin/summary/ | yes, admin only | stats across all alerts/notifications |

## A few implementation notes

- role always defaults to "user" on signup, it's never something you can pass in
  from the request
- GET /api/alerts/ is scoped with get_queryset() filtered by request.user, so
  there's no way to see someone else's alerts
- deleting/deactivating someone else's alert returns 404, not 403 — so you can't
  even tell if that alert id exists or belongs to someone else
- send_notification runs with .delay() so check_prices never sits around waiting
  for the DB write to finish before moving to the next route
