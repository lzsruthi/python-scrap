import random
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import time
import re
import csv
from urllib.parse import urlparse
from typing import Dict, List, Optional
import requests
from googletrans import Translator
from ftfy import fix_text
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import os
from datetime import datetime
import json

# -----------------------------
# ENV INPUTS & PROGRESS SETUP
# -----------------------------
KEYWORD = os.getenv("SCRAPER_KEYWORD", "zahnarzt berlin")
LANGUAGE = os.getenv("SCRAPER_LANGUAGE", "de")
LIMIT = int(os.getenv("SCRAPER_LIMIT", "20"))
PROGRESS_FILE = "progress.json"

def update_progress(completed: int, total: int, message: str = ""):
    percent = int((completed / total) * 100) if total else 0
    progress_data = {
        "completed": completed,
        "total": total,
        "percent": percent,
        "message": message,
        "running": True
    }
    with open(PROGRESS_FILE, "w") as f:
        json.dump(progress_data, f)

# -----------------------------
# SERPAPI FUNCTION
# -----------------------------
def get_multiple_pages(query, total_results=30):
    all_results = []
    results_per_page = 10
    pages_needed = (total_results + results_per_page - 1) // results_per_page

    api_keys = ['2df736f0d761524ec412f224411bdf324cbd68e6858951bc84b99fb67522de27']  # Replace with your actual key

    for page in range(pages_needed):
        success = False
        for api_key in api_keys:
            params = {
                "engine": "google",
                "q": query,
                "hl": LANGUAGE,
                "api_key": api_key,
                "start": page * results_per_page
            }
            try:
                response = requests.get("https://serpapi.com/search", params=params)
                data = response.json()
                if response.status_code == 200 and "organic_results" in data:
                    all_results.extend(data["organic_results"])
                    success = True
                    print(f"Page {page + 1}: API key ...{api_key[-4:]} success")
                    break
                else:
                    print(f"Page {page + 1}: failed - {response.status_code}")
            except Exception as e:
                print(f"Page {page + 1}: exception: {e}")
                continue
        if not success:
            print(f"Page {page + 1}: All API keys failed.")
            break
        time.sleep(1)
        if len(all_results) >= total_results:
            break

    return all_results[:total_results]

