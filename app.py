from flask import Flask, render_template, request, jsonify
import subprocess
import threading
import os
import json

app = Flask(__name__)

PROGRESS_FILE = "progress.json"

# Shared progress data
progress_data = {"percent": 0, "message": "Ready to start new scraping", "running": False, "completed": 0, "total": 0}

def run_scraper_in_thread(keyword, language, limit):
    global progress_data
    progress_data["running"] = True
    progress_data["percent"] = 0
    progress_data["completed"] = 0
    progress_data["total"] = int(limit)
    progress_data["message"] = "Starting scraper..."

    # Pass user inputs to scraper through environment variables
    env = os.environ.copy()
    env["SCRAPER_KEYWORD"] = keyword
    env["SCRAPER_LANGUAGE"] = language
    env["SCRAPER_LIMIT"] = str(limit)

    # Run scraper script
    subprocess.call(["python3", "playwright_contact_scraper.py"], env=env)

    progress_data["percent"] = 100
    progress_data["message"] = "✅ Scraping Completed!"
    progress_data["running"] = False
    progress_data["completed"] = int(limit)
    progress_data["total"] = int(limit)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/run', methods=['POST'])
def run_scraper():
    keyword = request.form.get('keyword')
    language = request.form.get('language')
    limit = request.form.get('limit')

    # Reset progress file
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"percent": 0, "completed": 0, "total": int(limit), "message": "Starting...", "running": True}, f)

    # Start scraper in background
    t = threading.Thread(target=run_scraper_in_thread, args=(keyword, language, limit))
    t.start()

    return jsonify({"status": "started"})

@app.route('/progress')
def progress():
    global progress_data
    if os.path.exists(PROGRESS_FILE) and progress_data["running"]:
        try:
            with open(PROGRESS_FILE) as f:
                progress_json = json.load(f)
            progress_data.update(progress_json)
        except:
            progress_data["percent"] = 0
    elif not progress_data["running"]:
        progress_data["percent"] = 0
        progress_data["message"] = "Ready to start new scraping"
        progress_data["completed"] = 0
        progress_data["total"] = 0
    return jsonify(progress_data)

if __name__ == '__main__':
    app.run(debug=True)
