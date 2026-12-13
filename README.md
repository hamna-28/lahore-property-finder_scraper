# 🏡 Lahore Property Finder

**An independent property discovery and search application for Lahore, Pakistan.**

Lahore Property Finder is a web-based property search platform that retrieves active property listings from Zameen.com and allows users to explore properties using filters such as property type, location, budget, and number of bedrooms.

Built with **Python, FastAPI, SQLAlchemy, SQLite, HTML, CSS, and JavaScript**, the application provides property discovery, user authentication, subscription management, search credits, property details, and Excel export functionality.

---

## ✨ Features

### 1. Property Search
- Search active properties for sale across Lahore.
- Retrieve listings through Zameen's search API.
- Filter properties by:
  - Property category
  - Area or housing society
  - Minimum price
  - Maximum price
  - Number of bedrooms
- Supports houses, apartments, residential plots, commercial properties, and other property categories.
- Scans up to 25 pages of source listings, with up to 25 listings per page.
- Displays search statistics, including scanned listings, matching candidates, and returned results.

### 2. User Authentication
- User registration and login.
- Secure password hashing using Python's `hashlib.scrypt`.
- Session-based authentication.
- HTTP-only session cookies.
- User logout functionality.

### 3. Subscription & Credit Management
- Free subscription plan.
- Five search credits on the free plan.
- 30-day free plan duration.
- Credit reservation and transaction tracking.
- Search credits are deducted only after a successful search.
- Subscription expiry and credit balance tracking.
- Subscription and credit history.

### 4. Property Details
- Dedicated property detail pages.
- Saved property information.
- Property images and listing information.
- Property location information when available.
- Nearby public places using OpenStreetMap data.

### 5. Excel Export
- Export cached search results to Excel.
- Excel files generated using OpenPyXL.
- Exporting cached results does not trigger another property search.

### 6. Database Management
- SQLite database.
- SQLAlchemy ORM.
- Structured database models.
- Alembic database migration configuration.
- Persistent user, property, subscription, and transaction records.

### 7. Frontend
- Responsive web interface.
- Property search dashboard.
- Login and registration pages.
- Subscription plans page.
- User dashboard.
- Property detail pages.
- Light and dark theme controls.

### 8. API Protection
- Request rate limiting using SlowAPI.
- Session-based authentication for protected operations.
- Search credit validation.
- Input validation using Pydantic.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| FastAPI | REST API and web framework |
| SQLAlchemy | Database ORM |
| SQLite | Database |
| Alembic | Database migrations |
| Pydantic | Data validation |
| SlowAPI | API rate limiting |
| Requests | External API communication |
| OpenPyXL | Excel export |
| HTML5 | Frontend structure |
| CSS3 | Frontend styling |
| JavaScript | Frontend functionality |
| Leaflet | Interactive property maps |
| OpenStreetMap | Nearby places data |

---

## 📁 Project Structure

```text
property_app_lahore/
│
├── app/
│   ├── middleware/
│   │   ├── __init__.py
│   │   └── rate_limiter.py
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── property.py
│   │   ├── plan.py
│   │   ├── subscription.py
│   │   ├── credit_transaction.py
│   │   ├── credit_reservation.py
│   │   ├── search_run.py
│   │   └── user_session.py
│   │
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── accounts.py
│   │   └── properties.py
│   │
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── property.py
│   │
│   ├── scraper/
│   │   ├── __init__.py
│   │   ├── api_scraper.py
│   │   └── excel_exporter.py
│   │
│   ├── services/
│   │   └── property_service.py
│   │
│   ├── static/
│   │   ├── index.html
│   │   ├── login.html
│   │   ├── register.html
│   │   ├── dashboard.html
│   │   ├── plans.html
│   │   ├── property.html
│   │   ├── styles.css
│   │   ├── account-pages.css
│   │   ├── app.js
│   │   ├── auth-page.js
│   │   ├── dashboard-page.js
│   │   ├── plans-page.js
│   │   ├── property.js
│   │   └── account-nav.js
│   │
│   ├── utils/
│   │   └── data_cleaner.py
│   │
│   ├── database.py
│   ├── main.py
│   └── rate_limiter.py
│
├── migration/
│   ├── versions/
│   ├── env.py
│   └── script.py.mako
│
├── tests/
│   ├── test_accounts.py
│   ├── test_property_api_data.py
│   └── test_search_summary.py
│
├── data/                  # Generated local database
├── exports/               # Generated Excel exports
├── .gitignore
├── alembic.ini
├── requirements.txt
└── README.md
```

---

## 🚀 Installation & Setup

Follow these instructions to run the application locally.

### Prerequisites

Install the following:

