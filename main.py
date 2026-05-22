from dotenv import load_dotenv
from promo import PromoScraper

load_dotenv()

if __name__ == "__main__":
    scraper = PromoScraper()
    result = scraper.get_promo_data()
    if result:
        print(result)
    else:
        print("Failed to get promo data")
