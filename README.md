Python Web Scraper - Google Sheets & CSV

This project scrapes company contact information from Google search results and saves it to CSV and Google Sheets, with a Flask web interface and a progress tracker.

1. Prerequisites

Python 3.12 installed

Google Sheets API service account (service_account.json)

2. Check Python Version
python3.12 --version

3. Remove Existing Virtual Environment (Optional)
rm -rf venv


Deletes old virtual environment if present.

4. Create a New Virtual Environment
python3.12 -m venv venv      # Creates a virtual environment named 'venv'
source venv/bin/activate     # Activates the virtual environment

5. Upgrade pip & Install Dependencies
pip install --upgrade pip
pip install playwright beautifulsoup4 requests googletrans==4.0.0-rc1 ftfy
pip install gspread oauth2client flask

6. Install Playwright Browsers
python -m playwright install


Downloads Chromium browser required for scraping.

7. Project Files

playwright_contact_scraper.py → Scraper logic

app.py → Flask web interface

service_account.json → Google Sheets API credentials

Make sure all files are in the same folder.

8. Run the Flask Web App
python app.py


Open your browser and visit:
👉 http://127.0.0.1:5000

9. How to Use

Enter keyword and language on the web page.

Set the limit of results (10–50).

Click Start Scraping.

View progress in the progress bar.

After completion, CSV file and Google Sheet tab will have the same data.

Click Start New Scraping to begin a new run.

10. Virtual Environment Tips

Activate before working on the project:

source venv/bin/activate


Stop Flask server with CTRL + C in the terminal.

11. Google Sheets Setup

Keep service_account.json in the project folder.

Make sure the Google Sheet is shared with the service account email.

12. Server Deployment Notes

You do not need to upload your local venv folder.

On the server:

Create a new virtual environment.

Install dependencies using pip install.

Upload project files (app.py, playwright_contact_scraper.py, service_account.json).

Run the app inside the virtual environment:

source venv/bin/activate
python app.py

13. Output

CSV file → scraped_contacts_<timestamp>.csv

Google Sheet tab → Run_<timestamp>

Both have exactly the same headers and data.

14. Notes

Progress is saved to progress.json for real-time updates.

Maximum scraping results can be set between 10–50.