from edgar import set_identity, find
from edgar.entity.core import Entity
from edgar.entity.search import CompanySearchResults
import anthropic
import os
import re

# Set identity for the SEC
set_identity("Evolver Transformation Inc. malhar@evolver.com")

def sanitize_name(name):
    return re.sub(r'[\\/:"*?<>|]', '-', name)

def get_competitors(company_name):
    """Ask Claude to identify publicly traded competitor tickers for a company."""
    client = anthropic.Anthropic()
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=128,
        messages=[
            {
                "role": "user",
                "content": (
                    f"List the top 5 publicly traded competitors of {company_name}. "
                    "Return ONLY their stock tickers, one per line, no explanations or company names."
                )
            }
        ]
    )
    raw = message.content[0].text.strip()
    return [line.strip() for line in raw.splitlines() if line.strip()][:5]

def run_downloader():
    print("=== Evolver SEC Production Downloader ===")
    
    query = input("Enter Company Name or Ticker (e.g., ASML): ").strip()
    start_date = input("Enter Start Date (YYYY-MM-DD): ").strip()
    end_date = input("Enter End Date (YYYY-MM-DD): ").strip()
    
    try:
        print(f"Searching for '{query}'...")
        # 1. Improved Search Logic
        search_results = find(query)
        
        if not search_results:
            print("No matches found.")
            return

        # 2. find() returns Entity for exact ticker match, or CompanySearchResults for name search
        if isinstance(search_results, CompanySearchResults):
            target_company = search_results[0]
        else:
            target_company = search_results

        print(f"Targeting: {target_company.name} (CIK: {target_company.cik})")

        # 3. Create Folder
        folder_name = f"Downloads_{sanitize_name(target_company.name)}_{start_date}_to_{end_date}"
        if not os.path.exists(folder_name):
            os.makedirs(folder_name)

        # 4. Fetch and Filter
        print("Filtering filings...")
        all_filings = target_company.get_filings()
        filtered = all_filings.filter(date=f"{start_date}:{end_date}")

        if not filtered:
            print(f"No documents found for {target_company.name} in that range.")
            return

        print(f"Found {len(filtered)} documents. Downloading...")

        for filing in filtered:
            safe_form = filing.form.replace("/", "-")
            filename = f"{folder_name}/{filing.filing_date}_{safe_form}_{filing.accession_no}.md"
            
            try:
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(filing.markdown())
                print(f"  ✓ Saved {filing.form} ({filing.filing_date})")
            except Exception as e:
                print(f"  ✗ Failed {filing.form}: {e}")

        print(f"\n✅ Production Complete: {os.path.abspath(folder_name)}")

        # 5. Identify competitors and download their filings
        print("\n--- Identifying Competitors ---")
        competitor_tickers = get_competitors(target_company.name)

        if not competitor_tickers:
            print("No competitors identified.")
        else:
            print(f"Competitors identified: {', '.join(competitor_tickers)}")
            competitors_folder = f"competitors_{sanitize_name(target_company.name)}_{start_date}_to_{end_date}"
            if not os.path.exists(competitors_folder):
                os.makedirs(competitors_folder)

            for ticker in competitor_tickers:
                try:
                    print(f"\n  Searching for competitor: {ticker}...")
                    comp_results = find(ticker)

                    if not comp_results:
                        print(f"  No results found for {ticker}, skipping.")
                        continue

                    if isinstance(comp_results, CompanySearchResults):
                        comp_company = comp_results[0]
                    else:
                        comp_company = comp_results

                    print(f"  Targeting: {comp_company.name} (CIK: {comp_company.cik})")

                    comp_subfolder = f"{competitors_folder}/{sanitize_name(comp_company.name)}"
                    if not os.path.exists(comp_subfolder):
                        os.makedirs(comp_subfolder)

                    comp_filings = comp_company.get_filings()
                    comp_filtered = comp_filings.filter(date=f"{start_date}:{end_date}")

                    if not comp_filtered:
                        print(f"  No documents found for {comp_company.name} in that range.")
                        continue

                    print(f"  Found {len(comp_filtered)} documents. Downloading...")

                    for filing in comp_filtered:
                        safe_form = filing.form.replace("/", "-")
                        filename = f"{comp_subfolder}/{filing.filing_date}_{safe_form}_{filing.accession_no}.md"
                        try:
                            with open(filename, "w", encoding="utf-8") as f:
                                f.write(filing.markdown())
                            print(f"    ✓ Saved {filing.form} ({filing.filing_date})")
                        except Exception as e:
                            print(f"    ✗ Failed {filing.form}: {e}")

                except Exception as e:
                    print(f"  ✗ Error processing competitor {ticker}: {e}")

            print(f"\n✅ Competitor Downloads Complete: {os.path.abspath(competitors_folder)}")

    except Exception as e:
        print(f"CRITICAL ERROR: {e}")

if __name__ == "__main__":
    run_downloader()

'''
import yfinance as yf

# Search for a company name
search = yf.Search("Telecom Italia", max_results=5)

# Get the list of potential tickers (quotes)
for result in search.quotes:
    print(f"Ticker: {result['symbol']} | Name: {result['shortname']} | Exchange: {result['exchange']}")
    '''
