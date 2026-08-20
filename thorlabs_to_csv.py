import pandas as pd
from playwright.sync_api import sync_playwright
import io
import re

# 1. Put your actual Thorlabs URL here
url = 'https://www.thorlabs.co.jp/mounted-n-bk7-plano-convex-lenses-uncoated?tabName=Overview' 

def scrape_thorlabs_table():
    with sync_playwright() as p:
        print("Launching invisible browser...")
        # Launch a headless Chrome browser
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        print("Loading page and waiting for JavaScript to build the tables...")
        page.goto(url)
        
        try:
            # Tell the browser to wait until a <table> tag actually appears on the screen (up to 15 seconds)
            page.wait_for_selector('table', timeout=15000)
        except Exception as e:
            print("Timed out waiting for table to appear. The page might have loaded differently.")
            browser.close()
            return
            
        # Extract the fully rendered HTML *after* JavaScript has run
        html = page.content()
        browser.close()

    print("Parsing tables with Pandas...")
    # Wrap the HTML in StringIO to prevent Pandas FileNotFoundError
    cleaned_html = re.sub(r'<sup>.*?</sup>', '', html, flags=re.IGNORECASE)
    tables = pd.read_html(io.StringIO(cleaned_html))
    
    print(f"Success! Found {len(tables)} tables on the page.")
    superscript_pattern = r'[ᵃᵇᶜᵈ]'
    if len(tables) > 0:
        # Grab the first table (change the index if it grabs the wrong table on the page)
        df = tables[5]
        print(df.columns[0])
        if df.columns[0] == "Item #":
            for col in df.columns[1:]:
                if df[col].dtype == 'str':
                    # Extract the number (handles decimals and negative signs)
                    df[col] = df[col].str.extract(r'([-+]?\d*\.?\d+)')
                    # Convert the cleaned strings into floats so you can do math on them
                    df[col] = pd.to_numeric(df[col], errors='coerce')
                    df.to_csv('thorlabs_lenses.csv', index=False)
        else:
            df.to_csv('thorlabs_lenses.csv', index=False)

        print("Saved successfully to thorlabs_lenses.csv")

if __name__ == "__main__":
    scrape_thorlabs_table()