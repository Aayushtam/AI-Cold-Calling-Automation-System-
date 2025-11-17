import asyncio
import json
from playwright.sync_api import sync_playwright  # Changed to sync
import re
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, Dict, Any
import uuid
from datetime import datetime
import threading
from concurrent.futures import ThreadPoolExecutor

# FastAPI app initialization
app = FastAPI(
    title="LinkedIn Company Scraper API",
    description="LinkedIn company 'About' pages se structured data scrape karta hai",
    version="1.0.0"
)

# Pydantic models
class ScrapeRequest(BaseModel):
    url: str
    timeout: Optional[int] = 90000

class ScrapeResponse(BaseModel):
    job_id: str
    status: str
    message: str
    data: Optional[Dict[str, Any]] = None

# In-memory storage for scraping jobs
scraping_jobs = {}

# Thread pool for running sync playwright in background
executor = ThreadPoolExecutor(max_workers=2)

def scrape_company_about_page_sync(url: str, job_id: str):
    """
    Playwright aur cookies ka istemal karke LinkedIn company 'About' page se
    structured data scrape karta hai - SYNC VERSION (Windows compatible)
    """
    company_data = {"url": url, "scraped_at": datetime.now().isoformat()}
    
    scraping_jobs[job_id]["status"] = "in_progress"
    scraping_jobs[job_id]["message"] = "Scraping shuru ho gaya"
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()

        try:
            # Cookies load karein
            with open('linkedin_cookies.json', 'r') as f:
                cookies = json.load(f)
            
            # Cookie 'sameSite' fix
            valid_same_site_values = ["Strict", "Lax", "None"]
            for cookie in cookies:
                if 'sameSite' in cookie and cookie['sameSite'] not in valid_same_site_values:
                    cookie['sameSite'] = 'Lax'

            context.add_cookies(cookies)
            scraping_jobs[job_id]["message"] = "✅ Cookies successfully loaded"

        except FileNotFoundError:
            error_msg = "❌ Error: 'linkedin_cookies.json' file nahi mili"
            scraping_jobs[job_id]["status"] = "failed"
            scraping_jobs[job_id]["message"] = error_msg
            scraping_jobs[job_id]["error"] = error_msg
            browser.close()
            return
        
        page = context.new_page()

        try:
            scraping_jobs[job_id]["message"] = f"🚀 Loading URL: {url}"
            page.goto(url, timeout=90000, wait_until='domcontentloaded')
            
            # Wait for page to load completely
            page.wait_for_timeout(5000)
            
            # Check if we're on login page (cookies not working)
            if "authwall" in page.url or "login" in page.url:
                error_msg = "❌ LinkedIn authwall detected. Cookies may be invalid."
                scraping_jobs[job_id]["status"] = "failed"
                scraping_jobs[job_id]["message"] = error_msg
                scraping_jobs[job_id]["error"] = error_msg
                page.screenshot(path=f'authwall_error_{job_id}.png')
                browser.close()
                return

            scraping_jobs[job_id]["message"] = "⏳ Page loaded, extracting data..."

            # --- 1. Company Name (Multiple possible selectors) ---
            company_name = None
            name_selectors = [
                'h1',
                '.org-top-card-summary__title',
                '.top-card-layout__title',
                'h1.org-top-card-summary__title',
                '.t-24.t-bold'
            ]
            
            for selector in name_selectors:
                if page.locator(selector).first.is_visible():
                    company_name = page.locator(selector).first.inner_text()
                    break
            
            company_data['name'] = company_name.strip() if company_name else "Not found"

            # --- 2. Tagline (Multiple possible selectors) ---
            tagline = None
            tagline_selectors = [
                'h1 + div',
                '.org-top-card-summary__tagline',
                '.top-card-layout__headline',
                '.t-18.t-black'
            ]
            
            for selector in tagline_selectors:
                if page.locator(selector).first.is_visible():
                    tagline = page.locator(selector).first.inner_text()
                    break
            
            company_data['tagline'] = tagline.strip() if tagline else "Not found"

            # --- 3. About Section (Multiple possible selectors) ---
            about_text = None
            about_selectors = [
                'section p.break-words',
                '.org-about-us-organization-description__text',
                '.about-section p',
                '.display-flex.ph5.pv3 .truncate-multiline--break',
                '.org-grid__core-rail--wide section p'
            ]

            for selector in about_selectors:
                try:
                    page.wait_for_selector(selector, timeout=5000)
                    about_element = page.locator(selector).first
                    if about_element.is_visible():
                        about_text = about_element.inner_text()
                        break
                except:
                    continue

            company_data['about_us'] = about_text.strip() if about_text else "Not found"

            # --- 4. Key Details Section (Multiple approaches) ---
            scraping_jobs[job_id]["message"] = "🔍 Extracting key details..."
            details_list = {}
            
            # Approach 1: DL elements (definition list)
            try:
                key_elements = page.locator('section dl dt').all()
                value_elements = page.locator('section dl dd').all()

                for i in range(min(len(key_elements), len(value_elements))):
                    key = key_elements[i].inner_text()
                    value = value_elements[i].inner_text()
                    clean_key = key.strip().lower().replace(' ', '_').replace('-', '_')
                    details_list[clean_key] = value.strip()
            except:
                pass

            # Approach 2: Div-based structure
            if not details_list:
                try:
                    detail_selectors = [
                        '.org-page-details__definition-term',
                        '.org-about-company-module__definition-term'
                    ]
                    
                    for selector in detail_selectors:
                        if page.locator(selector).first.is_visible():
                            keys = page.locator(selector).all()
                            values = page.locator(selector + ' + dd').all()
                            
                            for i in range(min(len(keys), len(values))):
                                key = keys[i].inner_text()
                                value = values[i].inner_text()
                                clean_key = key.strip().lower().replace(' ', '_').replace('-', '_')
                                details_list[clean_key] = value.strip()
                            break
                except:
                    pass

            company_data['details'] = details_list

            # --- 5. Additional Information ---
            additional_info = {}
            
            # Website
            try:
                website_selector = 'a[data-tracking-control-name="about_website"]'
                if page.locator(website_selector).first.is_visible():
                    website = page.locator(website_selector).first.get_attribute('href')
                    additional_info['website'] = website
            except:
                pass

            # Industry
            try:
                industry_selectors = [
                    'dd[data-test-id="about-us__industry"]',
                    '.org-about-company-module__industry'
                ]
                for selector in industry_selectors:
                    if page.locator(selector).first.is_visible():
                        industry = page.locator(selector).first.inner_text()
                        additional_info['industry'] = industry.strip()
                        break
            except:
                pass

            company_data['additional_info'] = additional_info

            # Success status update
            scraping_jobs[job_id]["status"] = "completed"
            scraping_jobs[job_id]["message"] = "✅ Scraping successfully completed"
            scraping_jobs[job_id]["data"] = company_data
            scraping_jobs[job_id]["completed_at"] = datetime.now().isoformat()

        except Exception as e:
            error_msg = f"❌ Scraping error: {str(e)}"
            scraping_jobs[job_id]["status"] = "failed"
            scraping_jobs[job_id]["message"] = error_msg
            scraping_jobs[job_id]["error"] = error_msg
            scraping_jobs[job_id]["completed_at"] = datetime.now().isoformat()
            
            try:
                page.screenshot(path=f'error_screenshot_{job_id}.png')
            except:
                pass
            
        finally:
            try:
                browser.close()
            except:
                pass