# -----------------------------
# SCRAPER CLASS
# -----------------------------
class ContactScraper:
    def __init__(self, timeout: int = 10000, lan: str = "de", max_retries: int = 2):
        self.timeout = timeout
        self.language = lan
        self.max_retries = max_retries
        self.translator = Translator()

    def translate_text(self, text: str):
        try:
            result = self.translator.translate(text, src=self.language, dest="en")
            return result.text
        except:
            return text

    def is_valid_email(self, email: str) -> bool:
        if not email or '@' not in email:
            return False
        exclude_patterns = ['.jpg', '.png', '.gif', '.pdf', '@example.com', '@test.com']
        return not any(pattern in email.lower() for pattern in exclude_patterns)

    def find_emails_from_links(self, soup: BeautifulSoup) -> Dict[str, str]:
        try:
            mailto_links = soup.select('a[href^="mailto:"]')
            emails = [link.get('href').replace('mailto:', '').split('?')[0]
                      for link in mailto_links if self.is_valid_email(link.get('href'))]
            emails = list(set(emails))[:3]
            return {f'email_{i+1}': email for i, email in enumerate(emails)}
        except:
            return {}

    def find_emails_from_text(self, text: str) -> Dict[str, str]:
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        valid_emails = [email for email in set(emails) if self.is_valid_email(email)][:3]
        return {f'email_{i+1}': email for i, email in enumerate(valid_emails)}

    def clean_phone_number(self, phone: str) -> Optional[str]:
        if not phone: return None
        cleaned = re.sub(r'[^\d+]', '', phone)
        if len(cleaned) == 10:
            return f"({cleaned[:3]}) {cleaned[3:6]}-{cleaned[6:]}"
        elif len(cleaned) == 11 and cleaned.startswith('1'):
            return f"+1 ({cleaned[1:4]}) {cleaned[4:7]}-{cleaned[7:]}"
        elif cleaned.startswith('+') and len(cleaned) > 10:
            return cleaned
        return None

    def find_phones_from_text(self, text: str) -> Dict[str, str]:
        patterns = [
            r'\+?1?[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})',
            r'\+?[1-9]\d{1,14}',
            r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b',
            r'\(\d{3}\)\s?\d{3}[-.\s]?\d{4}',
        ]
        phones = []
        for pattern in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                phone = ''.join(match) if isinstance(match, tuple) else match
                cleaned_phone = self.clean_phone_number(phone)
                if cleaned_phone and len(cleaned_phone) >= 10:
                    phones.append(cleaned_phone)
        phones = list(set(phones))[:3]
        return {f'phone_{i+1}': phone for i, phone in enumerate(phones)}

    def get_company_name(self, soup: BeautifulSoup, url: str) -> str:
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text().strip()
            if title and len(title) < 100:
                return self.translate_text(fix_text(title))
        h1_tags = soup.find_all('h1')
        for h1 in h1_tags[:2]:
            text = h1.get_text().strip()
            if text and len(text) < 100:
                return self.translate_text(fix_text(text))
        domain = urlparse(url).netloc.replace('www.', '')
        return domain

    def scrape_contact_info(self, url: str) -> Dict[str, any]:
        attempt = 0
        while attempt <= self.max_retries:
            try:
                result = {
                    'url': url,
                    'domain': urlparse(url).netloc.replace('www.', ''),
                    'company_name': '',
                    'status': 'success',
                    'error': None
                }
                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=True)
                    context = browser.new_context(user_agent='Mozilla/5.0')
                    page = context.new_page()
                    print(f"Processing: {url}")
                    response = page.goto(url, timeout=self.timeout)
                    if not response or response.status >= 400:
                        result['status'] = 'failed'
                        result['error'] = f'HTTP {response.status if response else "No response"}'
                        attempt += 1
                        browser.close()
                        time.sleep(2)
                        continue
                    page.wait_for_timeout(3000)
                    content = page.content()
                    soup = BeautifulSoup(content, 'html.parser')
                    result['company_name'] = self.get_company_name(soup, url)
                    emails = self.find_emails_from_links(soup) or self.find_emails_from_text(content)
                    phones = self.find_phones_from_text(content)
                    result.update(emails)
                    result.update(phones)
                    browser.close()
                    return result
            except Exception as e:
                print(f"Error processing {url}: {e}")
                attempt += 1
                time.sleep(2)
        return {'url': url, 'domain': urlparse(url).netloc.replace('www.', ''),
                'company_name': '', 'status': 'failed', 'error': 'Max retries reached'}

    def scrape_multiple_urls(self, urls: List[str], sheet_name="ScrapedContacts") -> List[Dict]:
        results = []
        total_urls = len(urls)
        for i, url in enumerate(urls, 1):
            result = self.scrape_contact_info(url)
            results.append(result)
            update_progress(i, total_urls, f"Scraping in progress... {i}/{total_urls} URLs")
            time.sleep(2)

        # Use headers from results for consistency
        headers = sorted({k for r in results for k in r.keys()})
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        csv_file = f"scraped_contacts_{timestamp}.csv"
        self.save_to_csv(results, csv_file, headers)
        self.save_to_google_sheet(results, sheet_name, timestamp, headers)
        update_progress(total_urls, total_urls, "✅ Scraping Completed")
        return results

    def save_to_csv(self, results: List[Dict], filename: str, headers: List[str]):
        if not results: return
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=headers)
            writer.writeheader()
            writer.writerows(results)
        print(f"Results saved to CSV: {filename}")

    def save_to_google_sheet(self, results: List[Dict], sheet_name="ScrapedContacts", timestamp="", headers=None):
        if not results: return
        if headers is None:
            headers = sorted({k for r in results for k in r.keys()})

        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_name("service_account.json", scope)
        client = gspread.authorize(creds)
        sheet = client.open(sheet_name)

        new_tab_name = f"Run_{timestamp}"
        try:
            new_sheet = sheet.add_worksheet(title=new_tab_name, rows="1000", cols=str(len(headers)))
        except:
            new_sheet = sheet.worksheet(new_tab_name)

        rows = [headers] + [[r.get(h, "") for h in headers] for r in results]
        new_sheet.update(values=rows, range_name='A1')
        print(f"Results saved to Google Sheet: {sheet_name} (Tab: {new_tab_name})")

# -----------------------------
# MAIN EXECUTION
# -----------------------------
if __name__ == "__main__":
    update_progress(0, LIMIT, "Starting scraper...")
    try:
        data = get_multiple_pages(KEYWORD, total_results=LIMIT)
        urls = [d['link'].strip() for d in data]
        if not urls:
            print("No URLs to scrape")
            update_progress(LIMIT, LIMIT, "No URLs found")
            exit(1)
    except Exception as e:
        print(f"Error getting URLs: {e}")
        update_progress(LIMIT, LIMIT, "Error fetching URLs")
        exit(1)

    scraper = ContactScraper(timeout=15000, lan=LANGUAGE, max_retries=2)
    results = scraper.scrape_multiple_urls(urls)
    successful = len([r for r in results if r['status'] == 'success'])
    print(f"\nSummary: {successful}/{len(results)} URLs processed successfully")