- Python 3.10 or newer recommended.
- Git.
- A web browser.
- Internet connection for retrieving property listings.

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/lahore-property-finder.git
```

Navigate into the project:

```bash
cd lahore-property-finder
```

### 2. Create a virtual environment

**Windows:**

```bash
python -m venv venv
```

Activate it:

```bash
venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3 -m venv venv
```

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the application

```bash
uvicorn app.main:app --reload
```

The application will be available at:

**Local application:**

http://127.0.0.1:8000

**Interactive API documentation:**

http://127.0.0.1:8000/docs

The SQLite database is initialized automatically when the application starts.

---

## 🔍 How to Use

1. Open the application in your browser.
2. Create an account using the registration page.
3. Log in to your account.
4. Activate the available free subscription plan.
5. Navigate to the property search page.
6. Select your desired property category.
7. Enter an area or housing society in Lahore.
8. Set your minimum and maximum budget.
9. Select the required number of bedrooms.
10. Start searching.
11. Browse the returned property listings.
12. Open individual properties to view additional information.
13. Export cached search results into an Excel spreadsheet.

**Note:** Each successful property search consumes one search credit.

---

## 🔌 API Endpoints

The backend exposes REST API endpoints under `/api/v1`.

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Register a new user |
| POST | `/api/v1/auth/login` | Authenticate user |
| POST | `/api/v1/auth/logout` | Log out user |
| GET | `/api/v1/auth/me` | Retrieve authenticated user |

### Subscription & Credits

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/plans` | Retrieve available plans |
| POST | `/api/v1/subscriptions/activate` | Activate a subscription |
| GET | `/api/v1/subscriptions/me` | Retrieve current subscription |
| GET | `/api/v1/credits/me` | Retrieve credit balance |
| GET | `/api/v1/credits/history` | Retrieve credit history |

### Property Management

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/properties/search` | Search properties |
| POST | `/api/v1/properties/export` | Export cached results |
| GET | `/api/v1/properties/{listing_id}/details` | Retrieve property details |
| GET | `/api/v1/properties/{listing_id}/nearby` | Retrieve nearby public places |

For complete request and response schemas, visit `/docs` after starting the application.

---

## 🗄️ Database

The application uses SQLite with SQLAlchemy ORM.

The database stores:

- User accounts
- Password hashes and salts
- User sessions
- Property listings
- Search history
- Subscription records
- Credit transactions
- Credit reservations
- Subscription plans

By default, the database is created at:

```text
data/lahore_property_finder.sqlite3
```

A custom database location can be configured through the `LAHORE_FINDER_DATABASE` environment variable.

---

## 🧪 Running Tests

The project includes automated unit tests covering account management, property data processing, and search functionality.

Run the test suite using:

```bash
python -m unittest discover -s tests -v
```

---

## ⚙️ Configuration

The application uses the following default configuration:

| Setting | Default |
|---|---|
| Database | SQLite |
| Database location | `data/lahore_property_finder.sqlite3` |
| API prefix | `/api/v1` |
| Search page size | 25 listings |
| Maximum search pages | 25 |
| Search rate limit | 5 requests per minute |
| Registration/login rate limit | 10 requests per minute |
| Free plan credits | 5 |
| Free plan duration | 30 days |

The scraper retrieves active Lahore property listings for sale. Search results depend on the availability and behavior of the external data source.

---

## 🔐 Security Considerations

- Passwords are hashed using `hashlib.scrypt`.
- Authentication uses session cookies.
- Protected endpoints require authentication.
- Search operations validate available credits.
- API endpoints have rate limits.
- Database files and environment files should not be committed to public repositories.

For production deployment, configure HTTPS, secure cookie settings, appropriate secret management, database backups, and production-grade server configuration.

---

## ⚠️ Important Disclaimer

This is an independent property discovery project developed for educational and demonstration purposes.

Property listings are retrieved from Zameen.com. This project is not affiliated with, endorsed by, or officially connected to Zameen.com.

Listing information, availability, prices, images, and other details may change. Users should independently verify property information with the relevant advertiser before making any purchase or investment decision.

The application depends on an external search interface that may change or become unavailable. Use of external services must comply with their applicable terms, policies, and access restrictions.

Nearby location information is retrieved from OpenStreetMap services and is subject to their availability and data coverage.

---

## 🛣️ Future Improvements

Potential areas for future development:

- Advanced property filtering.
- Property comparison functionality.
- Saved properties and favorites.
- Improved search recommendations.
- Interactive map-based property discovery.
- Production deployment.
- More subscription plans and payment integration.
- Automated testing and continuous integration.

---

## 👨‍💻 Developer

**Lahore Property Finder**

Developed as a full-stack Python web application combining property discovery, API integration, database management, authentication, and frontend development.

GitHub: https://github.com/YOUR_USERNAME

---

## 📄 License

No open-source license has currently been specified.

Unless a license is added to this repository, standard copyright restrictions apply. Please contact the project owner before redistributing or reusing the code.

---

**If you find this project interesting, consider giving the repository a ⭐ on GitHub!**