async def run_scraping_in_background(url: str, job_id: str):
    """Sync scraping ko background task mein run karein using thread pool"""
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(executor, scrape_company_about_page_sync, url, job_id)

@app.post("/scrape-linkedin", response_model=ScrapeResponse)
async def scrape_linkedin_company(request: ScrapeRequest, background_tasks: BackgroundTasks):
    """
    LinkedIn company page scraping ke liye endpoint
    """
    # Validate URL - flexible approach
    if "linkedin.com/company/" not in request.url:
        raise HTTPException(
            status_code=400, 
            detail="Invalid URL. Must be a LinkedIn company page (e.g., https://www.linkedin.com/company/companyname/)"
        )
    
    # Agar URL mein /about/ nahi hai, toh automatically add karein
    target_url = request.url
    if "/about/" not in request.url:
        if request.url.endswith('/'):
            target_url = request.url + "about/"
        else:
            target_url = request.url + "/about/"
    
    print(f"🎯 Final target URL: {target_url}")
    
    # Generate unique job ID
    job_id = str(uuid.uuid4())
    
    # Initialize job tracking
    scraping_jobs[job_id] = {
        "status": "pending",
        "message": "Job queued",
        "url": target_url,
        "original_url": request.url,
        "created_at": datetime.now().isoformat(),
        "data": None,
        "error": None
    }
    
    # Background task mein scraping start karein
    background_tasks.add_task(run_scraping_in_background, target_url, job_id)
    
    return ScrapeResponse(
        job_id=job_id,
        status="pending",
        message=f"Scraping job started for {target_url}",
        data=None
    )

