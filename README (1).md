<div align="center">

# 🎬 CineBook

### Movie Discovery & Seat Reservation Platform

A full-stack movie ticket reservation application built with **Python, Flask, PostgreSQL and SQLAlchemy**.

[Live Application](https://movie-reservation-system-q6ef.onrender.com) · [GitHub Repository](https://github.com/Hariom-yadav01/movie-reservation-system)

</div>

---

## Table of Contents

- [Project Overview](#project-overview)
- [Screenshots](#screenshots)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Application Architecture](#application-architecture)
- [Customer Booking Workflow](#customer-booking-workflow)
- [Admin Workflows](#admin-workflows)
- [Database Design](#database-design)
- [Project Structure](#project-structure)
- [Local Setup](#local-setup)
- [Environment Configuration](#environment-configuration)
- [Database Setup and Migrations](#database-setup-and-migrations)
- [Run the Application](#run-the-application)
- [Deployment](#deployment)
- [Security and Data Integrity](#security-and-data-integrity)
- [Current Scope and Limitations](#current-scope-and-limitations)
- [Future Improvements](#future-improvements)
- [TMDB Attribution](#tmdb-attribution)

## Project Overview

CineBook is a web-based movie discovery and seat reservation system. Customers can browse an active movie catalogue, search and filter movies, view movie information and upcoming showtimes, select seats for a show, and save a reservation. Administrators manage the movie catalogue and the theatre resources—locations, screens, seats and show schedules—needed to make movies bookable.

The application follows a Flask application-factory structure. Flask blueprints separate authentication, movie/booking operations and administration. SQLAlchemy maps the relational data model to PostgreSQL, while Flask-Login manages authenticated sessions.

**Important booking rule:** a movie record alone is not bookable. A movie must have a future `Show`, and that show must be assigned to a screen containing seats. The admin scheduling workflow creates the show records that connect a movie to a theatre screen and showtime.

## Screenshots

### Movie catalogue

The catalogue page displays movie posters, ratings, genres, languages and links to movie details. The screenshot below is a real screenshot supplied from the project; replace it with a fresh capture if the current deployed UI has changed.

![CineBook movie catalogue](docs/images/movie-catalogue.png)

### Booking workflow

![CineBook customer booking workflow](docs/images/booking-workflow.svg)

### Database relationship overview

![CineBook data model](docs/images/data-model.svg)

> Only the genuine catalogue screenshot was available in the supplied project materials. Movie-detail, seat-selection, booking-confirmation and admin screenshots should be captured from the running application and added to `docs/images/` rather than represented with mock UI images.

## Features

### Customer features

- Customer registration and login.
- Password hashing using Flask-Bcrypt.
- Movie catalogue with active/inactive filtering at the data layer.
- Movie search by title.
- Genre, language and catalogue-category filters.
- Movie detail pages with metadata and future showtimes.
- Show information including theatre, screen, date/time and ticket price.
- Seat layout grouped by row, with natural seat ordering (for example A1, A2 … A10).
- Visual distinction between available, selected and already-booked seats.
- Booking submission restricted to authenticated customers.
- Server-side validation of submitted seat IDs and screen ownership.
- Booking total calculated from show price × selected seat count.
- Booking confirmation showing booking ID, movie, theatre, screen, showtime, selected seats, total amount and booking status.
- Customers can only open their own booking confirmation.

### Administrator features

- Admin-only dashboard with counts for users, active movies, theatres, screens, seats, shows and bookings.
- Recent booking and user summaries on the dashboard.
- Add theatres with name, city and location.
- Add screens to a theatre.
- Add seats to a screen with row labels and regular/premium seat types.
- Browse, add, edit, activate and deactivate movies.
- Manually schedule a show by selecting a movie, screen, date/time and ticket price.
- Automatic show-schedule preview and generation workflow.
- Existing show records are considered when checking screen availability.

### Scheduling rules

The automatic scheduler in the supplied admin route is designed around a 14-day scheduling window. Its displayed scheduling rules are:

- Start scheduling from the current day.
- First show begins at 10:00 AM.
- A show must finish by 11:00 PM.
- Keep at least 30 minutes between shows on the same screen.
- Generate at most one new show per movie in the scheduling period.
- Preserve existing shows and skip movies that already have a future show in the period.
- Only screens containing seats are eligible for generated shows.

The admin should review the preview before confirming generation. The schedule is a proposed allocation, not a guarantee that every catalogue movie will receive a show: available screen capacity and movie duration constrain the result.

## Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Language | Python | Application and business logic |
| Web framework | Flask | Routing, request handling and application factory |
| UI | Jinja2, HTML, CSS, Bootstrap 5 | Server-rendered pages and responsive layouts |
| ORM | Flask-SQLAlchemy / SQLAlchemy | Database models and queries |
| Database | PostgreSQL | Persistent users, catalogue, theatre, show and booking data |
| Authentication | Flask-Login | Session-based user authentication |
| Password security | Flask-Bcrypt | Password hashing and verification |
| Forms and request security | Flask-WTF / WTForms | Form validation and CSRF protection |
| Migrations | Flask-Migrate / Alembic | Database schema migration support |
| Movie catalogue | TMDB catalogue data | Movie metadata and poster references |
| Production server | Gunicorn | WSGI serving in production |
| Hosting | Render | Web service and hosted PostgreSQL deployment |
| Version control | Git and GitHub | Source-code management |

## Application Architecture

```mermaid
flowchart TD
    U[Customer / Admin Browser] --> F[Flask Application]
    F --> A[Authentication Blueprint]
    F --> M[Movies and Booking Blueprint]
    F --> AD[Admin Blueprint]
    A --> L[Flask-Login and Flask-Bcrypt]
    M --> ORM[SQLAlchemy ORM]
    AD --> ORM
    ORM --> PG[(PostgreSQL)]
    M --> T[Jinja Templates]
    AD --> T
    A --> T
    T --> U
```

The application is organized into three main route areas:

| Area | Blueprint / route prefix | Responsibility |
|---|---|---|
| Authentication | `auth` / `/auth` | Registration, login and logout |
| Movie and booking | `movies` / `/movies` | Catalogue, movie details, seat selection, booking and confirmation |
| Administration | `admin` / `/admin` | Dashboard, movie, theatre, screen, seat and show management |

The root route redirects to the login page. The customer dashboard is available at `/dashboard` after login.

## Customer Booking Workflow

1. **Browse:** the customer opens the movie catalogue and searches or filters available movies.
2. **View movie:** the customer opens a movie detail page. The application queries future shows associated with that movie.
3. **Choose show:** the customer selects a show linked to a theatre screen.
4. **View seats:** CineBook loads the seats belonging to that screen and identifies seats already associated with bookings for the selected show.
5. **Select seats:** the customer chooses one or more available seats.
6. **Authenticate:** submitting a booking requires a logged-in customer.
7. **Validate:** the server checks that submitted seat IDs are valid, unique and belong to the selected show's screen. It checks availability again rather than trusting the browser state.
8. **Save booking:** the application creates a booking and associated booking-seat rows in a database transaction.
9. **Confirm:** the customer is redirected to a confirmation page for that booking. The route checks that the booking belongs to the currently logged-in user.

The total is calculated on the server as:

```text
Total amount = show ticket price × number of selected seats
```

## Admin Workflows

### Theatre and seat setup

1. Create a theatre with a name and city.
2. Add one or more screens under the theatre.
3. Add seats to each screen. The seat-management form supports a row label, seat count and a premium-seat starting number.
4. A screen must contain seats before it can be offered for show scheduling.

### Movie catalogue management

1. Add a movie with title, genre, language, duration, release date, description, poster URL and optional rating.
2. Edit movie metadata when required.
3. Activate or deactivate a movie. Inactive movies are excluded from the customer catalogue and admin active-movie scheduling selection.

### Manual show scheduling

The admin selects an active movie and a screen containing seats, enters a future date/time and ticket price, and submits the form. The route validates movie/screen availability, positive duration, price and release date. It checks existing shows on that screen and rejects overlapping schedules that do not leave the required 30-minute gap.

### Automatic show scheduling

The admin opens the automatic scheduling page, chooses a ticket price, previews the proposed schedule, reviews skipped movies and then confirms generation. Existing shows are used as occupied screen time. The preview should always be reviewed before writing new show records.

## Database Design

The principal SQLAlchemy entities are:

| Table | Key fields / purpose |
|---|---|
| `users` | Customer/admin accounts, email, password hash and role |
| `movies` | Title, genre, language, duration, release date, description, poster URL, rating and active flag |
| `theatres` | Theatre name, city and location |
| `screens` | Screens associated with a theatre |
| `seats` | Seat number and seat type within a screen |
| `shows` | Movie, screen, showtime and ticket price |
| `bookings` | Customer, show, total amount, status and booking timestamp |
| `booking_seats` | Seat assignments associated with a booking, show and screen |
| `payments` | Payment-related schema fields such as amount, method, transaction reference and status |

The movie-list route also queries a `movie_categories` table for category membership such as popular and now-playing groups. This table is used by the catalogue query even though it is not represented as a SQLAlchemy model in the supplied model module.

### Important relationships and constraints

- A theatre has multiple screens.
- A screen has multiple seats and shows.
- A movie can have multiple shows.
- A show belongs to one movie and one screen.
- A booking belongs to one user and one show.
- `booking_seats` connects a booking to the seats selected for that show.
- Unique constraints prevent duplicate seat labels within a screen and duplicate seat assignments for the same show.
- The booking code locks selected seat rows during booking and rechecks existing booking-seat records before committing.

![CineBook database model](docs/images/data-model.svg)

## Project Structure

```text
movie-reservation-system/
├── app/
│   ├── forms/
│   │   └── auth_forms.py
│   ├── models/
│   │   └── __init__.py
│   ├── routes/
│   │   ├── auth.py
│   │   ├── movies.py
│   │   └── admin.py
│   ├── static/
│   │   └── images/
│   │       └── cinebook.png
│   ├── templates/
│   │   ├── admin/
│   │   ├── base.html
│   │   ├── dashboard.html
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── movies.html
│   │   ├── movie_detail.html
│   │   ├── seat_selection.html
│   │   └── booking_confirmation.html
│   ├── __init__.py
│   └── extensions.py
├── data/                      # Local catalogue source files, if required
├── docs/
│   └── images/
├── config.py
├── run.py
├── requirements.txt
├── .gitignore
└── README.md
```

Optional TMDB fetch/import/inspection scripts may also be present at the repository root. They are maintenance utilities, not part of the normal Flask request lifecycle. Review their effects before running them against a database containing real bookings.

## Local Setup

### Prerequisites

- Python 3.10+ (use the version supported by the installed dependencies).
- PostgreSQL running locally, or access to a PostgreSQL database.
- Git.
- Windows PowerShell, macOS Terminal or Linux shell.

### 1. Clone the repository

```bash
git clone https://github.com/Hariom-yadav01/movie-reservation-system.git
cd movie-reservation-system
```

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation for the current terminal session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Environment Configuration

Create a `.env` file in the project root for local development. Never commit this file.

```env
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=postgresql://username:password@localhost:5432/movie_reservation
```

`config.py` reads `SECRET_KEY` and `DATABASE_URL` from environment variables using `python-dotenv`. Configure the database URL for your own local PostgreSQL database. Do not copy production credentials into the repository, README, screenshots or chat messages.

## Database Setup and Migrations

The application configures Flask-SQLAlchemy and Flask-Migrate. Before running locally:

1. Create an empty PostgreSQL database.
2. Set `DATABASE_URL` in your local `.env` file.
3. Initialize or apply the schema using the migration history that belongs to your current project version.
4. If the repository has no migration history, inspect the current production schema and create a migration plan before changing or recreating tables.
5. Add catalogue data only through the intended, reviewed import process.

**Do not run catalogue import, backup-import or database-reset scripts against the Render database just to start the application.** Back up a database before any schema or bulk data operation. Existing booking records must be preserved.

The exact migration commands depend on whether a `migrations/` directory already exists in the checked-out repository. Do not run `flask db init` repeatedly or generate migrations against a live production database without reviewing the generated migration.

## Run the Application

```powershell
python run.py
```

Open:

```text
http://127.0.0.1:5000
```

The root route redirects to the login page. Customer registration and login are available through the authentication routes.

## Deployment

CineBook is deployed on Render:

- **Live application:** https://movie-reservation-system-q6ef.onrender.com
- **GitHub repository:** https://github.com/Hariom-yadav01/movie-reservation-system

For a Render deployment:

1. Connect the GitHub repository to a Render Web Service.
2. Configure the production Python build/install command for the repository.
3. Configure the production start command to run the Flask application through Gunicorn (for example, `gunicorn run:app` if `run.py` exports `app`).
4. Add `SECRET_KEY` and `DATABASE_URL` as Render environment variables.
5. Ensure the PostgreSQL database is reachable from the web service.
6. Apply reviewed database migrations as a controlled deployment step.
7. Check Render deployment logs and test login, movie details and a test booking flow.

Never commit `.env`, database dumps, database URLs, passwords, API tokens or other secrets.

## Security and Data Integrity

- Passwords are stored as hashes using Flask-Bcrypt, not as plain text.
- Flask-Login protects booking submission and booking confirmation routes.
- Admin routes require an authenticated administrator role.
- Flask-WTF CSRF protection is enabled for form submissions.
- Booking submission validates the selected seat IDs on the server.
- The server verifies that selected seats belong to the screen assigned to the show.
- The booking operation checks availability again and uses a database transaction.
- Database uniqueness constraints provide an additional safeguard against duplicate seat assignments.
- Booking confirmation is scoped to the current user's booking.
- Production secrets belong in Render environment variables, not source control.

## Current Scope and Limitations

The following points are important to describe the current implementation accurately:

- The `payments` table/model exists, but a complete payment-gateway checkout flow is not implemented in the supplied code. Do not describe CineBook as accepting online payments until a payment provider integration is added and tested.
- The booking route creates a booking with status `PENDING`. A saved reservation should not be described as a successfully paid ticket.
- The current code snapshot does not show a complete booking cancellation, refund or seat-hold expiry workflow. A production release should define what happens to seats linked to pending bookings.
- The catalogue category query expects the `movie_categories` table to exist in the database.
- Movie availability for booking depends on future show records. Importing a movie does not automatically create a show unless the admin scheduling workflow is run.
- The automatic schedule is constrained by available screens, seat-equipped screens, show duration and the scheduling window. Review the preview and skipped-movie reasons before generation.
- SQLite can be useful for lightweight tests, but PostgreSQL-specific row locking and concurrency behaviour must be tested against PostgreSQL.
- The supplied project snapshot does not include an established automated test suite. Add and run tests before treating a release as production-hardened.

## Future Improvements

Potential next steps, clearly separate from the current implemented scope:

1. Add booking cancellation and a defined expiry policy for pending reservations.
2. Integrate a payment gateway with verified payment callbacks and idempotent payment updates.
3. Generate downloadable tickets with a QR code after confirmed payment.
4. Add a customer booking-history page and cancellation policy display.
5. Add admin analytics for revenue, bookings, movie demand and screen occupancy after payment and booking statuses are defined consistently.
6. Add automated tests for authentication, admin authorization, show scheduling, seat validation and booking concurrency.
7. Add database migrations and a safe deployment migration process.
8. Add monitoring and operational health checks without exposing database diagnostics publicly.

## TMDB Attribution

Movie metadata and poster references may be sourced from The Movie Database (TMDB) catalogue data. If TMDB API data or images are used in the deployed application, follow the applicable TMDB attribution and branding requirements. CineBook is an independent project and is not endorsed or certified by TMDB.

---

<div align="center">

**CineBook — Discover movies. Choose your seats. Save your reservation.**

</div>
