# 4. Setup and Execution

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate        # Linux/macOS: source venv/bin/activate
   ```
3. Install dependencies: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` (defaults use SQLite and the in-memory channel layer).
5. Create the database tables: `python manage.py migrate`
6. Optional demo data: `python manage.py seed_data`
7. Create the admin: set `ADMIN_PASSWORD` (and optionally `ADMIN_EMAIL`), then `python manage.py create_admin`
8. Start the server: `python manage.py runserver` (Daphne serves HTTP and WebSockets)
9. Open http://127.0.0.1:8000
10. Run the tests: `python manage.py test`

## Demo walkthrough

1. Browser A: log in as **driver@ucab.com / driver123** and switch **Availability** on.
2. Browser B (another browser or a private window): log in as **user@ucab.com / user123**.
3. Passenger: **Book Ride** → tap the map for pickup, then drop-off (or search) → choose **Sedan** → **Confirm Booking**.
4. Driver: the request appears instantly → **Accept**.
5. Passenger: the tracking page shows the driver and a 4-digit **OTP**.
6. Driver: enter the OTP → **Verify OTP & Start Ride** → **Complete Ride**.
7. Passenger: **Pay**, then rate the driver.
8. Admin (admin@ucab.com): check statistics, verify new drivers, browse rides.