@app.post("/scrape-linkedin-sync", response_model=ScrapeResponse)
async def scrape_linkedin_company_sync(request: ScrapeRequest):
    """
    LinkedIn company page synchronous scraping endpoint - SINGLE API CALL
    Waits for scraping to complete and returns result immediately
    """
    # Validate URL - flexible approach
    if "linkedin.com/company/" not in request.url:
        raise HTTPException(
            status_code=400, 
            detail="Invalid URL. Must be a LinkedIn company page (e.g., https://www.linkedin.com/company/companyname/)"
        )
    
    # Agar URL mein /about/ nahi hai, toh automatically add karein
    target_url = request.url
    if "/about/" not in request.url:
        if request.url.endswith('/'):
            target_url = request.url + "about/"
        else:
            target_url = request.url + "/about/"
    
    print(f"🎯 Synchronous Scraping - Final target URL: {target_url}")
    
    # Generate unique job ID
    job_id = str(uuid.uuid4())
    
    # Initialize job tracking
    scraping_jobs[job_id] = {
        "status": "in_progress",
        "message": "Scraping started",
        "url": target_url,
        "original_url": request.url,
        "created_at": datetime.now().isoformat(),
        "data": None,
        "error": None
    }
    
    # Run scraping synchronously using thread pool
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(executor, scrape_company_about_page_sync, target_url, job_id)
    
    # Get the completed job data
    job = scraping_jobs[job_id]
    
    # Return complete result immediately without polling
    return ScrapeResponse(
        job_id=job_id,
        status=job["status"],
        message=job["message"],
        data=job.get("data")
    )

# Keep all other endpoints the same...
@app.get("/scrape-status/{job_id}")
async def get_scrape_status(job_id: str):
    """
    Scraping job ki status check karne ke liye endpoint
    """
    if job_id not in scraping_jobs:
        raise HTTPException(status_code=404, detail="Job ID not found")
    
    job = scraping_jobs[job_id]
    
    return {
        "job_id": job_id,
        "status": job["status"],
        "message": job["message"],
        "original_url": job.get("original_url", job["url"]),
        "target_url": job["url"],
        "created_at": job["created_at"],
        "completed_at": job.get("completed_at"),
        "data": job.get("data"),
        "error": job.get("error")
    }

@app.get("/jobs")
async def list_all_jobs():
    """
    Saare scraping jobs ki list dekhein
    """
    return {
        "total_jobs": len(scraping_jobs),
        "jobs": {
            job_id: {
                "status": job["status"],
                "original_url": job.get("original_url", job["url"]),
                "target_url": job["url"],
                "created_at": job["created_at"],
                "completed_at": job.get("completed_at")
            }
            for job_id, job in scraping_jobs.items()
        }
    }

@app.delete("/jobs/{job_id}")
async def delete_job(job_id: str):
    """
    Specific job ko delete karein
    """
    if job_id not in scraping_jobs:
        raise HTTPException(status_code=404, detail="Job ID not found")
    
    del scraping_jobs[job_id]
    return {"message": f"Job {job_id} deleted successfully"}

@app.get("/")
async def root():
    """
    API health check
    """
    return {
        "status": "active",
        "service": "LinkedIn Company Scraper API",
        "version": "1.0.0",
        "usage": {
            "scrape_async": "POST /scrape-linkedin with {'url': 'linkedin-company-url'} - Returns job_id, need to poll status",
            "scrape_sync": "POST /scrape-linkedin-sync with {'url': 'linkedin-company-url'} - SINGLE API CALL, waits and returns result directly",
            "check_status": "GET /scrape-status/{job_id}",
            "list_jobs": "GET /jobs"
        }
    }

# Health check endpoint
@app.get("/health")
async def health_check():
    """
    Basic health check
    """
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting LinkedIn Scraper API Server...")
    print("📊 API Documentation: http://localhost:8001/docs")
    uvicorn.run(app, host="0.0.0.0", port=8001)