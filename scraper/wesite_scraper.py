# n8n_scraper_api.py
import asyncio
import re
import json
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from playwright.async_api import async_playwright
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="N8N Web Scraper API")

class ScrapeRequest(BaseModel):
    url: str

# Aapke scraping functions yahan rahenge (same as before)
def scrape_basic_info(soup):
    title = soup.title.string.strip() if soup.title else "No title found"
    description_tag = soup.find('meta', attrs={'name': 'description'})
    description = description_tag['content'].strip() if description_tag else "No meta description found"
    return {"title": title, "meta_description": description}

def scrape_body_text(soup):
    if soup.body:
        for element in soup.body(["script", "style"]):
            element.decompose()
        text = soup.body.get_text(separator=' ', strip=True)
        clean_text = re.sub(r'\s+', ' ', text)
        return clean_text
    return "No body tag found on the page."

def scrape_contact_info(soup):
    text = soup.get_text()
    emails = set(re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text))
    phone_pattern = r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
    phones = set(re.findall(phone_pattern, text))
    return {"emails": list(emails), "phone_numbers": list(phones)}

def scrape_social_links(soup, base_url):
    social_platforms = ['facebook', 'twitter', 'linkedin', 'instagram', 'youtube']
    social_links = {}
    for a_tag in soup.find_all('a', href=True):
        href = a_tag['href']
        for platform in social_platforms:
            if platform in href and platform not in social_links:
                social_links[platform] = urljoin(base_url, href)
    return social_links

async def fetch_page_with_playwright(url):
    print("🚀 Playwright browser starting...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        try:
            print(f"📄 Going to page: {url}")
            await page.goto(url, timeout=60000, wait_until='domcontentloaded')
            print("⏳ 5 second intezar kar raha hai...")
            await page.wait_for_timeout(5000)
            html_content = await page.content()
            await browser.close()
            print("✅ Browser band ho gaya.")
            return html_content
        except Exception as e:
            print(f"❌ Error: {e}")
            await browser.close()
            return None

@app.post("/scrape")
async def scrape_website(request: ScrapeRequest):
    try:
        html = await fetch_page_with_playwright(request.url)
        if not html:
            raise HTTPException(status_code=500, detail="Page fetch nahi ho saka")

        soup = BeautifulSoup(html, 'html.parser')
        scraped_data = {
            "website": request.url,
            "basic_info": scrape_basic_info(soup),
            "full_body_text": scrape_body_text(soup),
            "contact_info": scrape_contact_info(soup),
            "social_media_links": scrape_social_links(soup, request.url),
        }
        return {"success": True, "data": scraped_data}
    except Exception as e:
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)